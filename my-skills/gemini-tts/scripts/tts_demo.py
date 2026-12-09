"""Gemini TTS 单段语音合成与双模型对比脚本。

支持从环境变量或 .env 读取 GEMINI_API_KEY，兼容 audio/wav（带 RIFF 头）与裸 PCM。
"""

import argparse
import os
import time
import wave
from pathlib import Path
from typing import Any

DEFAULT_TEXT = (
    "用温暖、自然、略带欣喜的语气朗读："
    "你好！这是基于 Gemini TTS 模型生成的语音测试，希望你喜欢这段声音。"
)


def find_and_load_env(env_file: str | None = None) -> None:
  """按优先级加载 .env：显式路径 > 当前工作目录 > 脚本所属 Skill 目录。"""
  from dotenv import load_dotenv

  if env_file:
    load_dotenv(env_file, override=False)
    return
  skill_dir = Path(__file__).resolve().parent.parent
  for candidate in (Path.cwd() / ".env", skill_dir / ".env"):
    if candidate.is_file():
      load_dotenv(candidate, override=False)
      return
  load_dotenv(override=False)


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


def synthesize_speech(
    client: Any,
    types_mod: Any,
    text: str,
    model: str,
    voice: str,
    output_path: Path,
) -> tuple[float, int, str]:
  """调用 Gemini v1beta TTS 生成单段语音并写盘。"""
  config = types_mod.GenerateContentConfig(
      response_modalities=["AUDIO"],
      speech_config=types_mod.SpeechConfig(
          voice_config=types_mod.VoiceConfig(
              prebuilt_voice_config=types_mod.PrebuiltVoiceConfig(voice_name=voice)
          )
      ),
  )

  start = time.perf_counter()
  response = client.models.generate_content(
      model=model,
      contents=text,
      config=config,
  )
  elapsed = time.perf_counter() - start

  part = response.candidates[0].content.parts[0]
  inline = part.inline_data
  if inline is None or not inline.data:
    raise RuntimeError(f"模型 {model} 未返回音频数据")

  save_audio_bytes(inline.data, inline.mime_type, output_path)
  return elapsed, len(inline.data), inline.mime_type or "unknown"


def main() -> None:
  """解析参数并运行单模型合成或双模型音质/耗时对比。"""
  parser = argparse.ArgumentParser(description="Gemini TTS 单段合成与对比工具")
  parser.add_argument("--text", default=DEFAULT_TEXT, help="要合成的文案（可带语气指导前缀）")
  parser.add_argument("--model", default=None, help="TTS 模型，默认读 GEMINI_TTS_MODEL 或 gemini-3.8-flash-tts")
  parser.add_argument("--voice", default=None, help="预置音色，默认读 GEMINI_TTS_VOICE 或 Puck")
  parser.add_argument("--output", default="tts_outputs/demo.wav", help="输出 WAV 路径")
  parser.add_argument("--env-file", default=None, help="指定 .env 文件路径")
  parser.add_argument("--compare", action="store_true", help="同时跑 flash-tts 与 flash-lite-tts 对比")
  args = parser.parse_args()

  try:
    from google import genai
    from google.genai import types
    find_and_load_env(args.env_file)
  except ImportError as exc:
    raise SystemExit(
        "缺少依赖 google-genai / python-dotenv，请先在 .venv 中安装：pip install google-genai python-dotenv"
    ) from exc

  if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("未检测到 GEMINI_API_KEY，请先复制 .env.example 为 .env 并填入密钥。")

  model = args.model or os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
  voice = args.voice or os.getenv("GEMINI_TTS_VOICE", "Puck")

  # 必须显式指定 v1beta，否则 speechConfig 可能触发 400 INVALID_ARGUMENT
  client = genai.Client(http_options={"api_version": "v1beta"})

  if args.compare:
    out_dir = Path(args.output).parent
    for model_name in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
      out_file = out_dir / f"{model_name}_{voice}.wav"
      elapsed, size, mime = synthesize_speech(client, types, args.text, model_name, voice, out_file)
      print(f"[{model_name}] -> {out_file} ({elapsed:.2f}s, {size} bytes, {mime})")
    return

  out_file = Path(args.output)
  elapsed, size, mime = synthesize_speech(client, types, args.text, model, voice, out_file)
  print(f"[{model}] -> {out_file} ({elapsed:.2f}s, {size} bytes, {mime})")


if __name__ == "__main__":
  main()
