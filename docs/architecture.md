# Architecture Overview

## Repository Layout

```
custom_speech_to_text/
├── src/
│   └── voice_transcriber/          # Python package
│       ├── __init__.py             # Package metadata (version)
│       ├── __main__.py             # Entry point: python -m voice_transcriber
│       ├── utils.py                # dbg(), fmt_time()
│       ├── config.py               # DEFAULTS, load_config(), save_config()
│       ├── audio.py                # list_input_devices(), log_all_devices()
│       ├── transcription.py        # Whisper backends, transcribe_file()
│       ├── llm.py                  # SUMMARY_PROMPT constant
│       └── ui/
│           ├── __init__.py
│           ├── styles.py           # _btn(), TEXTEDIT, COMBO stylesheets
│           ├── widgets.py          # LevelMeter(QWidget)
│           ├── dialogs.py          # MicTestDialog, SettingsDialog
│           └── main_window.py      # Signals, MainWindow, main()
├── scripts/
│   └── voice-transcriber           # Shell launcher (no install needed)
├── docs/
│   ├── index.md
│   ├── installation.md
│   ├── usage.md
│   ├── settings.md
│   ├── architecture.md             # (this file)
│   ├── troubleshooting.md
│   └── agent/
│       └── onboarding.md
├── recordings/                     # WAV segment files (git-ignored)
├── main.py                         # Backward-compat wrapper → calls __main__
├── launch.sh                       # Activates .venv, runs main.py
├── setup.sh                        # Creates .venv, installs deps, creates .command
├── requirements.txt                # Pip dependencies
└── pyproject.toml                  # Package metadata + console_scripts entry point
```

---

## Module Dependency Graph

```
main_window.py
  ├── utils.py          (dbg, fmt_time)
  ├── config.py         (load_config, save_config, RECORDINGS_DIR, DEFAULTS)
  ├── audio.py          (list_input_devices, log_all_devices)
  ├── transcription.py  (transcribe_file, _init_mlx, _init_faster_whisper, module ref)
  ├── llm.py            (SUMMARY_PROMPT)
  ├── styles.py         (_btn, TEXTEDIT, COMBO)
  ├── widgets.py        (LevelMeter)
  └── dialogs.py
        ├── utils.py
        ├── config.py   (DEFAULTS)
        ├── audio.py    (list_input_devices)
        ├── llm.py      (SUMMARY_PROMPT)
        ├── styles.py
        └── widgets.py  (LevelMeter)
```

All modules depend only on `utils.py` at most — there are no circular imports.

---

## Threading Model

The application has four threads:

| Thread | Role |
|---|---|
| **Qt main thread** | Renders UI, handles all Qt signals/slots |
| **Whisper init thread** | Loads and warms up the Whisper model at startup |
| **LLM model fetch thread** | Fetches available models from the API at startup |
| **Transcription worker thread** | Continuously drains `segment_queue` and calls Whisper |

Additionally, the **PortAudio callback** runs in a C-level PortAudio thread (not a Python thread). This callback must be minimal and non-blocking.

### Thread Safety Rules

1. **Never call Qt from a non-Qt thread directly.** All UI updates from background threads go through `pyqtSignal` emissions.
2. **Audio callback → Qt main thread** bridge: `Signals.level_updated` (a `pyqtSignal(float)`) is emitted from the PortAudio C thread. Qt's auto-connection queues this safely. **Do not use `QTimer.singleShot` from the PortAudio thread** — it is not thread-safe in PyQt6.
3. **MicTestDialog** uses a class-level `_level_sig = pyqtSignal(float)` for the same reason. The signal must be defined at class level (not instance level) to work as a Qt signal.
4. **`audio_frames` list** is protected by `frames_lock` (a `threading.Lock`). The PortAudio callback appends to it; the segment flush reads and clears it.
5. **`transcript_parts` list** is protected by `transcript_lock`.

---

## Audio Pipeline

```
Microphone
    │
    ▼ PortAudio C callback (16 kHz, mono, int16, blocksize=1600)
    │   → appends to audio_frames[]
    │   → emits level signal (RMS)
    │
    ▼ segment_loop thread (sleeps segment_duration seconds)
    │   _flush_segment(): pops audio_frames, writes WAV, puts path on segment_queue
    │
    ▼ transcription_worker thread (blocks on segment_queue)
        transcribe_file(wav_path, cfg)
            → mlx_whisper.transcribe() or faster_whisper.transcribe()
            → returns [{start, end, text}, ...]
        → emits transcript_block signal
        → MainWindow._on_transcript_block() appends to UI
```

---

## Configuration System

Config is stored at `~/.voice_transcriber.json` as flat JSON. At startup, `load_config()` merges the on-disk dict with `DEFAULTS`, so new config keys added in future versions are automatically populated with their defaults.

`save_config()` writes the entire dict — there is no partial update. The toolbar dropdowns (Mic, Lang) modify `self.cfg` in-place immediately without saving; they are only persisted if the user explicitly saves from Settings.

---

## Whisper Backend Selection

At startup, `_init_whisper_bg()` tries:
1. `mlx_whisper` (Apple Silicon MLX) — fast, runs on Neural Engine
2. `faster_whisper` (CTranslate2 CPU) — cross-platform fallback

Both backends are behind a common `transcribe_file(wav_path, cfg)` function that reads `WHISPER_BACKEND` to dispatch. Backend globals (`_mlx_mod`, `_fw_model`, `WHISPER_BACKEND`) live in `transcription.py` at module scope; `main_window.py` accesses them via the module reference `_transcription` (not via `from ... import`) to always see the updated values after initialisation.

---

## LLM Integration

The summary uses the [OpenAI Python SDK](https://github.com/openai/openai-python) with a configurable `base_url`, making it compatible with any OpenAI-compatible API. The full transcript is concatenated into a single prompt with the `SUMMARY_PROMPT` template and sent as a single `chat.completions.create` call with `max_tokens=4000`.

The LLM client (`self.llm_client`) is created once at startup and refreshed when Settings are saved.

---

## Styling

The UI uses the **Catppuccin Mocha** dark palette throughout:

| Role | Colour |
|---|---|
| Background | `#1e1e2e` |
| Surface | `#313244` |
| Border / inactive | `#585b70` |
| Text | `#cdd6f4` |
| Muted text | `#7f849c` |
| Green (success, record start) | `#a6e3a1` |
| Yellow (warning, loading) | `#f9e2af` |
| Red (error, recording active) | `#f38ba8` |
| Blue (stop button, LLM) | `#1e66f5` |
| Purple (summary) | `#8839ef` |

Stylesheet constants live in `ui/styles.py` and are imported by both `dialogs.py` and `main_window.py`.
