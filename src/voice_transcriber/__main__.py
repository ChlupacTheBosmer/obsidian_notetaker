#!/usr/bin/env python3
"""
Entry point for:  python -m voice_transcriber

Performs a user-friendly dependency check before importing Qt and the full
application, so a missing package yields a clear install instruction rather
than a raw ImportError traceback.
"""

import sys

# ── Dependency check ──────────────────────────────────────────────────────────
MISSING = []

try:
    import sounddevice  # noqa: F401
    import soundfile    # noqa: F401
except ImportError as e:
    MISSING.append("sounddevice soundfile")
    print(f"[MISSING] {e}")

try:
    from openai import OpenAI  # noqa: F401
except ImportError as e:
    MISSING.append("openai")
    print(f"[MISSING] {e}")

try:
    from PyQt6.QtWidgets import QApplication  # noqa: F401
except ImportError as e:
    MISSING.append("PyQt6")
    print(f"[MISSING] {e}")

if MISSING:
    print(f"\n[FATAL] Missing packages: {', '.join(MISSING)}")
    print("Run:  pip install " + " ".join(MISSING))
    sys.exit(1)

# ── Launch ────────────────────────────────────────────────────────────────────
from .ui.main_window import main  # noqa: E402

main()
