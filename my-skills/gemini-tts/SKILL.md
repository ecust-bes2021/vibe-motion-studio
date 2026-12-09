---
name: gemini-tts
description: 使用 Google Gemini TTS（gemini-3.8-flash-tts / gemini-3.8-flash-lite-tts）生成单段测试或批量分段口播 WAV，并输出同时兼容 Remotion <Audio> 与 motion-showreel narration.mjs 的真实时间戳 JSON；内置多音字/数字量词发音预检与 .env 安全规范。
---

# Gemini TTS 配音与时间轴生成 Skill

本 Skill 封装了在视频制作中可跨项目直接复用的 **Gemini 语音合成（TTS）** 工作流，支持 **路线 A（Remotion）**、**路线 B（`motion-showreel`）** 与 **路线 C（混合模式）**。

---

## 1. 环境初始化与安全红线

- **绝对禁止将真实 `GEMINI_API_KEY` 提交进 Git**。本仓库 `.gitignore` 已忽略 `.env`、`.env.*`、`.venv/` 与 `tts_outputs/`，仓库内仅保留 `.env.example` 模板。
- 在当前 Skill 目录或目标视频项目根目录创建 `.env`：
  ```sh
  cp my-skills/gemini-tts/.env.example .env
  # 编辑 .env 填入 GEMINI_API_KEY
  ```
- 安装 Python 依赖（推荐独立 `.venv`）：
  ```sh
  python3 -m venv my-skills/gemini-tts/.venv
  my-skills/gemini-tts/.venv/bin/pip install google-genai python-dotenv
  ```

---

## 2. 必须记住的 3 条避坑规则

1. **必须显式指定 `v1beta` API 版本**：`genai.Client(http_options={"api_version": "v1beta"})`，否则 `speech_config` 会报 `400 INVALID_ARGUMENT`。
2. **音频封装自适应**：`gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts` 通常直接返回带 `RIFF` 头的 `audio/wav`；若切到返回裸 PCM 的配置，脚本已内置按 `24kHz / 16-bit / mono` 写 WAV 的兜底逻辑。
3. **多音字与数字量词「画面 vs 口播」分离规范**（极重要）：
   - 画面上保留真实业务格式（例如：`缺失琵琶腿2件`、`100%`）；
   - **专门给 TTS 读的文本（`ttsText`）必须写成汉字读音**（例如：`缺失琵琶腿两件`、`百分之百`），避免把「2件」读成「二件」。
   - 正式调用 API 前先运行 `--dry-run`，脚本会自动扫描数字+量词、百分比、多位编号与英文缩写并给出提醒。

---

## 3. 快速用法

### 3.1 批量分段合成 + 真实时间轴（主力工作流）

支持 `.txt` / `.md`（按行分段，可用 `s0 | 文案` 自定义 ID）或 `.json`（支持区分画面 `text` 与发音 `ttsText`）：

```json
{
  "segments": [
    { "id": "s0", "text": "大家好！今天学习门店货品签收。", "ttsText": "用轻快清晰的语气朗读：大家好！今天学习门店货品签收。" },
    { "id": "s1", "text": "实收19件，缺失琵琶腿2件。", "ttsText": "实收十九件，缺失琵琶腿两件。" }
  ]
}
```

1. **先跑预检（不消耗 API 配额）**：
   ```sh
   python3 my-skills/gemini-tts/scripts/batch_tts.py --script script.json --dry-run
   ```
2. **正式批量生成分段 WAV + `narration.wav` + `narration.json`**：
   ```sh
   python3 my-skills/gemini-tts/scripts/batch_tts.py \
     --script script.json \
     --out-dir ./tts_outputs \
     --model gemini-3.8-flash-tts \
     --voice Puck \
     --fps 30 \
     --gap 0.15
   ```
   输出物：
   - `tts_outputs/segments/<id>.wav`（默认经 `ffmpeg` 统一为 `48kHz / stereo / pcm_s16le`）
   - `tts_outputs/narration.wav`（完整拼接音轨）
   - `tts_outputs/narration.json`（含精确 `start`、`end`、`duration`、`startFrame`、`durationInFrames`）

### 3.2 单句试音与模型对比

```sh
python3 my-skills/gemini-tts/scripts/tts_demo.py \
  --text "用轻快亲切的语气朗读：先核验，再标注，拍下照片好追溯！" \
  --voice Puck \
  --compare
```

---

## 4. 与两大视频引擎的无缝对接

- **对接路线 A（Remotion React 工程）**：
  - 将 `tts_outputs/segments/*.wav` 放入 Remotion `public/audio/`，直接读取 `narration.json` 中每个分段的 `startFrame` 与 `durationInFrames`：
    ```tsx
    {timeline.segments.map((seg) => (
      <Sequence key={seg.id} from={seg.startFrame} durationInFrames={seg.durationInFrames}>
        <Audio src={staticFile(`audio/${seg.file}`)} />
      </Sequence>
    ))}
    ```
- **对接路线 B（`motion-showreel` 引擎）**：
  - 将 `--out-dir` 直接指向 `<project>/audio`，生成的 `audio/narration.wav` 与 `audio/narration.json` 可直接配合 `narration.mjs mix`（或导入 `import`）以及 `timeline.js` 的 `NARRATION` 区间使用，**严禁反过来裁剪口播迁就画面**。

---

## 5. 模型与预置音色速查

- **常用模型**：
  - `gemini-3.8-flash-tts`：音质与情绪表现最佳（主力推荐）
  - `gemini-3.8-flash-lite-tts`：响应更快、成本更低（适合草稿预览与高并发）
- **常用预置音色**：`Puck`（轻快自然男声）、`Zephyr`（明亮）、`Charon`（沉稳解说）、`Kore`（坚定清晰）、`Fenrir`（热情）、`Leda`（年轻）、`Aoede`、`Algieba`、`Callirrhoe`。
- **多人对话（Multi-Speaker）**：可在 `types.SpeechConfig` 中改用 `multi_speaker_voice_config` 为不同 `speaker` 分配对应 `prebuilt_voice_config`。
