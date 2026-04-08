"""Application configuration: defaults, load, and save."""

import json
from pathlib import Path
from typing import Dict, Any

from .utils import dbg

CONFIG_PATH = Path.home() / ".voice_transcriber.json"

# Project root is three levels up from this file: src/voice_transcriber/config.py
PROJECT_ROOT = Path(__file__).parent.parent.parent
RECORDINGS_DIR = PROJECT_ROOT / "recordings"

# Local config file: copy config.example.json → config.local.json and fill in
# your credentials. This file is gitignored and never committed.
LOCAL_CONFIG_PATH = PROJECT_ROOT / "config.local.json"

DEFAULTS: Dict[str, Any] = {
    "obsidian_vault":       str(Path.home() / "Documents"),
    "transcript_subfolder": "Transcripts",
    "summary_subfolder":    "Summaries",
    "audio_save_dir":       str(RECORDINGS_DIR),
    "input_device":         -1,           # -1 = system default
    "whisper_model_mlx":    "mlx-community/whisper-large-v3-turbo",
    "whisper_model_fw":     "large-v3",
    "llm_base_url":         "",      # set in config.local.json
    "llm_api_key":          "",      # set in config.local.json
    "llm_model":            "",      # set in config.local.json
    "segment_duration":     20,
    "sample_rate":          16000,
    "language":             "",      # "" = auto-detect, "cs", "en", …
    "translate_to_english": False,   # Whisper task="translate"
    "summary_language":     "en",    # output language for the AI summary
    "summary_prompt":       "",      # custom prompt; empty = use built-in default
}


def load_config() -> Dict:
    """Load config, merging three sources in priority order (highest last):
    1. DEFAULTS — application defaults, no credentials
    2. config.local.json — project-level credentials (gitignored, never committed)
    3. ~/.voice_transcriber.json — user preferences saved through the Settings UI
    """
    cfg = dict(DEFAULTS)

    # Layer 2: project-local credentials (gitignored)
    if LOCAL_CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(LOCAL_CONFIG_PATH.read_text()))
            dbg(f"Local config loaded from {LOCAL_CONFIG_PATH}")
        except Exception as e:
            dbg(f"Local config load error: {e}")
    else:
        dbg("No config.local.json found — LLM credentials will be empty until set in Settings")

    # Layer 3: persisted user preferences (highest priority)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text()))
            dbg(f"User config loaded from {CONFIG_PATH}")
        except Exception as e:
            dbg(f"User config load error: {e}")

    return cfg


def save_config(cfg: Dict) -> None:
    """Persist config dict to disk as JSON."""
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2))
    dbg(f"Config saved to {CONFIG_PATH}")
