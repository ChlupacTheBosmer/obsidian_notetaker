"""Main application window, Qt signals container, and CLI entry point."""

import queue
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import sounddevice as sd
import soundfile as sf
from openai import OpenAI

from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QSplitter, QTextEdit, QPushButton,
    QVBoxLayout, QWidget,
)
from PyQt6.QtCore import Qt, QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QTextCursor

from .. import transcription as _transcription
from ..audio import list_input_devices, log_all_devices
from ..config import RECORDINGS_DIR, load_config, save_config
from ..llm import SUMMARY_PROMPT
from ..utils import dbg, fmt_time
from .dialogs import MicTestDialog, SettingsDialog
from .styles import COMBO, TEXTEDIT, _btn
from .widgets import LevelMeter


# ─────────────────────────────────────────────────────────────────────────────
# Qt signals container (lives on main thread; used by background threads)
# ─────────────────────────────────────────────────────────────────────────────
class Signals(QObject):
    status_changed   = pyqtSignal(str, str)   # message, css-colour
    transcript_block = pyqtSignal(str)         # new text block
    models_loaded    = pyqtSignal(list)
    summary_ready    = pyqtSignal(str)
    summary_error    = pyqtSignal(str)
    recording_done   = pyqtSignal()
    level_updated    = pyqtSignal(float)       # 0.0 – 1.0 RMS level


