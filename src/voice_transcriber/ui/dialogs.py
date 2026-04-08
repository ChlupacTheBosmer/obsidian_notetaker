"""Qt dialog classes: MicTestDialog and SettingsDialog."""

import threading
import time
from pathlib import Path
from typing import Dict, List, Optional, Any

import numpy as np
import sounddevice as sd

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QWidget, QLineEdit, QFileDialog, QFormLayout,
    QCheckBox, QTextEdit,
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer

from ..utils import dbg
from ..config import DEFAULTS
from ..audio import list_input_devices
from ..llm import SUMMARY_PROMPT
from .styles import _btn, COMBO
from .widgets import LevelMeter


class MicTestDialog(QDialog):
    """Record 3 s, show live level, play back — confirms mic is working."""

    # Class-level signal: safely bridges the PortAudio callback thread to the Qt main thread.
    _level_sig = pyqtSignal(float)

    def __init__(self, cfg: Dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Microphone Test")
        self.resize(480, 280)
        self.setStyleSheet("background-color: #1e1e2e; color: #cdd6f4;")
        self._cfg = cfg
        self._recording = False
        self._recorded: Optional[np.ndarray] = None
        self._sr = int(cfg.get("sample_rate", 16000))
        self._frames: List[np.ndarray] = []
        self._stream = None
        self._cb_lock = threading.Lock()

        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 16, 20, 16)

        # Device selector
        dev_row = QHBoxLayout()
        dev_row.addWidget(QLabel("Input device:"))
        self._dev_combo = QComboBox()
        self._dev_combo.setStyleSheet(COMBO)
        devices = list_input_devices()
        default_idx = int(cfg.get("input_device", -1))
        self._dev_map: List[int] = []
        for d in devices:
            self._dev_combo.addItem(f"[{d['index']}] {d['name']}")
            self._dev_map.append(d["index"])
            if d["index"] == default_idx:
                self._dev_combo.setCurrentIndex(len(self._dev_map) - 1)
        dev_row.addWidget(self._dev_combo, 1)
        layout.addLayout(dev_row)

        # Level meter
        meter_row = QHBoxLayout()
        meter_row.addWidget(QLabel("Level:"))
        self._meter = LevelMeter()
        meter_row.addWidget(self._meter, 1)
        layout.addLayout(meter_row)
        self._level_sig.connect(self._meter.set_level)

        # Status label
        self._status = QLabel("Press 'Record 3 s' to start.")
        self._status.setStyleSheet("color: #a6adc8; font-size: 11px;")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self._rec_btn = QPushButton("🎙  Record 3 s")
        self._rec_btn.setStyleSheet(_btn("#e64553", "#c93444", 12))
        self._rec_btn.clicked.connect(self._start_test)
        btn_row.addWidget(self._rec_btn)

        self._play_btn = QPushButton("▶  Play Back")
        self._play_btn.setStyleSheet(_btn("#45475a", "#585b70", 12))
        self._play_btn.setEnabled(False)
        self._play_btn.clicked.connect(self._play_back)
        btn_row.addWidget(self._play_btn)

        layout.addLayout(btn_row)

        # Countdown timers
        self._countdown = QTimer(self)
        self._countdown.setSingleShot(True)
        self._countdown.timeout.connect(self._stop_test)

        self._tick_t = QTimer(self)
        self._tick_t.timeout.connect(self._update_countdown)
        self._tick_start: float = 0.0

    # ── helpers ───────────────────────────────────────────────────────────────

    def _selected_device(self) -> Optional[int]:
        idx = self._dev_combo.currentIndex()
        if idx < 0 or idx >= len(self._dev_map):
            return None
        dev_idx = self._dev_map[idx]
        return None if dev_idx < 0 else dev_idx

    def _start_test(self) -> None:
        dev = self._selected_device()
        dbg(f"Mic test: recording from device {dev} at {self._sr} Hz")
        self._frames = []
        self._recorded = None
        self._play_btn.setEnabled(False)
        self._rec_btn.setEnabled(False)

        try:
            self._stream = sd.InputStream(
                samplerate=self._sr,
                channels=1,
                dtype="int16",
                device=dev,
                callback=self._audio_cb,
                blocksize=self._sr // 10,
            )
            self._stream.start()
            self._recording = True
            self._tick_start = time.time()
            self._tick_t.start(80)
            self._countdown.start(3000)
            self._status.setStyleSheet("color: #f38ba8; font-size: 11px;")
            self._status.setText("● Recording…  3 s")
        except Exception as e:
            dbg(f"Mic test error: {e}")
            self._status.setStyleSheet("color: #f38ba8;")
            self._status.setText(f"Error: {e}")
            self._rec_btn.setEnabled(True)

    def _audio_cb(self, indata, _frames, _time_info, _status) -> None:
        with self._cb_lock:
            self._frames.append(indata.copy())
        rms = float(np.sqrt(np.mean(indata.astype(np.float32) ** 2)))
        level = min(1.0, rms / 6000.0)
        self._level_sig.emit(level)

    def _update_countdown(self) -> None:
        remaining = max(0.0, 3.0 - (time.time() - self._tick_start))
        self._status.setText(f"● Recording…  {remaining:.1f} s")

    def _stop_test(self) -> None:
        self._tick_t.stop()
        self._recording = False
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        with self._cb_lock:
            frames = self._frames.copy()

        if frames:
            self._recorded = np.concatenate(frames, axis=0)
            rms_total = float(np.sqrt(np.mean(self._recorded.astype(np.float32) ** 2)))
            dbg(f"Mic test: recorded {len(self._recorded)/self._sr:.2f}s, "
                f"RMS={rms_total:.1f}")
            if rms_total < 50:
                msg = ("⚠️  Very low signal — mic may be muted or wrong device. "
                       "Check System Settings → Privacy → Microphone.")
                self._status.setStyleSheet("color: #f9e2af; font-size: 11px;")
            else:
                msg = (f"✓ Recorded {len(self._recorded)/self._sr:.1f}s, "
                       f"RMS={rms_total:.0f}. Click Play Back.")
                self._status.setStyleSheet("color: #a6e3a1; font-size: 11px;")
            self._status.setText(msg)
            self._play_btn.setEnabled(True)
        else:
            self._status.setText("No audio captured — check device permissions.")

        self._rec_btn.setEnabled(True)

    def _play_back(self) -> None:
        if self._recorded is None:
            return
        dbg("Mic test: playing back")
        self._status.setText("▶ Playing back…")
        threading.Thread(target=self._play_thread, daemon=True).start()

    def _play_thread(self) -> None:
        try:
            sd.play(self._recorded, self._sr)
            sd.wait()
            QTimer.singleShot(0, lambda: self._status.setText("Playback done."))
        except Exception as e:
            dbg(f"Playback error: {e}")
            QTimer.singleShot(0, lambda: self._status.setText(f"Playback error: {e}"))

    def closeEvent(self, event) -> None:
        self._tick_t.stop()
        self._countdown.stop()
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
        super().closeEvent(event)


