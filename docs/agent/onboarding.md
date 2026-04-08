# Agent Onboarding Guide

This document is written for an AI agent that is starting work on this repository without any prior context. Read it completely before making changes.

---

## What This Repository Is

A macOS desktop application that:
1. Captures audio from a microphone in real time
2. Transcribes it using Whisper (Apple Silicon MLX or CPU fallback)
3. Generates an AI-written Markdown summary via an OpenAI-compatible LLM API
4. Saves transcript and summary as Markdown files to an Obsidian vault

The app is a single PyQt6 window with no web components, no database, and no network server. All state lives in memory during a session and in `~/.voice_transcriber.json` between sessions.

---

## Key Files and Their Roles

| File | What it does |
|---|---|
| `src/voice_transcriber/utils.py` | `dbg()` (timestamped print), `fmt_time()` — imported by every other module |
| `src/voice_transcriber/config.py` | `DEFAULTS` dict, `load_config()`, `save_config()`, `CONFIG_PATH`, `RECORDINGS_DIR` |
| `src/voice_transcriber/audio.py` | `list_input_devices()`, `log_all_devices()` — wraps sounddevice |
| `src/voice_transcriber/transcription.py` | Whisper backend init and `transcribe_file()` — **module-level mutable globals** (see below) |
| `src/voice_transcriber/llm.py` | `SUMMARY_PROMPT` string constant only |
| `src/voice_transcriber/ui/styles.py` | `_btn()`, `TEXTEDIT`, `COMBO` — Qt stylesheets (Catppuccin Mocha) |
| `src/voice_transcriber/ui/widgets.py` | `LevelMeter(QWidget)` — animated gradient VU bar |
| `src/voice_transcriber/ui/dialogs.py` | `MicTestDialog`, `SettingsDialog` |
| `src/voice_transcriber/ui/main_window.py` | `Signals(QObject)`, `MainWindow(QMainWindow)`, `main()` — the entire app logic |
| `src/voice_transcriber/__main__.py` | Dependency check + calls `main()`. Entry point for `python -m voice_transcriber` |
| `main.py` | Thin backward-compat wrapper: adds `src/` to `sys.path`, then imports `__main__` |
| `pyproject.toml` | Package definition; `voice-transcriber` console script → `main_window:main` |
| `setup.sh` | Creates `.venv`, installs deps + `pip install -e .`, writes `.command` launcher |
| `launch.sh` | Activates `.venv`, runs `main.py` |
| `requirements.txt` | Pip dependency list (same as `pyproject.toml` `dependencies`) |

---

## Critical Architectural Constraints

### 1. Thread safety for Qt UI updates
**Rule:** Never call any Qt widget method from a non-Qt thread.

All background threads (Whisper init, LLM fetch, transcription worker) communicate with the UI exclusively through `pyqtSignal` emissions. The `Signals` class in `main_window.py` defines all signals. This is non-negotiable — calling Qt methods from background threads will cause crashes or silent data corruption.

**Special case — PortAudio callback thread:** The audio callback (`_audio_callback`, `_audio_cb`) runs in a C-level PortAudio thread, not a Python thread. `QTimer.singleShot(0, ...)` is NOT safe from this thread. Use `pyqtSignal.emit()` instead (Qt auto-queues the call). `MicTestDialog` has a class-level `_level_sig = pyqtSignal(float)` for exactly this reason — it **must** be a class attribute, not an instance attribute.

### 2. Whisper backend globals in `transcription.py`
`transcription.py` uses three module-level globals: `_mlx_mod`, `_fw_model`, `WHISPER_BACKEND`. The init functions use `global` to set them. `main_window.py` imports the **module** (`from .. import transcription as _transcription`) rather than the variables, so it always reads the current value:

```python
# CORRECT — reads current module attribute after init
_transcription._init_mlx()
_transcription._mlx_mod.transcribe(...)

# WRONG — snapshot at import time, will be None forever
from ..transcription import _mlx_mod
_mlx_mod.transcribe(...)  # AttributeError: NoneType
```

If you add new functions that need these globals, follow the same pattern.

