"""Custom Qt widgets."""

from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPainter, QLinearGradient, QColor, QPen


class LevelMeter(QWidget):
    """Horizontal VU bar with gradient (green → yellow → red) and peak hold.

    Thread-safe: call set_level() only from the Qt main thread (use a pyqtSignal
    to bridge from audio callback threads).
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(16)
        self.setMinimumWidth(140)
        self._level: float = 0.0
        self._peak:  float = 0.0
        self._peak_hold:   int = 0
        # Decay timer (~25 fps)
        self._decay = QTimer(self)
        self._decay.timeout.connect(self._decay_tick)
        self._decay.start(40)

    def set_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, level))
        if self._level >= self._peak:
            self._peak = self._level
            self._peak_hold = 18          # hold ~720 ms
        self.update()

    def _decay_tick(self) -> None:
        changed = False
        if self._level > 0:
            self._level = max(0.0, self._level - 0.04)
            changed = True
        if self._peak_hold > 0:
            self._peak_hold -= 1
        elif self._peak > 0:
            self._peak = max(0.0, self._peak - 0.015)
            changed = True
        if changed:
            self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pad = 2

        # Background
        p.fillRect(0, 0, w, h, QColor("#1e1e2e"))

        fill_w = int((w - 2 * pad) * self._level)
        if fill_w > 0:
            grad = QLinearGradient(pad, 0, w - pad, 0)
            grad.setColorAt(0.0,  QColor("#a6e3a1"))   # green
            grad.setColorAt(0.55, QColor("#f9e2af"))   # yellow
            grad.setColorAt(0.80, QColor("#fab387"))   # orange
            grad.setColorAt(1.0,  QColor("#f38ba8"))   # red
            p.fillRect(pad, pad, fill_w, h - 2 * pad, grad)

        # Peak indicator
        px = pad + int((w - 2 * pad) * self._peak)
        if self._peak > 0.01:
            pen = QPen(QColor("#ffffff"))
            pen.setWidth(2)
            p.setPen(pen)
            p.drawLine(px, pad, px, h - pad)
