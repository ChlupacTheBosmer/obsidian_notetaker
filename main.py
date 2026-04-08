#!/usr/bin/env python3
"""
Backward-compatible entry point.

The application has been refactored into the src/voice_transcriber package.
This file lets existing launch.sh / .command launchers keep working without
changes by injecting src/ into sys.path before importing the package.

Preferred launch methods (after running setup.sh):
  python -m voice_transcriber        # module invocation
  voice-transcriber                  # console script from pyproject.toml
  bash launch.sh                     # activates .venv, then runs this file
  double-click "Voice Transcriber.command"
"""

import sys
from pathlib import Path

# Make sure src/ is on the path even without pip install -e .
_src = Path(__file__).parent / "src"
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))

from voice_transcriber.__main__ import *  # noqa: F401, F403 — re-export entry point