### 3. Config dict is shared mutable state
`self.cfg` in `MainWindow` is the live config dict. The toolbar dropdowns (Mic, Lang) modify it immediately in-place. `SettingsDialog` works on a copy and only updates `self.cfg` when the user saves. Never replace `self.cfg` with a new dict reference from a background thread.

### 4. Audio frame buffer
`self.audio_frames` (list of numpy arrays) is written by the PortAudio callback and read+cleared by `_flush_segment()`. Both accesses are protected by `self.frames_lock`. The pattern is:
```python
with self.frames_lock:
    frames = self.audio_frames.copy()
    self.audio_frames = []
```
Never hold the lock while calling sounddevice/soundfile — deadlock risk.

---

## How to Add a Feature

### Adding a new setting
1. Add the key and default value to `DEFAULTS` in `config.py`
2. Add a UI widget in `SettingsDialog.__init__()` in `dialogs.py`
3. Read and write the value in `SettingsDialog._save()`
4. Use `self.cfg.get("your_key", default)` wherever needed in `main_window.py`
5. No migration needed — missing keys fall back to DEFAULTS at load time

### Adding a new UI widget to the toolbar
The top bar is built in `MainWindow._build_ui()` → `top_l` (a `QHBoxLayout`). Add your widget there. For immediate-effect changes (like the mic/lang dropdowns), connect `currentIndexChanged` to a method that updates `self.cfg` in-place.

### Adding a new Whisper backend
1. Add a `_init_<backend>()` function in `transcription.py` following the existing pattern (sets globals, returns bool)
2. Add a dispatch branch in `transcribe_file()`
3. Update `_init_whisper_bg()` in `main_window.py` to try the new backend

### Changing the summary prompt template
Edit `SUMMARY_PROMPT` in `llm.py`. The two required placeholders are `{transcript}` and `{language}`. The `_summarise_bg()` method in `main_window.py` formats them with a `try/except KeyError` fallback for custom prompts that may omit `{language}`.

---

## Things to Avoid

- **Do not mock sounddevice or PyQt6 in tests** — their behaviour with real audio hardware is what matters
- **Do not add async/await** — the app uses a threading model with explicit locks; mixing asyncio would require a major rewrite
- **Do not store large objects in `self.cfg`** — it is serialised to JSON on every Settings save
- **Do not change the `RECORDINGS_DIR` default path** without updating the user-facing documentation and migration logic
- **Do not call `save_config()` on every keystroke** — it should only be called when the user explicitly saves Settings
- **Do not replace `self.cfg` from a background thread** — race condition with main thread reads

---

## Running the App

```bash
# Requires .venv created by setup.sh
source .venv/bin/activate
python main.py
# or
python -m voice_transcriber
# or (after pip install -e .)
voice-transcriber
```

There are no automated tests in this repository. Verify changes by running the app and exercising the affected feature manually.

---

## Config File Location

`~/.voice_transcriber.json` — plain JSON, safe to edit by hand. Delete it to reset all settings to defaults.

---

## Whisper Model Cache

mlx-whisper downloads models to `~/.cache/huggingface/hub/`. The default model (`mlx-community/whisper-large-v3-turbo`) is ~800 MB. Subsequent launches use the cache and are fast.

---

## Key Decisions and Their Rationale

| Decision | Why |
|---|---|
| Single-file originally → modular package | Maintainability; single file grew to 1464 lines |
| mlx-whisper as primary backend | 5-10× faster than faster-whisper on Apple Silicon M-series |
| Segment-based transcription (not streaming) | Whisper works on fixed audio chunks, not streaming audio frames |
| Class-level `pyqtSignal` on MicTestDialog | Instance-level signals don't work as Qt signals in PyQt6 (must be class attribute) |
| `QTimer.singleShot` banned from PortAudio callback | Not thread-safe in PyQt6; causes intermittent crashes |
| OpenAI SDK with configurable base_url | Works with the e-INFRA CZ endpoint, Ollama, LM Studio, or official OpenAI |
| WAV files kept after recording | Allows re-transcription without re-recording; user deletes manually |
| Catppuccin Mocha dark palette | Consistent dark theme; colour variables are in `ui/styles.py` |
