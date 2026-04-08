"""Audio device enumeration helpers."""

from typing import List, Dict

import sounddevice as sd

from .utils import dbg


def list_input_devices() -> List[Dict]:
    """Return list of dicts {index, name, channels} for input-capable devices."""
    devices = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            devices.append({
                "index": i,
                "name": d["name"],
                "channels": d["max_input_channels"],
            })
    return devices


def log_all_devices() -> None:
    """Log all available audio devices to debug output."""
    dbg("=== Available audio devices ===")
    default_in = sd.default.device[0]
    for i, d in enumerate(sd.query_devices()):
        marker = " ← default input" if i == default_in else ""
        dbg(
            f"  [{i}] {d['name']}  "
            f"(in={d['max_input_channels']}, out={d['max_output_channels']})"
            f"{marker}"
        )
    dbg("=== End of device list ===")