class SettingsDialog(QDialog):
    """Modal settings dialog. On accept, call result_config() to retrieve the updated dict."""

    def __init__(self, cfg: Dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.resize(720, 820)
        self.setStyleSheet("background-color: #1e1e2e; color: #cdd6f4;")
        self.cfg = dict(cfg)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 12)
        layout.setSpacing(0)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        LBL  = "color: #a6adc8; font-size: 11px;"
        ENTRY = ("background-color: #313244; color: #cdd6f4; "
                 "border: 1px solid #585b70; border-radius: 4px; "
                 "padding: 5px 8px; font-size: 11px;")

        TEXT_FIELDS = [
            ("Obsidian Vault Path",            "obsidian_vault",       "dir"),
            ("Transcript Subfolder",           "transcript_subfolder", "text"),
            ("Summary Subfolder",              "summary_subfolder",    "text"),
            ("Audio Save Directory",           "audio_save_dir",       "dir"),
            ("Whisper Model (mlx-whisper)",    "whisper_model_mlx",    "text"),
            ("Whisper Model (faster-whisper)", "whisper_model_fw",     "text"),
            ("LLM Base URL",                   "llm_base_url",         "text"),
            ("LLM API Key",                    "llm_api_key",          "text"),
            ("Segment Duration (seconds)",     "segment_duration",     "int"),
        ]

        self._fields: Dict[str, tuple] = {}

        for label_text, key, ftype in TEXT_FIELDS:
            val = str(self.cfg.get(key, DEFAULTS.get(key, "")))
            dbg(f"  field '{key}' = '{val[:70]}'")

            lbl = QLabel(label_text + ":")
            lbl.setStyleSheet(LBL)

            entry = QLineEdit(val)
            entry.setStyleSheet(ENTRY)
            entry.setMinimumWidth(340)

            self._fields[key] = (entry, ftype)

            if ftype == "dir":
                row = QHBoxLayout()
                row.setSpacing(6)
                row.addWidget(entry)
                browse_btn = QPushButton("Browse…")
                browse_btn.setStyleSheet(_btn("#45475a", "#585b70", 10))
                browse_btn.setFixedWidth(80)
                browse_btn.clicked.connect(lambda _, e=entry: self._browse(e))
                row.addWidget(browse_btn)
                w = QWidget()
                w.setStyleSheet("background: transparent;")
                w.setLayout(row)
                form.addRow(lbl, w)
            else:
                form.addRow(lbl, entry)

        # Input device row
        lbl_dev = QLabel("Input Device:")
        lbl_dev.setStyleSheet(LBL)

        self._dev_combo = QComboBox()
        self._dev_combo.setStyleSheet(COMBO)
        devices = list_input_devices()
        cur_dev = int(self.cfg.get("input_device", -1))
        self._dev_map: List[int] = [-1]
        self._dev_combo.addItem("System Default")
        for d in devices:
            self._dev_combo.addItem(f"[{d['index']}] {d['name']}")
            self._dev_map.append(d["index"])
            if d["index"] == cur_dev:
                self._dev_combo.setCurrentIndex(len(self._dev_map) - 1)

        form.addRow(lbl_dev, self._dev_combo)

        # Summary language row
        lbl_sum_lang = QLabel("Summary Language:")
        lbl_sum_lang.setStyleSheet(LBL)
        self._sum_lang_combo = QComboBox()
        self._sum_lang_combo.setStyleSheet(COMBO)
        _sum_lang_opts = [("English", "en"), ("Czech", "cs")]
        cur_sum_lang = self.cfg.get("summary_language", "en")
        for label, code in _sum_lang_opts:
            self._sum_lang_combo.addItem(label)
            if code == cur_sum_lang:
                self._sum_lang_combo.setCurrentIndex(self._sum_lang_combo.count() - 1)
        self._sum_lang_opts = _sum_lang_opts
        form.addRow(lbl_sum_lang, self._sum_lang_combo)

        layout.addLayout(form)
        layout.addSpacing(10)

        # Auto-translate checkbox
        self._translate_cb = QCheckBox(
            "Auto-translate transcript to English  "
            "(uses Whisper's built-in translation — works even for Czech)"
        )
        self._translate_cb.setStyleSheet(
            "color: #cdd6f4; font-size: 11px; padding: 4px 0;"
        )
        self._translate_cb.setChecked(bool(self.cfg.get("translate_to_english", False)))
        layout.addWidget(self._translate_cb)
        layout.addSpacing(10)

        # System prompt editor
        prompt_lbl = QLabel("Summary System Prompt  "
                            "(use {language} and {transcript} as placeholders):")
        prompt_lbl.setStyleSheet("color: #a6adc8; font-size: 11px;")
        layout.addWidget(prompt_lbl)

        self._prompt_edit = QTextEdit()
        self._prompt_edit.setStyleSheet(
            "background-color: #313244; color: #cdd6f4; "
            "border: 1px solid #585b70; border-radius: 4px; "
            "font-family: 'Menlo', 'Courier New', monospace; font-size: 11px; "
            "padding: 6px;"
        )
        self._prompt_edit.setFixedHeight(160)
        self._prompt_edit.setPlainText(
            self.cfg.get("summary_prompt") or SUMMARY_PROMPT
        )
        layout.addWidget(self._prompt_edit)

        reset_btn = QPushButton("Reset to Default Prompt")
        reset_btn.setStyleSheet(_btn("#45475a", "#585b70", 10))
        reset_btn.setFixedWidth(180)
        reset_btn.clicked.connect(
            lambda: self._prompt_edit.setPlainText(SUMMARY_PROMPT)
        )
        layout.addWidget(reset_btn)
        layout.addSpacing(8)

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        test_btn = QPushButton("🎙  Test Microphone…")
        test_btn.setStyleSheet(_btn("#1e66f5", "#1550c0", 11))
        test_btn.clicked.connect(self._open_mic_test)
        btn_row.addWidget(test_btn)

        btn_row.addStretch()

        save_btn = QPushButton("Save Settings")
        save_btn.setStyleSheet(_btn("#40a02b", "#30801b", 12))
        save_btn.setFixedWidth(150)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        layout.addLayout(btn_row)

    def _browse(self, entry: QLineEdit) -> None:
        d = QFileDialog.getExistingDirectory(
            self, "Select Folder", entry.text() or str(Path.home())
        )
        if d:
            entry.setText(d)

    def _open_mic_test(self) -> None:
        dev_idx = self._dev_map[self._dev_combo.currentIndex()]
        tmp_cfg = dict(self.cfg)
        tmp_cfg["input_device"] = dev_idx
        tmp_cfg["sample_rate"] = int(
            self._fields.get("sample_rate", (None, None))[0].text()
            if "sample_rate" in self._fields else self.cfg.get("sample_rate", 16000)
        )
        dlg = MicTestDialog(tmp_cfg, self)
        dlg.exec()

    def _save(self) -> None:
        for key, (entry, ftype) in self._fields.items():
            raw = entry.text().strip()
            if ftype == "int":
                try:
                    val: Any = int(raw)
                except ValueError:
                    val = DEFAULTS.get(key, 20)
            else:
                val = raw
            self.cfg[key] = val

        self.cfg["input_device"] = self._dev_map[self._dev_combo.currentIndex()]
        self.cfg["translate_to_english"] = self._translate_cb.isChecked()
        idx = self._sum_lang_combo.currentIndex()
        self.cfg["summary_language"] = self._sum_lang_opts[idx][1] if idx >= 0 else "en"
        prompt_text = self._prompt_edit.toPlainText().strip()
        # Store empty string when user hasn't deviated from default (falls back at runtime)
        self.cfg["summary_prompt"] = (
            "" if prompt_text == SUMMARY_PROMPT.strip() else prompt_text
        )
        self.accept()

    def result_config(self) -> Dict:
        """Return the updated config dict after the dialog was accepted."""
        return self.cfg
