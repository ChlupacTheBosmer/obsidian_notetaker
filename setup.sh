#!/usr/bin/env bash
# setup.sh — one-time setup for Voice Transcriber
# Run once: bash setup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"

echo "=== Voice Transcriber Setup ==="
echo ""

# Check Python 3.10+
PYTHON=$(command -v python3 || true)
if [ -z "$PYTHON" ]; then
    echo "ERROR: python3 not found. Install Python 3.10+ from https://www.python.org"
    exit 1
fi

PY_VER=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "Python: $PYTHON ($PY_VER)"

# Create virtual environment
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment at $VENV_DIR …"
    "$PYTHON" -m venv "$VENV_DIR"
else
    echo "Virtual environment already exists."
fi

source "$VENV_DIR/bin/activate"

echo ""
echo "Installing dependencies…"
pip install --upgrade pip --quiet
pip install -r "$SCRIPT_DIR/requirements.txt"

echo ""
echo "Installing voice-transcriber package (editable)…"
pip install -e "$SCRIPT_DIR" --quiet

echo ""
echo "=== Setup complete! ==="
echo ""
echo "To launch:"
echo "  bash launch.sh                             # shell script"
echo "  voice-transcriber                          # console script (after setup)"
echo "  python -m voice_transcriber               # module invocation"
echo "  double-click 'Voice Transcriber.command'  # macOS launcher (see below)"
echo ""

# Create a double-clickable .command file (macOS)
LAUNCHER="$SCRIPT_DIR/Voice Transcriber.command"
cat > "$LAUNCHER" << 'EOF'
#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/.venv/bin/activate"
python -m voice_transcriber
EOF
chmod +x "$LAUNCHER"
echo "Created: '$LAUNCHER'"
echo "  → You can double-click this file to launch the app."
echo "  → Drag it to your Dock for quick access."
echo ""
echo "NOTE: On first launch, Whisper (~800 MB) will be downloaded automatically."
echo "      Subsequent launches are instant."
