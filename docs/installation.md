# Installation

## Requirements

| Requirement | Notes |
|---|---|
| macOS 12+ (Monterey or later) | Required for mlx-whisper on Apple Silicon |
| Python 3.9+ | 3.11+ recommended |
| Apple Silicon (M1/M2/M3/M4) | Strongly recommended for real-time performance; Intel Macs fall back to faster-whisper on CPU |
| ~1 GB disk space | For the Whisper model download (~800 MB, one-time) |
| Internet access on first run | To download the Whisper model from Hugging Face |

---

## One-Time Setup

Run the setup script once from the project directory:

```bash
cd /path/to/custom_speech_to_text
bash setup.sh
```

The script:
1. Detects your Python 3 installation
2. Creates a virtual environment at `.venv/`
3. Installs all Python dependencies from `requirements.txt`
4. Runs `pip install -e .` to install the `voice-transcriber` console script
5. Creates `Voice Transcriber.command` — a double-clickable macOS launcher

---

## Launching

After setup, you can launch the app in any of these ways:

```bash
# Shell script (activates .venv automatically)
bash launch.sh

# Module invocation (requires .venv active)
source .venv/bin/activate
python -m voice_transcriber

# Console script (requires .venv active)
source .venv/bin/activate
voice-transcriber

# Direct script (no install needed)
./scripts/voice-transcriber
```

Or simply **double-click** `Voice Transcriber.command` in Finder. Drag it to your Dock for one-click access.

---

## First Run

On the first launch, Whisper downloads `mlx-community/whisper-large-v3-turbo` (~800 MB) from Hugging Face. This happens in the background and the status bar shows "Warming up…". Subsequent launches load the cached model and are ready in a few seconds.

---

## Dependencies

All dependencies are listed in `requirements.txt` and `pyproject.toml`:

| Package | Purpose |
|---|---|
| `PyQt6` | GUI framework |
| `mlx-whisper` | Primary transcription backend (Apple Silicon, MLX) |
| `faster-whisper` | Fallback transcription backend (CPU, CTranslate2) |
| `sounddevice` | Real-time audio capture (PortAudio bindings) |
| `soundfile` | WAV file writing (libsndfile bindings) |
| `numpy` | Audio signal processing (RMS computation) |
| `openai` | LLM API client (OpenAI-compatible endpoints) |

---

## Microphone Permissions

macOS requires explicit microphone permission. If the app cannot access audio:

1. Open **System Settings → Privacy & Security → Microphone**
2. Enable access for **Terminal** (or the app that launched it)
3. Restart the app

Use **Settings → Test Microphone** to verify your device is working before recording.

---

## Updating

To update after pulling new code:

```bash
# Re-run setup to pick up any new dependencies
bash setup.sh
```

The `pip install -e .` step is idempotent — it's safe to run multiple times.
