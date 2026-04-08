# Obsidian Notetaker

Real-time voice capture → Whisper transcription → AI-powered Markdown summary → Obsidian vault.

Built for **Apple Silicon Macs** (M1/M2/M3/M4). Uses mlx-whisper for near-real-time transcription directly on the Neural Engine, with a CPU fallback via faster-whisper for other hardware.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Platform](https://img.shields.io/badge/platform-macOS-lightgrey)
![Backend](https://img.shields.io/badge/whisper-mlx--whisper-orange)

---

## What It Does

1. **Records audio** from any input device via a live VU meter interface
2. **Transcribes in real time** using Whisper — segments are processed every 20 s while you speak
3. **Displays a timestamped transcript** as text arrives
4. **Generates an AI summary** (structured Markdown) via any OpenAI-compatible LLM API
5. **Saves to Obsidian** — transcript and summary as separate `.md` files in your vault

---

## Screenshot

```
┌──────────────────────────────────────────────────────────────────────┐
│  [⏺ Start Recording]  [████░░░░░]  Mic: [MacBook Pro Mic ▼]          │
│  Lang: [Czech ▼]  Ready (mlx-whisper ✓)              ⏱ 01:23  ⚙     │
├──────────────────────────────────────────────────────────────────────┤
│  LIVE TRANSCRIPT                                                      │
│  [00:00 → 00:08] Dnes se setkáváme, abychom probrali...              │
│  [00:08 → 00:21] Hlavním tématem je plánování sprintu.               │
├╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┤
│  AI SUMMARY  Model: [qwen3.5-122b ▼]  [✨ Generate Summary]          │
│  ## Key Topics                                                        │
│  Sprint planning and task allocation for the upcoming quarter...      │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Requirements

- macOS 12+ (Monterey or later)
- Python 3.9+
- Apple Silicon recommended (M1/M2/M3/M4) — falls back to CPU on Intel
- ~1 GB disk space for the Whisper model (downloaded once on first launch)

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/ChlupacTheBosmer/obsidian_notetaker.git
cd obsidian_notetaker
```

### 2. Configure credentials

```bash
cp config.example.json config.local.json
```

Edit `config.local.json` with your LLM API details:

```json
{
  "llm_base_url": "https://your-llm-api-endpoint/v1",
  "llm_api_key":  "sk-your-api-key",
  "llm_model":    "your-model-name",
  "obsidian_vault": "/path/to/your/vault"
}
```

`config.local.json` is gitignored and never committed. It supports any OpenAI-compatible endpoint (OpenAI, Azure, Ollama, LM Studio, e-INFRA CZ, …).

### 3. Run setup

```bash
bash setup.sh
```

This creates a `.venv`, installs all dependencies, and generates a double-clickable `Voice Transcriber.command` macOS launcher.

### 4. Launch

```bash
bash launch.sh
```

Or double-click **`Voice Transcriber.command`** in Finder. Drag it to your Dock for one-click access.

---

## Usage

| Step | Action |
|---|---|
| **Select mic** | Use the **Mic:** dropdown in the toolbar — takes effect immediately |
| **Set language** | Use **Lang:** dropdown (Auto / Czech / English) to improve detection accuracy |
| **Record** | Click **⏺ Start Recording** — transcript appears in real time |
| **Stop** | Click **⏹ Stop Recording** — remaining audio is flushed and transcribed |
| **Summarise** | Click **✨ Generate Summary** — LLM writes a structured Markdown summary |
| **Save** | Click **💾 Save to Obsidian** — writes `.md` files to your vault |

### Settings

Open **⚙ Settings** to configure:

- Obsidian vault path and subfolder names
- Whisper model variant
- LLM endpoint, API key, and default model
- Summary language (English / Czech)
- Custom summary prompt with `{language}` and `{transcript}` placeholders
- Segment duration and sample rate

---

## Project Structure

```
obsidian_notetaker/
├── src/
│   └── voice_transcriber/        # Python package
│       ├── config.py             # Settings loading (DEFAULTS + config.local.json + ~/.voice_transcriber.json)
│       ├── audio.py              # Microphone enumeration
│       ├── transcription.py      # mlx-whisper / faster-whisper backends
│       ├── llm.py                # Summary prompt template
│       ├── utils.py              # Shared helpers
│       └── ui/
│           ├── main_window.py    # MainWindow + entry point
│           ├── dialogs.py        # Settings and mic-test dialogs
│           ├── widgets.py        # LevelMeter widget
│           └── styles.py         # Qt stylesheets (Catppuccin Mocha)
├── scripts/
│   └── voice-transcriber         # Shell launcher (no install required)
├── docs/                         # Full documentation
│   ├── installation.md
│   ├── usage.md
│   ├── settings.md
│   ├── architecture.md
│   ├── troubleshooting.md
│   └── agent/onboarding.md       # AI agent onboarding guide
├── config.example.json           # Credential template — copy to config.local.json
├── pyproject.toml                # Package metadata + console_scripts
├── requirements.txt              # Pip dependencies
├── setup.sh                      # One-time setup script
└── launch.sh                     # Launch script
```

---

## Whisper Backends

| Backend | Hardware | Speed | Notes |
|---|---|---|---|
| **mlx-whisper** | Apple Silicon (M-series) | ~10× real-time | Uses Metal/Neural Engine via Apple MLX |
| **faster-whisper** | CPU (any) | ~1–2× real-time | CTranslate2, INT8 quantised |

The app tries mlx-whisper first and falls back automatically. Both use `whisper-large-v3-turbo` / `large-v3` by default (configurable).

---

## Configuration

Settings are merged from three sources (highest priority last):

| Source | Purpose |
|---|---|
| Built-in `DEFAULTS` | Application defaults, no credentials |
| `config.local.json` | Your credentials and overrides (gitignored) |
| `~/.voice_transcriber.json` | Preferences saved via the Settings UI |

---

## Documentation

Full documentation is in the [`docs/`](docs/) folder:

- [Installation](docs/installation.md)
- [Usage Guide](docs/usage.md)
- [Settings Reference](docs/settings.md)
- [Architecture](docs/architecture.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Agent Onboarding](docs/agent/onboarding.md)

---

## Dependencies

| Package | Purpose |
|---|---|
| `PyQt6` | Desktop GUI |
| `mlx-whisper` | Apple Silicon transcription backend |
| `faster-whisper` | CPU transcription fallback |
| `sounddevice` | Real-time audio capture |
| `soundfile` | WAV I/O |
| `numpy` | Audio signal processing |
| `openai` | LLM API client (OpenAI-compatible) |

---

## License

MIT
