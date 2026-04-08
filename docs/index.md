# Voice Transcriber — Documentation

Real-time voice capture → Whisper transcription → AI-powered Markdown summary → Obsidian.

---

## Quick Start

```bash
# 1. One-time setup
bash setup.sh

# 2. Launch
bash launch.sh
# or double-click "Voice Transcriber.command"
```

---

## Documentation Index

| Document | Description |
|---|---|
| [Installation](installation.md) | Full setup instructions, requirements, first-run notes |
| [Usage Guide](usage.md) | How to record, transcribe, summarise, and save |
| [Settings Reference](settings.md) | All settings explained with defaults |
| [Architecture](architecture.md) | How the app works under the hood |
| [Troubleshooting](troubleshooting.md) | Common problems and solutions |

---

## What It Does

1. **Captures audio** from any input device via PortAudio / sounddevice
2. **Transcribes segments** every N seconds using Whisper (mlx-whisper on Apple Silicon, faster-whisper on CPU)
3. **Displays a live transcript** with timestamps as you speak
4. **Generates an AI summary** by sending the full transcript to any OpenAI-compatible LLM
5. **Saves Markdown files** to your Obsidian vault (transcript + summary in configurable subfolders)

---

## Key Features

- **Apple Silicon optimised** — uses mlx-whisper for near-real-time transcription on M-series chips
- **Segment-based recording** — audio is chunked every 20 s (configurable) so transcription runs continuously while you speak
- **Language selector** — force Czech / English detection or leave on Auto
- **Auto-translate** — Whisper can translate any language to English natively
- **Customisable summary prompt** — full control over what the LLM produces and in which language
- **Live VU meter** — gradient level meter with peak hold so you can verify your mic is working
- **Dark theme** — Catppuccin Mocha palette throughout