# ─────────────────────────────────────────────────────────────────────────────
# Main window
# ─────────────────────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):

    # (label, language code stored in cfg)
    _LANG_OPTIONS = [("Auto", ""), ("Czech", "cs"), ("English", "en")]

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Voice Transcriber")
        self.resize(1100, 820)
        self.setStyleSheet("background-color: #1e1e2e;")

        dbg("=== Voice Transcriber (PyQt6) starting ===")
        dbg(f"Python {sys.version}")
        log_all_devices()

        # ── State ──────────────────────────────────────────────────────────
        self.cfg                  = load_config()
        self.sig                  = Signals()
        self.is_recording         = False
        self.audio_frames: List[np.ndarray] = []
        self.frames_lock          = threading.Lock()
        self.segment_queue: queue.Queue = queue.Queue()
        self.transcript_parts: List[str] = []
        self.transcript_lock      = threading.Lock()
        self.total_audio_elapsed  = 0.0
        self.wall_start: Optional[float] = None
        self.audio_stream         = None
        self.whisper_ready        = False
        self.llm_client: Optional[Any] = None
        self._audio_cb_calls      = 0
        self._session_stamp       = ""
        self._segment_index       = 0
        self._audio_dir: Path     = RECORDINGS_DIR

        # ── Build UI ───────────────────────────────────────────────────────
        self._build_ui()

        # ── Wire signals ───────────────────────────────────────────────────
        self.sig.status_changed.connect(self._on_status)
        self.sig.transcript_block.connect(self._on_transcript_block)
        self.sig.models_loaded.connect(self._on_models_loaded)
        self.sig.summary_ready.connect(self._on_summary_ready)
        self.sig.summary_error.connect(self._on_summary_error)
        self.sig.recording_done.connect(self._on_recording_done)
        self.sig.level_updated.connect(self._level_meter.set_level)

        # ── Timers ─────────────────────────────────────────────────────────
        self._clock = QTimer()
        self._clock.timeout.connect(self._tick_timer)
        self._clock.start(500)

        # ── Background threads ─────────────────────────────────────────────
        threading.Thread(target=self._init_whisper_bg,      daemon=True).start()
        threading.Thread(target=self._fetch_models_bg,      daemon=True).start()
        threading.Thread(target=self._transcription_worker, daemon=True).start()
        dbg("Background threads started")

    # ─────────────────────────────────────────────────────────────────────────
    # Device helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _populate_device_combo(self) -> None:
        self._dev_combo.blockSignals(True)
        self._dev_combo.clear()
        self._dev_map = [-1]
        self._dev_combo.addItem("System Default")
        cur = int(self.cfg.get("input_device", -1))
        for d in list_input_devices():
            self._dev_combo.addItem(f"[{d['index']}] {d['name']}")
            self._dev_map.append(d["index"])
            if d["index"] == cur:
                self._dev_combo.setCurrentIndex(len(self._dev_map) - 1)
        self._dev_combo.blockSignals(False)
        dbg(f"Device combo: {len(self._dev_map)-1} devices, selected={cur}")

    def _on_device_changed(self, idx: int) -> None:
        if 0 <= idx < len(self._dev_map):
            self.cfg["input_device"] = self._dev_map[idx]
            dbg(f"Input device → {self._dev_map[idx]}")

    def _init_lang_combo(self) -> None:
        cur = self.cfg.get("language", "")
        for i, (label, code) in enumerate(self._LANG_OPTIONS):
            self._lang_combo.addItem(label)
            if code == cur:
                self._lang_combo.setCurrentIndex(i)

    def _on_lang_changed(self, idx: int) -> None:
        if 0 <= idx < len(self._LANG_OPTIONS):
            code = self._LANG_OPTIONS[idx][1]
            self.cfg["language"] = code
            dbg(f"Language → {code!r}")

    # ─────────────────────────────────────────────────────────────────────────
    # UI construction
    # ─────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        central = QWidget()
        central.setStyleSheet("background-color: #1e1e2e;")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Top bar ────────────────────────────────────────────────────────
        top = QFrame()
        top.setFixedHeight(54)
        top.setStyleSheet("background-color: #181825;")
        top_l = QHBoxLayout(top)
        top_l.setContentsMargins(14, 0, 14, 0)
        top_l.setSpacing(10)

        self.record_btn = QPushButton("⏺  Start Recording")
        self.record_btn.setStyleSheet(_btn("#e64553", "#c93444", 13))
        self.record_btn.clicked.connect(self.toggle_recording)
        top_l.addWidget(self.record_btn)

        # Level meter right after the record button
        self._level_meter = LevelMeter()
        self._level_meter.setFixedWidth(160)
        top_l.addWidget(self._level_meter)

        # Device selector — quick access without opening Settings
        dev_lbl = QLabel("Mic:")
        dev_lbl.setStyleSheet("color: #7f849c; font-size: 11px; margin-left: 6px;")
        top_l.addWidget(dev_lbl)
        self._dev_combo = QComboBox()
        self._dev_combo.setStyleSheet(COMBO)
        self._dev_combo.setMaximumWidth(230)
        self._dev_map: List[int] = []
        self._populate_device_combo()
        self._dev_combo.currentIndexChanged.connect(self._on_device_changed)
        top_l.addWidget(self._dev_combo)

        # Language selector
        lang_lbl = QLabel("Lang:")
        lang_lbl.setStyleSheet("color: #7f849c; font-size: 11px; margin-left: 6px;")
        top_l.addWidget(lang_lbl)
        self._lang_combo = QComboBox()
        self._lang_combo.setStyleSheet(COMBO)
        self._lang_combo.setFixedWidth(110)
        self._init_lang_combo()
        self._lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        top_l.addWidget(self._lang_combo)

        self.status_lbl = QLabel("Loading Whisper…")
        self.status_lbl.setStyleSheet("color: #7f849c; font-size: 12px;")
        top_l.addWidget(self.status_lbl)
        top_l.addStretch()

        self.timer_lbl = QLabel("")
        self.timer_lbl.setStyleSheet(
            "color: #89b4fa; font-size: 14px; font-weight: bold;"
            " font-family: monospace;"
        )
        top_l.addWidget(self.timer_lbl)

        settings_btn = QPushButton("⚙  Settings")
        settings_btn.setStyleSheet(_btn("#45475a", "#585b70", 11))
        settings_btn.clicked.connect(self.open_settings)
        top_l.addWidget(settings_btn)

        root.addWidget(top)

        # ── Content splitter ───────────────────────────────────────────────
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setStyleSheet(
            "QSplitter::handle { background-color: #45475a; }"
        )
        splitter.setHandleWidth(3)

        # Transcript pane
        t_pane = QWidget()
        t_pane.setStyleSheet("background-color: #1e1e2e;")
        t_l = QVBoxLayout(t_pane)
        t_l.setContentsMargins(12, 8, 12, 4)
        t_l.setSpacing(4)

        t_hdr = QLabel("LIVE TRANSCRIPT")
        t_hdr.setStyleSheet(
            "color: #585b70; font-size: 9px; font-weight: bold; letter-spacing: 1px;"
        )
        t_l.addWidget(t_hdr)

        self.transcript_edit = QTextEdit()
        self.transcript_edit.setStyleSheet(TEXTEDIT)
        self.transcript_edit.setPlaceholderText(
            "Transcript will appear here as you speak…"
        )
        t_l.addWidget(self.transcript_edit)
        splitter.addWidget(t_pane)

        # Summary pane
        s_pane = QWidget()
        s_pane.setStyleSheet("background-color: #1e1e2e;")
        s_l = QVBoxLayout(s_pane)
        s_l.setContentsMargins(12, 4, 12, 4)
        s_l.setSpacing(4)

        s_ctrl = QHBoxLayout()
        s_ctrl.setSpacing(8)

        s_hdr = QLabel("AI SUMMARY")
        s_hdr.setStyleSheet(
            "color: #585b70; font-size: 9px; font-weight: bold; letter-spacing: 1px;"
        )
        s_ctrl.addWidget(s_hdr)

        model_lbl = QLabel("Model:")
        model_lbl.setStyleSheet(
            "color: #7f849c; font-size: 11px; margin-left: 12px;"
        )
        s_ctrl.addWidget(model_lbl)

        self.model_combo = QComboBox()
        self.model_combo.setStyleSheet(COMBO)
        cur_model = self.cfg.get("llm_model", "")
        if cur_model:
            self.model_combo.addItem(cur_model)
        s_ctrl.addWidget(self.model_combo)

        self.sum_btn = QPushButton("✨  Generate Summary")
        self.sum_btn.setStyleSheet(_btn("#8839ef", "#7225d5", 12))
        self.sum_btn.clicked.connect(self.generate_summary)
        s_ctrl.addWidget(self.sum_btn)
        s_ctrl.addStretch()
        s_l.addLayout(s_ctrl)

        self.summary_edit = QTextEdit()
        self.summary_edit.setStyleSheet(TEXTEDIT)
        self.summary_edit.setPlaceholderText(
            "Click 'Generate Summary' after recording…"
        )
        s_l.addWidget(self.summary_edit)
        splitter.addWidget(s_pane)

        splitter.setSizes([520, 260])
        root.addWidget(splitter, 1)

        # ── Bottom bar ─────────────────────────────────────────────────────
        bot = QFrame()
        bot.setFixedHeight(52)
        bot.setStyleSheet("background-color: #181825;")
        bot_l = QHBoxLayout(bot)
        bot_l.setContentsMargins(14, 0, 14, 0)
        bot_l.setSpacing(8)
        bot_l.addStretch()

        clear_btn = QPushButton("Clear All")
        clear_btn.setStyleSheet(_btn("#45475a", "#585b70", 11))
        clear_btn.clicked.connect(self.clear_all)
        bot_l.addWidget(clear_btn)

        save_btn = QPushButton("💾  Save to Obsidian")
        save_btn.setStyleSheet(_btn("#40a02b", "#30801b", 12))
        save_btn.clicked.connect(self.save_to_obsidian)
        bot_l.addWidget(save_btn)

        root.addWidget(bot)

    # ─────────────────────────────────────────────────────────────────────────
    # Signal → slot handlers (main thread)
    # ─────────────────────────────────────────────────────────────────────────

    def _on_status(self, msg: str, color: str) -> None:
        self.status_lbl.setText(msg)
        self.status_lbl.setStyleSheet(
            f"color: {color}; font-size: 12px; margin-left: 4px;"
        )

    def _on_transcript_block(self, block: str) -> None:
        if self.transcript_edit.toPlainText().strip():
            self.transcript_edit.append("")
        self.transcript_edit.append(block)
        self.transcript_edit.moveCursor(QTextCursor.MoveOperation.End)

    def _on_models_loaded(self, models: list) -> None:
        cur = self.model_combo.currentText()
        self.model_combo.clear()
        self.model_combo.addItems(models)
        preferred = cur or self.cfg.get("llm_model", "")
        if preferred in models:
            self.model_combo.setCurrentText(preferred)
        dbg(f"Models dropdown: {len(models)} items, "
            f"current='{self.model_combo.currentText()}'")

    def _on_summary_ready(self, text: str) -> None:
        self.summary_edit.setPlainText(text)
        self.sum_btn.setEnabled(True)
        self.sum_btn.setText("✨  Generate Summary")

    def _on_summary_error(self, msg: str) -> None:
        QMessageBox.critical(self, "Summary Error", msg)
        self.sum_btn.setEnabled(True)
        self.sum_btn.setText("✨  Generate Summary")

    def _on_recording_done(self) -> None:
        self.record_btn.setText("⏺  Start Recording")
        self.record_btn.setStyleSheet(_btn("#e64553", "#c93444", 13))

    # ─────────────────────────────────────────────────────────────────────────
    # Status + timer
    # ─────────────────────────────────────────────────────────────────────────

    def _set_status(self, msg: str, color: str = "#7f849c") -> None:
        dbg(f"STATUS → {msg}")
        self.sig.status_changed.emit(msg, color)

    def _tick_timer(self) -> None:
        if self.is_recording and self.wall_start:
            elapsed = time.time() - self.wall_start
            self.timer_lbl.setText(f"⏱  {fmt_time(elapsed)}")
        else:
            self.timer_lbl.setText("")

    # ─────────────────────────────────────────────────────────────────────────
    # Whisper init (background thread)
    # ─────────────────────────────────────────────────────────────────────────

    def _init_whisper_bg(self) -> None:
        dbg("--- Whisper init thread ---")
        self._set_status("Loading Whisper (mlx-whisper)…")

        if _transcription._init_mlx():
            model_id = self.cfg["whisper_model_mlx"]
            self._set_status(f"Warming up {model_id}…", "#f9e2af")
            try:
                silence = np.zeros(int(self.cfg["sample_rate"] * 0.5), dtype=np.int16)
                tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
                sf.write(tmp.name, silence, self.cfg["sample_rate"])
                tmp.close()
                dbg(f"Warm-up: transcribing {tmp.name}")
                _transcription._mlx_mod.transcribe(
                    tmp.name, path_or_hf_repo=model_id, verbose=False
                )
                import os
                os.unlink(tmp.name)
                dbg("Warm-up complete")
            except Exception as e:
                dbg(f"Warm-up error (non-fatal): {e}")
            self.whisper_ready = True
            self._set_status("Ready  (mlx-whisper ✓)", "#a6e3a1")
            return

        dbg("Falling back to faster-whisper…")
        self._set_status("mlx-whisper not found — trying faster-whisper…", "#f9e2af")
        if _transcription._init_faster_whisper(self.cfg["whisper_model_fw"]):
            self.whisper_ready = True
            self._set_status("Ready  (faster-whisper ✓)", "#a6e3a1")
            return

        dbg("[FATAL] No Whisper backend!")
        self._set_status(
            "ERROR: install mlx-whisper or faster-whisper and restart.", "#f38ba8"
        )

    # ─────────────────────────────────────────────────────────────────────────
    # LLM model list (background thread)
    # ─────────────────────────────────────────────────────────────────────────

    def _fetch_models_bg(self) -> None:
        dbg(f"--- Fetching LLM models from {self.cfg['llm_base_url']} ---")
        try:
            client = OpenAI(
                base_url=self.cfg["llm_base_url"],
                api_key=self.cfg["llm_api_key"] or "dummy",
            )
            resp = client.models.list()
            exclude = {"embed", "rerank"}
            chat_models = sorted(
                m.id for m in resp.data
                if not any(x in m.id for x in exclude)
            )
            self.llm_client = client
            dbg(f"Models: {chat_models}")
            self.sig.models_loaded.emit(chat_models)
        except Exception as e:
            dbg(f"[ERROR] Fetch models: {e}")

    # ─────────────────────────────────────────────────────────────────────────
    # Recording
    # ─────────────────────────────────────────────────────────────────────────

    def toggle_recording(self) -> None:
        if self.is_recording:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self) -> None:
        if not self.whisper_ready:
            QMessageBox.warning(self, "Not Ready",
                                "Whisper model is still loading. Please wait.")
            return

        dbg("=== START RECORDING ===")
        self.is_recording        = True
        self.wall_start          = time.time()
        self.total_audio_elapsed = 0.0
        self.audio_frames        = []
        self._audio_cb_calls     = 0

        audio_dir = Path(self.cfg.get("audio_save_dir", str(RECORDINGS_DIR)))
        audio_dir.mkdir(parents=True, exist_ok=True)
        self._session_stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self._segment_index = 0
        self._audio_dir     = audio_dir
        dbg(f"Audio segments → {audio_dir}")

        self.record_btn.setText("⏹  Stop Recording")
        self.record_btn.setStyleSheet(_btn("#1e66f5", "#1550c0", 13))
        self._set_status("Recording…", "#f38ba8")

        sr  = int(self.cfg["sample_rate"])
        dev = self.cfg.get("input_device", -1)
        dev = None if int(dev) < 0 else int(dev)
        dbg(f"Opening audio stream: sr={sr}, device={dev}")
        try:
            self.audio_stream = sd.InputStream(
                samplerate=sr,
                channels=1,
                dtype="int16",
                device=dev,
                callback=self._audio_callback,
                blocksize=sr // 10,
            )
            self.audio_stream.start()
            dbg("Audio stream started OK")
        except Exception as e:
            dbg(f"[ERROR] Audio stream: {e}")
            QMessageBox.critical(self, "Audio Error",
                                 f"Cannot open microphone:\n{e}")
            self.is_recording = False
            self.sig.recording_done.emit()
            return

        threading.Thread(target=self._segment_loop, daemon=True).start()

    def _stop_recording(self) -> None:
        dbg("=== STOP RECORDING ===")
        self.is_recording = False
        if self.audio_stream:
            self.audio_stream.stop()
            self.audio_stream.close()
            self.audio_stream = None
            dbg("Audio stream closed")
        dbg(f"Total audio: {self.total_audio_elapsed:.1f}s — flushing")
        self._flush_segment()
        self.sig.recording_done.emit()
        self._set_status("Transcribing remaining audio…", "#f9e2af")

    def _audio_callback(self, indata: np.ndarray, _frames: int,
                        _time_info: Any, status: Any) -> None:
        if status:
            dbg(f"Audio stream status: {status}")
        with self.frames_lock:
            self.audio_frames.append(indata.copy())
            self._audio_cb_calls += 1

        # RMS level for VU meter
        rms = float(np.sqrt(np.mean(indata.astype(np.float32) ** 2)))
        level = min(1.0, rms / 6000.0)
        self.sig.level_updated.emit(level)

        if self._audio_cb_calls % 50 == 0:
            dbg(f"Audio: {self._audio_cb_calls} callbacks, "
                f"RMS={rms:.0f}, level={level:.2f}")

    def _segment_loop(self) -> None:
        dur = int(self.cfg["segment_duration"])
        while self.is_recording:
            time.sleep(dur)
            if self.is_recording:
                self._flush_segment()
        dbg("Segment loop exited")

    def _flush_segment(self) -> None:
        with self.frames_lock:
            if not self.audio_frames:
                dbg("Flush: buffer empty")
                return
            frames = self.audio_frames.copy()
            self.audio_frames = []

        audio  = np.concatenate(frames, axis=0)
        sr     = int(self.cfg["sample_rate"])
        dur    = len(audio) / sr
        offset = self.total_audio_elapsed
        self.total_audio_elapsed += dur

        seg_path = (
            self._audio_dir
            / f"{self._session_stamp}_seg{self._segment_index:03d}.wav"
        )
        self._segment_index += 1
        dbg(f"Flush: {dur:.1f}s, offset={offset:.1f}s → {seg_path}")

        try:
            sf.write(str(seg_path), audio, sr)
            rms = float(np.sqrt(np.mean(audio.astype(np.float32) ** 2)))
            dbg(f"Flush: wrote {seg_path.stat().st_size//1024} kB, "
                f"mean RMS={rms:.0f} (>50 = likely has voice)")
            self.segment_queue.put((str(seg_path), offset))
            dbg(f"Flush: queued, queue size = {self.segment_queue.qsize()}")
        except Exception as e:
            dbg(f"[ERROR] Flush/write: {e}")

    # ─────────────────────────────────────────────────────────────────────────
    # Transcription worker (background thread)
    # ─────────────────────────────────────────────────────────────────────────

    def _transcription_worker(self) -> None:
        dbg("--- Transcription worker started ---")
        while True:
            try:
                item = self.segment_queue.get(timeout=1)
            except queue.Empty:
                if (not self.is_recording
                        and self.total_audio_elapsed > 0
                        and self.segment_queue.empty()):
                    self._set_status("Done — ready to summarise or save.", "#a6e3a1")
                continue

            wav_path, offset = item
            dbg(f"Worker: {wav_path} @ offset {offset:.1f}s")
            self._set_status(
                f"Transcribing segment at {fmt_time(offset)}…", "#f9e2af"
            )

            segs = _transcription.transcribe_file(wav_path, self.cfg)
            # Audio files are kept intentionally

            lines: List[str] = []
            for seg in segs:
                text = seg.get("text", "").strip()
                if not text:
                    continue
                t0 = fmt_time(seg["start"] + offset)
                t1 = fmt_time(seg["end"] + offset)
                lines.append(f"[{t0} → {t1}] {text}")

            if lines:
                block = "\n".join(lines)
                dbg(f"Worker: emitting {len(lines)} transcript lines")
                with self.transcript_lock:
                    self.transcript_parts.append(block)
                self.sig.transcript_block.emit(block)
            else:
                dbg("Worker: segment produced no text (silence / low signal?)")

            remaining = self.segment_queue.qsize()
            if self.is_recording:
                self._set_status("Recording…", "#f38ba8")
            elif remaining > 0:
                self._set_status(f"Transcribing… ({remaining} left)", "#f9e2af")

    # ─────────────────────────────────────────────────────────────────────────
    # Summarisation
    # ─────────────────────────────────────────────────────────────────────────

    def generate_summary(self) -> None:
        with self.transcript_lock:
            transcript = "\n\n".join(self.transcript_parts).strip()
        dbg(f"Generate summary: {len(transcript)} chars")
        if not transcript:
            QMessageBox.warning(self, "No Transcript", "Nothing to summarise yet.")
            return
        if not self.llm_client:
            QMessageBox.critical(
                self, "LLM Not Ready",
                "LLM client not initialised.\nCheck Settings → API key."
            )
            return
        model = self.model_combo.currentText().strip()
        if not model:
            QMessageBox.warning(self, "No Model", "Select an LLM model first.")
            return
        self.sum_btn.setEnabled(False)
        self.sum_btn.setText("Summarising…")
        threading.Thread(
            target=self._summarise_bg, args=(transcript, model), daemon=True
        ).start()

    def _summarise_bg(self, transcript: str, model: str) -> None:
        dbg(f"Summarisation: model={model}, {len(transcript)} chars")
        _lang_names = {"en": "English", "cs": "Czech"}
        lang_name = _lang_names.get(self.cfg.get("summary_language", "en"), "English")
        prompt_tpl = self.cfg.get("summary_prompt") or SUMMARY_PROMPT
        try:
            prompt = prompt_tpl.format(transcript=transcript, language=lang_name)
        except KeyError:
            prompt = prompt_tpl.replace("{transcript}", transcript)
        dbg(f"Summary lang={lang_name}, prompt_len={len(prompt)}")
        try:
            resp = self.llm_client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=4000,
            )
            summary = resp.choices[0].message.content
            dbg(f"Summary: {len(summary)} chars received")
            self.sig.summary_ready.emit(summary)
        except Exception as e:
            dbg(f"[ERROR] Summarisation: {e}")
            self.sig.summary_error.emit(str(e))

    # ─────────────────────────────────────────────────────────────────────────
    # Save to Obsidian
    # ─────────────────────────────────────────────────────────────────────────

    def save_to_obsidian(self) -> None:
        with self.transcript_lock:
            transcript = "\n\n".join(self.transcript_parts).strip()
        summary = self.summary_edit.toPlainText().strip()
        dbg(f"Save: {len(transcript)} transcript chars, {len(summary)} summary chars")
        if not transcript and not summary:
            QMessageBox.warning(self, "Nothing to Save", "No content to save yet.")
            return
        vault = Path(self.cfg["obsidian_vault"])
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
        saved: List[str] = []
        try:
            if transcript:
                t_dir = vault / self.cfg["transcript_subfolder"]
                t_dir.mkdir(parents=True, exist_ok=True)
                t_file = t_dir / f"{stamp}.md"
                t_file.write_text(
                    f"# Transcript {stamp}\n\n{transcript}\n", encoding="utf-8"
                )
                saved.append(f"Transcript: {t_file}")
                dbg(f"Saved → {t_file}")
            if summary:
                s_dir = vault / self.cfg["summary_subfolder"]
                s_dir.mkdir(parents=True, exist_ok=True)
                s_file = s_dir / f"{stamp}.md"
                s_file.write_text(
                    f"# Summary {stamp}\n\n{summary}\n", encoding="utf-8"
                )
                saved.append(f"Summary: {s_file}")
                dbg(f"Saved → {s_file}")
            QMessageBox.information(self, "Saved ✓", "\n".join(saved))
        except Exception as e:
            dbg(f"[ERROR] Save: {e}")
            QMessageBox.critical(self, "Save Error", str(e))

    # ─────────────────────────────────────────────────────────────────────────
    # Clear / Settings
    # ─────────────────────────────────────────────────────────────────────────

    def clear_all(self) -> None:
        if self.is_recording:
            QMessageBox.warning(self, "Recording Active", "Stop recording first.")
            return
        reply = QMessageBox.question(
            self, "Clear All", "Clear transcript and summary?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        with self.transcript_lock:
            self.transcript_parts.clear()
        self.total_audio_elapsed = 0.0
        self.transcript_edit.clear()
        self.summary_edit.clear()
        dbg("Cleared")

    def open_settings(self) -> None:
        dbg("Opening settings")
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.cfg = dlg.result_config()
            save_config(self.cfg)
            self._populate_device_combo()
            # Sync language combo with any saved language value
            cur_lang = self.cfg.get("language", "")
            for i, (_, code) in enumerate(self._LANG_OPTIONS):
                if code == cur_lang:
                    self._lang_combo.blockSignals(True)
                    self._lang_combo.setCurrentIndex(i)
                    self._lang_combo.blockSignals(False)
                    break
            try:
                self.llm_client = OpenAI(
                    base_url=self.cfg["llm_base_url"],
                    api_key=self.cfg["llm_api_key"] or "dummy",
                )
                dbg("LLM client refreshed")
            except Exception as e:
                dbg(f"[ERROR] LLM client refresh: {e}")
            threading.Thread(target=self._fetch_models_bg, daemon=True).start()


# ─────────────────────────────────────────────────────────────────────────────
# CLI entry point
# ─────────────────────────────────────────────────────────────────────────────
def main() -> None:
    dbg("=== main() ===")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Helvetica Neue", 12))
    win = MainWindow()
    win.show()
    dbg("Window shown — entering Qt event loop")
    sys.exit(app.exec())
