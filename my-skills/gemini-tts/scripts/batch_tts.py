"""Gemini TTS 批量分段合成与时间轴生成脚本。

输入分段脚本（.json 或 .txt/.md），生成：
1. 分段 WAV（segments/<id>.wav，默认经 ffmpeg 统一为 48kHz 立体声 pcm_s16le）
2. 合并整轨 WAV（narration.wav，可选段间静音 --gap）
3. 统一时间轴 JSON（narration.json）：同时兼容
   - 路线 A（Remotion）：startFrame / durationInFrames + segments/*.wav
   - 路线 B（motion-showreel）：narration.mjs import / mix 格式
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import time
import wave
from pathlib import Path

POLYPHONE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?<![\d.])2(?=[件个只条张箱批套份次位名辆天年])"), "数字「2」接量词易误读为二，建议 TTS 台本改为「两」（如：2件 → 两件）"),
    (re.compile(r"\d+%"), "包含百分比符号「%」，建议口播写作「百分之……」以确保断句自然"),
    (re.compile(r"\b\d{4,}\b"), "包含 4 位以上数字（年份/编号），请确认要按逐位读还是数值读"),
    (re.compile(r"[A-Za-z]{2,}"), "包含英文缩写/专有词，建议确认发音或附注音/中文读法"),
]


def load_env_if_present(env_file: str | None = None) -> None:
  """按优先级加载 .env（不依赖 dotenv 在 --dry-run 时也能运行）。"""
  try:
    from dotenv import load_dotenv
  except ImportError:
    return

  if env_file:
    load_dotenv(env_file, override=False)
    return
  skill_dir = Path(__file__).resolve().parent.parent
  for candidate in (Path.cwd() / ".env", skill_dir / ".env"):
    if candidate.is_file():
      load_dotenv(candidate, override=False)
      return
  load_dotenv(override=False)


def parse_script(script_path: Path) -> list[dict[str, str]]:
  """解析 .json 或 .txt/.md 口播分段脚本。"""
  raw = script_path.read_text(encoding="utf-8")
  if script_path.suffix.lower() == ".json":
    data = json.loads(raw)
    items = data.get("segments", data) if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
      raise ValueError("JSON 脚本需为数组或包含非空 segments 数组")
    segments = []
    for idx, item in enumerate(items):
      if isinstance(item, str):
        segments.append({"id": f"s{idx}", "text": item.strip(), "ttsText": item.strip()})
      else:
        seg_id = str(item.get("id") or f"s{idx}")
        text = str(item.get("text") or item.get("ttsText") or "").strip()
        tts_text = str(item.get("ttsText") or text).strip()
        if not tts_text:
          raise ValueError(f"分段 {seg_id} 缺少 text / ttsText")
        segments.append({"id": seg_id, "text": text, "ttsText": tts_text})
    return segments

  segments = []
  idx = 0
  for line in raw.splitlines():
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
      continue
    if "|" in stripped:
      left, right = stripped.split("|", 1)
      seg_id = left.strip() or f"s{idx}"
      tts_text = right.strip()
    else:
      seg_id = f"s{idx}"
      tts_text = stripped
    if tts_text:
      segments.append({"id": seg_id, "text": tts_text, "ttsText": tts_text})
      idx += 1
  if not segments:
    raise ValueError(f"脚本文件 {script_path} 未解析到有效分段")
  return segments


def check_pronunciation_warnings(segments: list[dict[str, str]]) -> list[str]:
  """扫描多音字、数字与量词等常见 TTS 错读风险。"""
  warnings: list[str] = []
  seen_ids: set[str] = set()
  for seg in segments:
    seg_id = seg["id"]
    if seg_id in seen_ids:
      raise ValueError(f"分段 id 重复: {seg_id}")
    seen_ids.add(seg_id)
    for pattern, hint in POLYPHONE_PATTERNS:
      matches = pattern.findall(seg["ttsText"])
      if matches:
        sample = ", ".join(dict.fromkeys(matches))
        warnings.append(f"[{seg_id}] 命中 ({sample}) -> {hint}")
  return warnings


def probe_wav_duration(wav_path: Path) -> float:
  """读取 WAV 文件精确时长（秒）。"""
  with wave.open(str(wav_path), "rb") as wf:
    frames = wf.getnframes()
    rate = wf.getframerate()
    if rate <= 0:
      raise RuntimeError(f"无效采样率: {wav_path}")
    return frames / float(rate)


def normalize_to_48k_stereo(src: Path, dst: Path) -> None:
  """使用 ffmpeg 将原始 TTS WAV 统一为 48kHz 立体声 pcm_s16le。"""
  subprocess.run(
      [
          "ffmpeg", "-v", "error", "-nostdin", "-y",
          "-i", str(src),
          "-map", "0:a:0", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le",
          str(dst),
      ],
      check=True,
  )


def write_silence_wav(dst: Path, duration: float, sample_rate: int = 48000, channels: int = 2) -> None:
  """写入指定时长的静音 WAV，用于分段间隔填充。"""
  n_frames = max(1, int(round(duration * sample_rate)))
  with wave.open(str(dst), "wb") as wf:
    wf.setnchannels(channels)
    wf.setsampwidth(2)
    wf.setframerate(sample_rate)
    wf.writeframes(b"\x00\x00" * n_frames * channels)


def save_audio_bytes(audio_bytes: bytes, mime_type: str | None, output_path: Path) -> None:
  """兼容保存带 RIFF 头的 audio/wav 与裸 PCM（24kHz / 16-bit / 单声道）。"""
  output_path.parent.mkdir(parents=True, exist_ok=True)
  if audio_bytes.startswith(b"RIFF") or (mime_type and "wav" in mime_type.lower()):
    output_path.write_bytes(audio_bytes)
    return
  with wave.open(str(output_path), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(24000)
    wf.writeframes(audio_bytes)


def concat_wavs(wav_files: list[Path], out_wav: Path, use_ffmpeg: bool) -> None:
  """合并多段同规格 WAV 为单一整轨 WAV。"""
  if use_ffmpeg:
    list_file = out_wav.with_suffix(".concat.txt")
    try:
      lines = [f"file '{str(p.resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in wav_files]
      list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
      subprocess.run(
          [
              "ffmpeg", "-v", "error", "-nostdin", "-y",
              "-f", "concat", "-safe", "0", "-i", str(list_file),
              "-c:a", "pcm_s16le", str(out_wav),
          ],
          check=True,
      )
    finally:
      list_file.unlink(missing_ok=True)
    return

  with wave.open(str(wav_files[0]), "rb") as first:
    params = first.getparams()
  with wave.open(str(out_wav), "wb") as out:
    out.setparams(params)
    for wf_path in wav_files:
      with wave.open(str(wf_path), "rb") as wf:
        out.writeframes(wf.readframes(wf.getnframes()))


def main() -> None:
  """执行脚本解析、多音字核对、批量合成及时间轴输出。"""
  parser = argparse.ArgumentParser(description="Gemini TTS 批量分段合成与时间轴生成工具")
  parser.add_argument("--script", required=True, help="分段文案路径（.json 或 .txt/.md）")
  parser.add_argument("--out-dir", default="tts_outputs", help="输出目录（若配合 motion-showreel 可设为 <project>/audio）")
  parser.add_argument("--model", default=None, help="模型名，默认读 GEMINI_TTS_MODEL 或 gemini-3.8-flash-tts")
  parser.add_argument("--voice", default=None, help="预置音色，默认读 GEMINI_TTS_VOICE 或 Puck")
  parser.add_argument("--fps", type=int, default=30, help="用于计算 Remotion 帧号的帧率（默认 30）")
  parser.add_argument("--gap", type=float, default=0.0, help="分段之间的静音间隔秒数（默认 0.0）")
  parser.add_argument("--style-prefix", default="", help="可选：自动加在每段 ttsText 前的统一语气指令")
  parser.add_argument("--no-normalize", action="store_true", help="跳过 ffmpeg 48kHz 立体声标准化")
  parser.add_argument("--no-merge", action="store_true", help="只输出分段 WAV 和 JSON，不合并整轨 narration.wav")
  parser.add_argument("--env-file", default=None, help="显式指定 .env 文件路径")
  parser.add_argument("--retries", type=int, default=2, help="单段失败重试次数（默认 2）")
  parser.add_argument("--dry-run", action="store_true", help="只解析分段并做多音字/数字读音预检，不请求 API")
  args = parser.parse_args()

  load_env_if_present(args.env_file)
  script_path = Path(args.script).resolve()
  segments = parse_script(script_path)
  warnings = check_pronunciation_warnings(segments)

  print(f"已解析 {len(segments)} 段口播文案：{script_path}")
  if warnings:
    print("\n[发音预检提醒] 发现以下可能影响读音的片段（如为画面保留原文，请用 JSON 的 ttsText 写汉字读音）：")
    for w in warnings:
      print(f"  ! {w}")
  else:
    print("✓ 发音预检未发现明显数字/量词风险。")

  if args.dry_run:
    print("\n[Dry Run 分段清单]")
    for seg in segments:
      print(f"  - {seg['id']}: {seg['ttsText']}")
    return

  if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("未检测到 GEMINI_API_KEY，请先配置 .env 或环境变量。")

  from google import genai
  from google.genai import types

  model = args.model or os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
  voice = args.voice or os.getenv("GEMINI_TTS_VOICE", "Puck")
  out_dir = Path(args.out_dir).resolve()
  seg_dir = out_dir / "segments"
  seg_dir.mkdir(parents=True, exist_ok=True)

  has_ffmpeg = shutil.which("ffmpeg") is not None
  do_norm = has_ffmpeg and not args.no_normalize
  if not has_ffmpeg and not args.no_normalize:
    print("! 未检测到 ffmpeg，将保留原始 WAV 采样率（需合并同规格音频时请安装 ffmpeg）。")

  client = genai.Client(http_options={"api_version": "v1beta"})
  config = types.GenerateContentConfig(
      response_modalities=["AUDIO"],
      speech_config=types.SpeechConfig(
          voice_config=types.VoiceConfig(
              prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
          )
      ),
  )

  timeline_segments: list[dict] = []
  concat_inputs: list[Path] = []
  gap_wav: Path | None = None
  clock = 0.0

  if args.gap > 0 and not args.no_merge:
    gap_wav = out_dir / ".gap_silence.wav"
    rate = 48000 if do_norm else 24000
    ch = 2 if do_norm else 1
    write_silence_wav(gap_wav, args.gap, sample_rate=rate, channels=ch)

  try:
    for idx, seg in enumerate(segments):
      prompt_text = f"{args.style_prefix}{seg['ttsText']}" if args.style_prefix else seg["ttsText"]
      raw_wav = seg_dir / f"{seg['id']}.raw.wav"
      final_wav = seg_dir / f"{seg['id']}.wav"

      last_err: Exception | None = None
      for attempt in range(args.retries + 1):
        try:
          response = client.models.generate_content(model=model, contents=prompt_text, config=config)
          inline = response.candidates[0].content.parts[0].inline_data
          if inline is None or not inline.data:
            raise RuntimeError(f"分段 {seg['id']} 未返回音频字节")
          save_audio_bytes(inline.data, inline.mime_type, raw_wav)
          break
        except Exception as exc:  # noqa: BLE001
          last_err = exc
          if attempt < args.retries:
            time.sleep(1.0 * (attempt + 1))
          else:
            raise RuntimeError(f"分段 {seg['id']} 合成失败: {last_err}") from last_err

      if do_norm:
        normalize_to_48k_stereo(raw_wav, final_wav)
        raw_wav.unlink(missing_ok=True)
      else:
        raw_wav.replace(final_wav)

      dur = probe_wav_duration(final_wav)
      start_sec = round(clock, 6)
      end_sec = round(clock + dur, 6)
      start_frame = int(round(start_sec * args.fps))
      dur_frames = max(1, int(round(dur * args.fps)))

      timeline_segments.append({
          "id": seg["id"],
          "text": seg["text"],
          "ttsText": seg["ttsText"],
          "file": f"segments/{seg['id']}.wav",
          "duration": round(dur, 6),
          "start": start_sec,
          "end": end_sec,
          "startFrame": start_frame,
          "durationInFrames": dur_frames,
      })

      concat_inputs.append(final_wav)
      clock += dur
      if gap_wav is not None and idx < len(segments) - 1:
        concat_inputs.append(gap_wav)
        clock += args.gap

      print(f"  [{idx + 1}/{len(segments)}] {seg['id']} -> {final_wav.name} ({dur:.3f}s, {start_sec:.2f}s–{end_sec:.2f}s)")

    merged_file: str | None = None
    total_dur = round(clock, 6)
    if not args.no_merge and concat_inputs:
      merged_path = out_dir / "narration.wav"
      concat_wavs(concat_inputs, merged_path, use_ffmpeg=has_ffmpeg)
      total_dur = round(probe_wav_duration(merged_path), 6)
      merged_file = "narration.wav"
      print(f"\n✓ 已生成整轨音频：{merged_path} ({total_dur:.3f}s)")

    payload = {
        "version": 1,
        "alignment": "tts-segments",
        "provider": {"id": "gemini", "model": model, "voice": voice},
        "fps": args.fps,
        "gapSeconds": args.gap,
        "duration": total_dur,
        "file": merged_file,
        "segments": timeline_segments,
        "missing": [],
    }
    json_path = out_dir / "narration.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"✓ 已生成时间轴文件：{json_path}")
  finally:
    if gap_wav is not None:
      gap_wav.unlink(missing_ok=True)


if __name__ == "__main__":
  main()
