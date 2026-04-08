"""Whisper transcription backends: mlx-whisper (Apple Silicon) and faster-whisper (CPU)."""

import os
import tempfile
from typing import Optional, List, Dict

import numpy as np

from .utils import dbg

_mlx_mod = None
_fw_model = None
WHISPER_BACKEND: Optional[str] = None


def _init_mlx() -> bool:
    """Attempt to import and register the mlx-whisper backend."""
    global _mlx_mod, WHISPER_BACKEND
    try:
        import mlx_whisper
        _mlx_mod = mlx_whisper
        WHISPER_BACKEND = "mlx"
        dbg("Whisper backend: mlx-whisper imported")
        return True
    except ImportError as e:
        dbg(f"mlx-whisper unavailable: {e}")
        return False


def _init_faster_whisper(model_name: str) -> bool:
    """Attempt to load a faster-whisper model as the active backend."""
    global _fw_model, WHISPER_BACKEND
    try:
        from faster_whisper import WhisperModel
        dbg(f"Loading faster-whisper '{model_name}'…")
        _fw_model = WhisperModel(model_name, device="cpu", compute_type="int8")
        WHISPER_BACKEND = "faster_whisper"
        dbg("faster-whisper loaded")
        return True
    except Exception as e:
        dbg(f"faster-whisper error: {e}")
        return False


def warmup(model_id: str, sample_rate: int) -> None:
    """Transcribe a short silence to warm up (pre-load) the mlx-whisper model."""
    import soundfile as sf
    silence = np.zeros(int(sample_rate * 0.5), dtype=np.int16)
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(tmp.name, silence, sample_rate)
    tmp.close()
    dbg(f"Warm-up: transcribing {tmp.name}")
    _mlx_mod.transcribe(tmp.name, path_or_hf_repo=model_id, verbose=False)
    os.unlink(tmp.name)
    dbg("Warm-up complete")


def transcribe_file(wav_path: str, cfg: Dict) -> List[Dict]:
    """Transcribe a WAV file using the active backend; returns a list of segment dicts."""
    lang = cfg.get("language") or None          # "" → None (auto-detect)
    task = "translate" if cfg.get("translate_to_english") else "transcribe"
    dbg(f"Transcribing: {wav_path}  backend={WHISPER_BACKEND} "
        f"lang={lang!r} task={task}")
    try:
        if WHISPER_BACKEND == "mlx":
            result = _mlx_mod.transcribe(
                wav_path,
                path_or_hf_repo=cfg["whisper_model_mlx"],
                verbose=False,
                language=lang,
                task=task,
            )
            segs = result.get("segments", [])
            dbg(f"  → {len(segs)} segments")
            return segs
        elif WHISPER_BACKEND == "faster_whisper":
            segs_gen, info = _fw_model.transcribe(
                wav_path, beam_size=5, vad_filter=True,
                language=lang,
                task=task,
            )
            segs = [{"start": s.start, "end": s.end, "text": s.text}
                    for s in segs_gen]
            dbg(f"  → {len(segs)} segments, lang={info.language}")
            return segs
    except Exception as e:
        dbg(f"[ERROR] transcribe_file: {e}")
    return []
