"""The window of the Windows build: the same two pages as on Linux, in Qt.

The layout follows hassetx9_cc/ui/window.py: a slim header with the page
switcher, a big page title, a hero card with a keyboard that lights up, then
the colour wheel and the effects side by side.  The fan page holds the curve
and one tile per fan.  The wheel, the effects, the keyboard and the curve are
painted with QPainter, so the app keeps the same look with no Qt theme at all.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QActionGroup, QColor, QConicalGradient, QFont,
                           QIcon, QLinearGradient, QPainter, QPainterPath,
                           QPen, QRadialGradient)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFrame,
                               QHBoxLayout, QLabel, QMenu, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSlider,
                               QStackedWidget, QSystemTrayIcon, QToolButton,
                               QVBoxLayout, QWidget)

from . import APP_NAME, __version__, startup
from .hw import Hardware, HardwareError
from .i18n import NAMES, language, tr
from .state import load_state, save_state

BG = "#100F16"
TEXT = "#F2F0F7"
DIM = "#A29EAF"

PRESETS = (
    ("#7C4DFF", "violet"), ("#4D8BFF", "blue"), ("#34D3C0", "mint"),
    ("#8BE04E", "lime"), ("#FFD166", "gold"), ("#FF6B6B", "coral"),
    ("#FF8CA1", "rose"), ("#B8F1FF", "ice"),
)
EFFECTS = ("static", "rainbow", "breathe")


def resource(*parts):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, *parts)


def rgba(color, alpha):
    """A css colour with the alpha of a 0..1 float, understood by Qt."""
    c = QColor(color) if not isinstance(color, QColor) else QColor(color)
    return "rgba(%d,%d,%d,%d)" % (c.red(), c.green(), c.blue(),
                                  int(round(max(0.0, min(1.0, alpha)) * 255)))


def mix(color, other, amount):
    a = QColor(color) if not isinstance(color, QColor) else color
    b = QColor(other) if not isinstance(other, QColor) else other
    return QColor(round(a.red() * (1 - amount) + b.red() * amount),
                  round(a.green() * (1 - amount) + b.green() * amount),
                  round(a.blue() * (1 - amount) + b.blue() * amount)).name()


def accent_pair(hexcolor):
    """An accent taken from the chosen colour, kept readable on the dark theme."""
    color = QColor(hexcolor)
    hue, sat, val, _ = color.getHsvF()
    if hue < 0:
        hue = 0.0
    sat = max(0.55, sat)
    val = max(0.58, min(0.92, val))
    accent = QColor.fromHsvF(hue, sat, val)
    lum = 0.2126 * accent.redF() + 0.7152 * accent.greenF() + 0.0722 * accent.blueF()
    return accent.name(), ("#141414" if lum > 0.58 else "#FFFFFF")


def stylesheet(accent, on_accent):
    soft = rgba(accent, 0.15)
    faint = rgba(accent, 0.07)
    edge = rgba(accent, 0.55)
    hover = mix(accent, "#FFFFFF", 0.10)
    qss = """
    QWidget {
        background: transparent;
        color: @TEXT@;
        font-family: "Segoe UI", "Inter", sans-serif;
        font-size: 14px;
    }
    QWidget#root { background: @BG@; }
    QFrame#header { border-bottom: 1px solid rgba(255,255,255,16); }
    QFrame#card {
        background: rgba(255,255,255,12);
        border: 1px solid rgba(255,255,255,19);
        border-radius: 20px;
    }
    QFrame#hero {
        background: rgba(255,255,255,12);
        border: 1px solid rgba(255,255,255,19);
        border-radius: 26px;
    }
    QFrame#tile {
        background: rgba(255,255,255,9);
        border: 1px solid rgba(255,255,255,16);
        border-radius: 18px;
    }
    QFrame#banner {
        background: rgba(255,255,255,22);
        border: 1px solid rgba(255,255,255,26);
        border-radius: 14px;
    }
    QFrame#switch {
        background: rgba(255,255,255,10);
        border: 1px solid rgba(255,255,255,17);
        border-radius: 12px;
    }
    QLabel#pageTitle { font-size: 28px; font-weight: 700; }
    QLabel#pageSub { color: @DIM@; font-size: 13px; }
    QLabel#section { font-size: 15px; font-weight: 600; }
    QLabel#note { color: @DIM@; font-size: 12px; }
    QLabel#mono {
        color: @DIM@;
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 12px;
    }
    QLabel#big { font-size: 30px; font-weight: 700; }
    QLabel#heroState { font-size: 22px; font-weight: 700; }
    QLabel#value { font-size: 13px; font-weight: 600; }
    QLabel#brand { color: @DIM@; font-size: 12px; font-weight: 600; }
    QLabel#sun { color: @DIM@; font-size: 15px; font-family: "Segoe UI Symbol"; }
    QLabel#check { color: @A@; font-size: 16px; font-weight: 700; }
    QPushButton#switchBtn {
        background: transparent;
        color: @DIM@;
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 6px 20px;
        font-weight: 600;
    }
    QPushButton#switchBtn:hover { color: @TEXT@; }
    QPushButton#switchBtn:checked {
        background: @SOFT@;
        color: @A@;
        border: 1px solid @EDGE@;
    }
    QToolButton#menuBtn {
        background: transparent;
        color: @DIM@;
        border: none;
        border-radius: 9px;
        padding: 4px 11px;
        font-size: 18px;
    }
    QToolButton#menuBtn:hover { color: @TEXT@; background: rgba(255,255,255,16); }
    QPushButton#accentBtn {
        background: @A@;
        color: @ON@;
        border: none;
        border-radius: 10px;
        padding: 8px 16px;
        font-weight: 600;
    }
    QPushButton#accentBtn:hover { background: @HOVER@; }
    QPushButton#effect {
        text-align: left;
        background: rgba(255,255,255,8);
        border: 1px solid rgba(255,255,255,16);
        border-radius: 16px;
        padding: 9px 13px;
    }
    QPushButton#effect:hover { background: rgba(255,255,255,20); }
    QPushButton#effect:checked { background: @SOFT@; border: 1px solid @EDGE@; }
    QPushButton#segBtn {
        background: rgba(255,255,255,8);
        border: 1px solid rgba(255,255,255,14);
        border-radius: 8px;
        padding: 5px 10px;
        font-size: 12px;
        color: @DIM@;
    }
    QPushButton#segBtn:hover { color: @TEXT@; }
    QPushButton#segBtn:checked {
        background: @SOFT@;
        border: 1px solid @EDGE@;
        color: @A@;
        font-weight: 600;
    }
    QSlider::groove:horizontal {
        height: 6px;
        background: rgba(255,255,255,28);
        border-radius: 3px;
    }
    QSlider::sub-page:horizontal { background: @A@; border-radius: 3px; }
    QSlider::handle:horizontal {
        width: 16px;
        margin: -6px 0;
        border-radius: 9px;
        background: @TEXT@;
        border: 2px solid @A@;
    }
    QSlider::handle:horizontal:disabled {
        background: rgba(255,255,255,70);
        border-color: rgba(255,255,255,40);
    }
    QSlider::sub-page:horizontal:disabled { background: rgba(255,255,255,45); }
    QMenu {
        background: #1D1B27;
        border: 1px solid rgba(255,255,255,26);
        border-radius: 12px;
        padding: 6px;
        min-width: 210px;
    }
    QMenu::item {
        padding: 8px 36px 8px 16px;
        min-height: 20px;
        border-radius: 7px;
        color: @TEXT@;
    }
    QMenu::item:selected { background: @SOFT@; }
    QMenu::separator { height: 1px; background: rgba(255,255,255,18); margin: 5px 8px; }
    QMenu::right-arrow { width: 12px; height: 12px; margin-right: 10px; }
    QToolTip {
        background: #1D1B27;
        color: @TEXT@;
        border: 1px solid rgba(255,255,255,34);
        border-radius: 8px;
        padding: 6px 8px;
    }
    QScrollArea { border: none; }
    QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
    QScrollBar::handle:vertical {
        background: rgba(255,255,255,45);
        border-radius: 3px;
        min-height: 34px;
    }
    QScrollBar::handle:vertical:hover { background: rgba(255,255,255,70); }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
        background: transparent;
    }
    """
    for token, value in (("@A@", accent), ("@ON@", on_accent),
                         ("@SOFT@", soft), ("@FAINT@", faint),
                         ("@EDGE@", edge), ("@HOVER@", hover),
                         ("@BG@", BG), ("@TEXT@", TEXT), ("@DIM@", DIM)):
        qss = qss.replace(token, value)
    return qss


class Toggle(QWidget):
    """A small animated switch."""

    changed = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self._checked = bool(checked)
        self._pos = 1.0 if checked else 0.0
        self._accent = QColor("#7C4DFF")
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def _tick(self):
        step = 0.16
        target = 1.0 if self._checked else 0.0
        if abs(self._pos - target) <= step:
            self._pos = target
            self._timer.stop()
        else:
            self._pos += step if target > self._pos else -step
        self.update()

    def isChecked(self):
        return self._checked

    def setChecked(self, value):
        value = bool(value)
        if value != self._checked:
            self._checked = value
            self._timer.start(16)
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setChecked(not self._checked)
            self.changed.emit(self._checked)
        super().mouseReleaseEvent(event)

    def set_accent(self, color):
        self._accent = QColor(color)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        track = QRectF(1, 2, self.width() - 2, self.height() - 4)
        p.setPen(Qt.NoPen)
        if self._checked:
            color = QColor(self._accent)
            color.setAlphaF(0.55 + 0.45 * self._pos)
            p.setBrush(color)
        else:
            p.setBrush(QColor(255, 255, 255, 36))
        p.drawRoundedRect(track, track.height() / 2, track.height() / 2)
        x = 4 + (self.width() - self.height()) * self._pos
        p.setBrush(QColor(TEXT))
        p.drawEllipse(QRectF(x, 3.5, self.height() - 7, self.height() - 7))


class Swatch(QWidget):
    """The chosen colour as a dot with a thin ring."""

    def __init__(self, size=30, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._color = QColor("#7C4DFF")

    def set_color(self, color):
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = min(self.width(), self.height()) / 2 - 2
        p.setPen(Qt.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(self.width() / 2, self.height() / 2), r, r)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 82), 1.5))
        p.drawEllipse(QPointF(self.width() / 2, self.height() / 2), r, r)


class EffectIcon(QWidget):
    """A tiny visual of what the effect does."""

    def __init__(self, mode, size=34, parent=None):
        super().__init__(parent)
        self.mode = mode
        self._color = QColor("#7C4DFF")
        self.setFixedSize(size, size)

    def set_color(self, color):
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = min(self.width(), self.height()) / 2.0 - 4
        if self.mode == "static":
            p.setPen(Qt.NoPen)
            p.setBrush(self._color)
            p.drawEllipse(QPointF(cx, cy), r, r)
        elif self.mode == "rainbow":
            p.setPen(Qt.NoPen)
            for i in range(24):
                color = QColor.fromHsvF((i / 24.0 + 0.05) % 1.0, 0.85, 1.0)
                p.setBrush(color)
                p.drawPie(QRectF(cx - r, cy - r, 2 * r, 2 * r),
                          int(-i * 15 * 16), int(16 * 16))
            p.setBrush(QColor(0, 0, 0, 140))
            p.drawEllipse(QPointF(cx, cy), r * 0.45, r * 0.45)
        else:
            p.setBrush(Qt.NoBrush)
            for k in range(4):
                color = QColor(self._color)
                color.setAlphaF(0.75 - k * 0.17)
                p.setPen(QPen(color, 2.0))
                p.drawEllipse(QPointF(cx, cy), r * (1 - k * 0.24), r * (1 - k * 0.24))


class Preset(QToolButton):
    """One quick colour: a dot that applies the colour on click."""

    def __init__(self, color, parent=None):
        super().__init__(parent)
        self.color = QColor(color)
        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)
        self.setToolTip(color)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        chosen = self.isChecked()
        p.setPen(QPen(QColor(255, 255, 255, 220), 2) if chosen else QPen(Qt.NoPen))
        p.setBrush(self.color)
        p.drawEllipse(QRectF(3, 3, 22, 22))


class Banner(QFrame):
    """A quiet strip that says why the app is not writing to the keyboard."""

    def __init__(self, text, action_text=None, on_action=None, parent=None):
        super().__init__(parent)
        self.setObjectName("banner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        lay.addWidget(self.label, 1)
        if action_text and on_action is not None:
            button = QPushButton(action_text)
            button.setObjectName("accentBtn")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda: on_action())
            lay.addWidget(button, 0, Qt.AlignVCenter)


def card(kind="card", spacing=12, margins=(18, 16, 18, 18)):
    frame = QFrame()
    frame.setObjectName(kind)
    frame.setFrameShape(QFrame.NoFrame)
    body = QVBoxLayout(frame)
    body.setContentsMargins(*margins)
    body.setSpacing(spacing)
    frame.body = body
    return frame


def page_heading(title, subtitle):
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(2, 2, 2, 4)
    lay.setSpacing(2)
    big = QLabel(title)
    big.setObjectName("pageTitle")
    sub = QLabel(subtitle)
    sub.setObjectName("pageSub")
    sub.setWordWrap(True)
    lay.addWidget(big)
    lay.addWidget(sub)
    return box


def note_label(text, wrap=True):
    label = QLabel(text)
    label.setObjectName("note")
    label.setWordWrap(wrap)
    return label


def section_label(text):
    label = QLabel(text)
    label.setObjectName("section")
    return label


class ColorWheel(QWidget):
    """Hue is the angle, the distance from the middle is the saturation."""

    changed = Signal(QColor)
    committed = Signal()

    def __init__(self, size=216, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CrossCursor)
        self._color = QColor("#7C4DFF")

    def set_color(self, color):
        self._color = QColor(color)
        self.update()

    def _pick(self, pos):
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        dx, dy = pos.x() - center.x(), pos.y() - center.y()
        radius = max(1.0, min(center.x(), center.y()) - 10)
        dist = max(0.0, min(1.0, math.hypot(dx, dy) / radius))
        hue = (math.degrees(math.atan2(dy, dx)) + 360.0) % 360.0
        self._color = QColor.fromHsvF(hue / 360.0, dist, 1.0)
        self.changed.emit(self._color)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pick(event.position())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._pick(event.position())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.committed.emit()

    def _marker(self):
        hue = self._color.hsvHueF()
        if hue < 0:
            hue = 0.0
        angle = math.radians(hue * 360.0)
        radius = max(1.0, min(self.width(), self.height()) / 2.0 - 10)
        radius *= self._color.saturationF()
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        return QPointF(center.x() + math.cos(angle) * radius,
                       center.y() + math.sin(angle) * radius)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        radius = min(self.width(), self.height()) / 2.0 - 10
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        circle = QRectF(center.x() - radius, center.y() - radius,
                        2 * radius, 2 * radius)

        conic = QConicalGradient(center, 0)
        for step in range(0, 361, 10):
            # the gradient runs counter-clockwise, the picker's hue clockwise
            conic.setColorAt((1.0 - (step % 360) / 360.0) % 1.0,
                             QColor.fromHsv(step % 360, 255, 255))
        conic.setColorAt(0.0, QColor.fromHsv(0, 255, 255))
        conic.setColorAt(1.0, QColor.fromHsv(0, 255, 255))
        p.setPen(Qt.NoPen)
        p.setBrush(conic)
        p.drawEllipse(circle)

        radial = QRadialGradient(center, radius)
        radial.setColorAt(0.0, QColor(255, 255, 255, 240))
        radial.setColorAt(0.88, QColor(255, 255, 255, 0))
        p.setBrush(radial)
        p.drawEllipse(circle)

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 36), 1))
        p.drawEllipse(circle)

        marker = self._marker()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 115))
        p.drawEllipse(marker, 11, 11)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(marker, 8.5, 8.5)
        p.setBrush(self._color)
        p.drawEllipse(marker, 5.5, 5.5)


class KeyboardPreview(QWidget):
    """A small laptop keyboard that lights up with the chosen colour and effect."""

    ROWS = (
        [1] * 13 + [1.6],
        [1.5] + [1] * 11 + [1.5],
        [1.8] + [1] * 9 + [1.7] + [1],
        [1] * 10 + [1.8],
        [2.2, 1.2, 5.4, 1.2, 2.2],
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(196)
        self.setMaximumHeight(202)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._color = QColor("#7C4DFF")
        self._brightness = 0.8
        self._mode = "static"
        self._on = True
        self._t0 = time.time()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self.update)

    def set_state(self, color, brightness, mode, on):
        self._color = QColor(color)
        self._brightness = max(0.0, min(1.0, brightness / 100.0))
        self._mode = mode
        self._on = bool(on)
        if self._mode in ("rainbow", "breathe") and self._on and self._brightness > 0:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _key_color(self, col, row):
        level = self._brightness
        t = time.time() - self._t0
        if self._mode == "rainbow":
            hue = ((col * 0.018 + row * 0.03 + t * 0.06) % 1.0)
            return QColor.fromHsvF(hue, 0.9, 1.0), level
        if self._mode == "breathe":
            k = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 1.7))
            return QColor(self._color), level * k
        return QColor(self._color), level

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        deck_w = max(220.0, min(w - 24.0, 620.0, (h - 14.0) / 0.46))
        deck_h = deck_w * 0.46
        x0 = (w - deck_w) / 2.0
        y0 = (h - deck_h) / 2.0

        if self._on and self._brightness > 0:
            glow_color, level = self._key_color(6, 0)
            glow = QRadialGradient(QPointF(w / 2.0, y0 + deck_h * 0.7),
                                   max(1.0, deck_w * 0.62))
            glow.setColorAt(0.0, QColor(glow_color.red(), glow_color.green(),
                                        glow_color.blue(), int(76 * level)))
            glow.setColorAt(1.0, QColor(glow_color.red(), glow_color.green(),
                                        glow_color.blue(), 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawRect(self.rect())

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 115))
        p.drawRoundedRect(QRectF(x0, y0 + 5, deck_w, deck_h), 16, 16)
        p.setBrush(QColor("#212128"))
        p.drawRoundedRect(QRectF(x0, y0, deck_w, deck_h), 16, 16)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.drawRoundedRect(QRectF(x0 + 0.5, y0 + 0.5, deck_w - 1, deck_h - 1), 15.5, 15.5)

        pad = deck_w * 0.030
        gap = deck_w * 0.007
        rows = len(self.ROWS)
        bottom = deck_h * 0.80
        key_area_h = bottom - pad
        key_h = (key_area_h - gap * (rows - 1)) / rows
        radius = max(2.0, min(5.0, key_h / 3.0))
        for r, weights in enumerate(self.ROWS):
            total = float(sum(weights))
            usable = deck_w - 2 * pad - gap * (len(weights) - 1)
            y = y0 + pad + r * (key_h + gap)
            x = x0 + pad
            for c, weight in enumerate(weights):
                key_w = usable * weight / total
                if self._on and self._brightness > 0:
                    key_color, level = self._key_color(c + r, r)
                    key_color.setAlphaF(max(0.08, min(1.0, level)))
                else:
                    key_color = QColor(56, 56, 66)
                p.setPen(Qt.NoPen)
                p.setBrush(key_color)
                p.drawRoundedRect(QRectF(x, y, key_w, key_h), radius, radius)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(255, 255, 255, 18), 1))
                p.drawRoundedRect(QRectF(x + 0.5, y + 0.5, key_w - 1, key_h - 1),
                                  radius, radius)
                x += key_w + gap

        touch_w = deck_w * 0.30
        touch_h = deck_h * 0.11
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 13))
        p.drawRoundedRect(QRectF(w / 2.0 - touch_w / 2.0, y0 + deck_h * 0.845,
                                 touch_w, touch_h), touch_h / 2, touch_h / 2)


class Curve(QWidget):
    """Temperature across, speed up; drag a point, double-click to add, right-click to remove."""

    changed = Signal(list)
    LEFT, RIGHT, TOP, BOTTOM = 44, 18, 16, 32

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(300)
        self.setMinimumWidth(280)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.CrossCursor)
        self.points = [[35, 0], [45, 25], [55, 35], [65, 50], [75, 65], [85, 82], [95, 100]]
        self._drag = -1
        self._accent = QColor("#7C4DFF")

    def set_points(self, points):
        self.points = self._clean(points)
        self.update()

    def set_accent(self, color):
        self._accent = QColor(color)
        self.update()

    @staticmethod
    def _clean(points):
        cleaned = []
        for temp, speed in sorted([list(p) for p in points], key=lambda p: p[0]):
            temp = int(max(20, min(110, round(temp))))
            speed = int(max(0, min(100, round(speed))))
            if cleaned and temp - cleaned[-1][0] < 1:
                if temp == cleaned[-1][0]:
                    cleaned[-1] = [temp, speed]
                    continue
            cleaned.append([temp, speed])
        if len(cleaned) < 2:
            cleaned = [[35, 0], [95, 100]]
        return cleaned

    def _plot(self):
        return QRectF(self.LEFT, self.TOP,
                      max(1.0, self.width() - self.LEFT - self.RIGHT),
                      max(1.0, self.height() - self.TOP - self.BOTTOM))

    def _xy(self, temp, speed):
        area = self._plot()
        x = area.left() + (max(20, min(110, temp)) - 20) / 90.0 * area.width()
        y = area.top() + (1.0 - max(0, min(100, speed)) / 100.0) * area.height()
        return QPointF(x, y)

    def _value(self, pos):
        area = self._plot()
        temp = 20 + (pos.x() - area.left()) / area.width() * 90.0
        speed = (1.0 - (pos.y() - area.top()) / area.height()) * 100.0
        return max(20, min(110, temp)), max(0, min(100, speed))

    def _nearest(self, pos):
        best, dist = -1, 26.0
        for index, (temp, speed) in enumerate(self.points):
            point = self._xy(temp, speed)
            d = math.hypot(point.x() - pos.x(), point.y() - pos.y())
            if d < dist:
                best, dist = index, d
        return best

    def _series(self):
        pts = [list(p) for p in self.points]
        if pts[0][0] > 20:
            pts.insert(0, [20, pts[0][1]])
        if pts[-1][0] < 110:
            pts.append([110, pts[-1][1]])
        return pts

    def mousePressEvent(self, event):
        pos = event.position()
        if event.button() == Qt.RightButton:
            index = self._nearest(pos)
            if 0 < index < len(self.points) - 1:
                del self.points[index]
                self.changed.emit(self.points)
                self.update()
            return
        if event.button() == Qt.LeftButton:
            self._drag = self._nearest(pos)

    def mouseMoveEvent(self, event):
        if self._drag < 0:
            return
        temp, speed = self._value(event.position())
        index = self._drag
        low = self.points[index - 1][0] + 1 if index > 0 else 20
        high = self.points[index + 1][0] - 1 if index < len(self.points) - 1 else 110
        self.points[index] = [int(max(low, min(high, round(temp)))), int(round(speed))]
        self.update()

    def mouseReleaseEvent(self, event):
        if self._drag >= 0:
            self._drag = -1
            self.points = self._clean(self.points)
            self.changed.emit(self.points)
            self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        temp, speed = self._value(event.position())
        if any(abs(p[0] - temp) < 3 for p in self.points):
            return
        self.points.append([int(round(temp)), int(round(speed))])
        self.points = self._clean(self.points)
        self.changed.emit(self.points)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        area = self._plot()
        font = QFont(self.font())
        font.setPixelSize(11)
        p.setFont(font)

        for temp in range(20, 111, 10):
            x = area.left() + (temp - 20) / 90.0 * area.width()
            p.setPen(QPen(QColor(255, 255, 255, 16), 1))
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        for speed in range(0, 101, 25):
            y = area.top() + (1 - speed / 100.0) * area.height()
            p.setPen(QPen(QColor(255, 255, 255, 16), 1))
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))

        p.setPen(QColor(DIM))
        for temp in (20, 40, 60, 80, 100):
            x = area.left() + (temp - 20) / 90.0 * area.width()
            p.drawText(QRectF(x - 20, area.bottom() + 5, 40, 14),
                       Qt.AlignHCenter | Qt.AlignTop, "%d°" % temp)
        for speed in (0, 50, 100):
            y = area.top() + (1 - speed / 100.0) * area.height()
            p.drawText(QRectF(2, y - 7, self.LEFT - 8, 14),
                       Qt.AlignRight | Qt.AlignVCenter, "%d%%" % speed)

        series = self._series()
        fill = QPainterPath()
        first = self._xy(*series[0])
        fill.moveTo(first.x(), area.bottom())
        for temp, speed in series:
            fill.lineTo(self._xy(temp, speed))
        fill.lineTo(self._xy(110, 0).x(), area.bottom())
        fill.closeSubpath()
        gradient = QLinearGradient(0, area.top(), 0, area.bottom())
        top = QColor(self._accent)
        top.setAlpha(56)
        bottom = QColor(self._accent)
        bottom.setAlpha(4)
        gradient.setColorAt(0.0, top)
        gradient.setColorAt(1.0, bottom)
        p.setPen(Qt.NoPen)
        p.setBrush(gradient)
        p.drawPath(fill)

        line = QPainterPath()
        line.moveTo(self._xy(*series[0]))
        for temp, speed in series[1:]:
            line.lineTo(self._xy(temp, speed))
        p.setBrush(Qt.NoBrush)
        glow = QColor(self._accent)
        glow.setAlpha(28)
        p.setPen(QPen(glow, 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(line)
        p.setPen(QPen(self._accent, 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(line)

        for temp, speed in self.points:
            point = self._xy(temp, speed)
            halo = QColor(self._accent)
            halo.setAlpha(90)
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(point, 9, 9)
            p.setBrush(self._accent)
            p.drawEllipse(point, 5.5, 5.5)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(0, 0, 0, 130), 1.5))
            p.drawEllipse(point, 5.5, 5.5)


class FanTile(QFrame):
    """One fan: the reading on top, the mode and the speed below."""

    mode_changed = Signal(int, bool)
    speed_changed = Signal(int, int)

    def __init__(self, index, name, lang="en", parent=None):
        super().__init__(parent)
        self.index = index
        self.lang = lang
        self._setting = False
        self.setObjectName("tile")
        self.setFrameShape(QFrame.NoFrame)
        body = QVBoxLayout(self)
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.name = QLabel(name)
        self.name.setObjectName("section")
        self.rpm = QLabel(tr("fans.no_data", lang))
        self.rpm.setObjectName("note")
        names.addWidget(self.name)
        names.addWidget(self.rpm)
        top.addLayout(names)
        top.addStretch(1)
        self.temp = QLabel("—")
        self.temp.setObjectName("big")
        top.addWidget(self.temp, 0, Qt.AlignVCenter)
        body.addLayout(top)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.auto = QPushButton(tr("fans.auto", lang))
        self.manual = QPushButton(tr("fans.manual", lang))
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        for button in (self.auto, self.manual):
            button.setObjectName("segBtn")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            self.mode_group.addButton(button)
        self.auto.clicked.connect(lambda: self._mode_clicked(True))
        self.manual.clicked.connect(lambda: self._mode_clicked(False))
        row.addWidget(self.auto)
        row.addWidget(self.manual)
        row.addStretch(1)
        self.value = QLabel("45%")
        self.value.setObjectName("value")
        self.value.setMinimumWidth(42)
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.value)
        body.addLayout(row)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(45)
        self.slider.valueChanged.connect(self._slider)
        body.addWidget(self.slider)

    def set_config(self, config):
        self._setting = True
        try:
            auto = bool(config.get("auto", True))
            (self.auto if auto else self.manual).setChecked(True)
            self.slider.setEnabled(not auto)
            speed = int(config.get("speed", 45))
            self.slider.setValue(speed)
            self.value.setText("%d%%" % speed)
        finally:
            self._setting = False

    def update_reading(self, temp, rpm, duty=None):
        self.temp.setText("%d°" % temp if temp else "—")
        self.rpm.setText("%d rpm" % rpm if rpm else tr("fans.no_data", self.lang))
        if self.auto.isChecked() and duty is not None:
            speed = int(round(max(0, min(255, duty)) * 100 / 255.0))
            self._setting = True
            try:
                self.slider.setValue(speed)
                self.value.setText("%d%%" % speed)
            finally:
                self._setting = False

    def _mode_clicked(self, auto):
        if self._setting:
            return
        self.slider.setEnabled(not auto)
        self.mode_changed.emit(self.index, auto)

    def _slider(self, value):
        self.value.setText("%d%%" % value)
        if not self._setting:
            self.speed_changed.emit(self.index, value)


class Window(QWidget):
    def __init__(self, hardware, parent=None):
        super().__init__(parent)
        self.hardware = hardware
        self.state = load_state()
        self.lang = language(self.state.get("lang", ""))
        self.page = 0
        self._accent = "#7C4DFF"
        self._last_temps = {}
        self._duties = None            # the last 0..255 duties written to the bridge
        self._fans_firmware = False    # the firmware, not our curve, is in charge
        self.setObjectName("root")
        self.setWindowTitle(APP_NAME)
        self.resize(1120, 900)
        self.setMinimumSize(900, 640)
        icon = resource("icons", "png", "hassetx9-controlcenter-128.png")
        if os.path.exists(icon):
            self.setWindowIcon(QIcon(icon))
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.container = QWidget()
        self.container.setObjectName("root")
        root.addWidget(self.container)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(250)
        self._save_timer.timeout.connect(self._save_now)
        self._telemetry = QTimer(self)
        self._telemetry.timeout.connect(self._tick)
        self._telemetry.start(2000)
        self._fan_apply = QTimer(self)
        self._fan_apply.setSingleShot(True)
        self._fan_apply.setInterval(220)
        self._fan_apply.timeout.connect(self._apply_fans)
        # Rainbow and breathe are painted by the window itself, one hardware
        # colour at a time.  The timer keeps running in the tray as well -- the
        # animation is the whole point of hiding the window -- but it never
        # starts before the user has chosen an effect in this run.
        self._effect = QTimer(self)
        self._effect.setInterval(90)
        self._effect.timeout.connect(self._effect_frame)
        self._effect_t0 = time.time()
        self._effect_mode = None
        self._last_frame = None
        self._armed = False
        # A wheel drag must not block on the ACPI driver: the colour reaches
        # the keyboard from this single-shot timer, never from every event.
        self._color_apply = QTimer(self)
        self._color_apply.setSingleShot(True)
        self._color_apply.setInterval(70)
        self._color_apply.timeout.connect(self._flush_color)
        self._rgb_apply = QTimer(self)
        self._rgb_apply.setSingleShot(True)
        self._rgb_apply.setInterval(70)
        self._rgb_apply.timeout.connect(self._apply_rgb)
        self._quitting = False
        self._tray_hint_shown = False
        self._tray = None
        self._build()
        self._apply_accent()
        self._setup_tray()

    def tr(self, key):
        return tr(key, self.lang)

    # ---- building --------------------------------------------------------
    def _build(self):
        self._autostart_actions = []
        existing = self.container.layout()
        if existing is not None:
            while existing.count():
                item = existing.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
        outer = existing or QVBoxLayout(self.container)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._header())
        self.stack = QStackedWidget()
        self.stack.addWidget(self._scroll_page(self._build_keyboard, 980))
        self.stack.addWidget(self._scroll_page(self._build_fans, 1020))
        self.stack.setCurrentIndex(self.page)
        outer.addWidget(self.stack, 1)

    def _header(self):
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(58)
        lay = QHBoxLayout(header)
        lay.setContentsMargins(18, 0, 12, 0)
        lay.setSpacing(12)

        brand = QWidget()
        brand_row = QHBoxLayout(brand)
        brand_row.setContentsMargins(0, 0, 0, 0)
        brand_row.setSpacing(8)
        icon_path = resource("icons", "png", "hassetx9-controlcenter-64.png")
        if os.path.exists(icon_path):
            image = QLabel()
            image.setPixmap(QIcon(icon_path).pixmap(20, 20))
            brand_row.addWidget(image)
        name = QLabel(APP_NAME)
        name.setObjectName("brand")
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        name.setToolTip(APP_NAME)
        brand_row.addWidget(name, 1)
        brand_row.addStretch(1)
        lay.addWidget(brand, 1)

        switch = QFrame()
        switch.setObjectName("switch")
        switch_row = QHBoxLayout(switch)
        switch_row.setContentsMargins(4, 4, 4, 4)
        switch_row.setSpacing(2)
        self.tab_buttons = []
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        for index, key in enumerate(("page.keyboard", "page.fans")):
            button = QPushButton(self.tr(key))
            button.setObjectName("switchBtn")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setChecked(index == self.page)
            button.clicked.connect(lambda _=False, i=index: self.show_page(i))
            switch_row.addWidget(button)
            self.tab_buttons.append(button)
        lay.addWidget(switch, 0, Qt.AlignCenter)

        right = QWidget()
        right_row = QHBoxLayout(right)
        right_row.setContentsMargins(0, 0, 0, 0)
        right_row.setSpacing(8)
        menu_button = QToolButton()
        menu_button.setObjectName("menuBtn")
        menu_button.setText("⋯")
        menu_button.setCursor(Qt.PointingHandCursor)
        menu_button.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(menu_button)
        languages = menu.addMenu(self.tr("lang.menu"))
        group = QActionGroup(languages)
        group.setExclusive(True)
        for code in ("", "ru", "en"):
            text = self.tr("lang.system") if not code else NAMES[code]
            action = languages.addAction(text)
            action.setCheckable(True)
            action.setChecked((self.state.get("lang") or "") == code)
            action.triggered.connect(lambda _=False, c=code: self.set_language(c))
            group.addAction(action)
        menu.addSeparator()
        autostart = menu.addAction(self.tr("tray.autostart"))
        autostart.setCheckable(True)
        autostart.setChecked(startup.enabled())
        autostart.triggered.connect(self._toggle_autostart)
        self._autostart_actions.append(autostart)
        menu.addAction(self.tr("app.about"), self.about)
        menu.addAction(self.tr("app.quit"), self._quit)
        menu_button.setMenu(menu)
        right_row.addWidget(menu_button)
        lay.addWidget(right, 1, Qt.AlignRight)
        return header

    def _scroll_page(self, builder, max_width):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("page")
        outer = QHBoxLayout(body)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        inner = QWidget()
        inner.setMaximumWidth(max_width)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(20, 16, 20, 24)
        lay.setSpacing(12)
        builder(lay)
        outer.addStretch(1)
        outer.addWidget(inner, 100)
        outer.addStretch(1)
        area.setWidget(body)
        return area

    def _banner(self):
        if self.hardware.confirmed:
            text = ""
        elif self.hardware.available:
            text = "%s · %s" % (self.tr("hw.no_protocol"), self.tr("hw.preview_only"))
        else:
            text = "%s · %s" % (self.tr("hw.no_bridge"), self.tr("hw.preview_only"))
        banner = Banner(text)
        banner.setVisible(bool(text))
        return banner

    def _build_keyboard(self, lay):
        lay.addWidget(page_heading(self.tr("rgb.title"),
                                   self.tr("page.keyboard.subtitle")))
        lay.addWidget(self._banner())

        hero = QFrame()
        hero.setObjectName("hero")
        hero.setFrameShape(QFrame.NoFrame)
        hero_row = QHBoxLayout(hero)
        hero_row.setContentsMargins(20, 18, 18, 18)
        hero_row.setSpacing(20)

        left = QVBoxLayout()
        left.setSpacing(8)
        self.preview = KeyboardPreview()
        left.addWidget(self.preview)
        presets = QHBoxLayout()
        presets.setSpacing(6)
        presets.setAlignment(Qt.AlignCenter)
        self.preset_buttons = []
        for color, key in PRESETS:
            button = Preset(color)
            button.setToolTip(self.tr("rgb.preset_" + key))
            button.clicked.connect(lambda _=False, c=color: self._preset(c))
            presets.addWidget(button)
            self.preset_buttons.append((color, button))
        left.addLayout(presets)
        hero_row.addLayout(left, 1)

        side = QWidget()
        side.setFixedWidth(236)
        side_box = QVBoxLayout(side)
        side_box.setContentsMargins(0, 2, 0, 2)
        side_box.setSpacing(2)
        side_box.addStretch(1)
        self.hero_state = QLabel("")
        self.hero_state.setObjectName("heroState")
        self.hero_hex = QLabel("")
        self.hero_hex.setObjectName("mono")
        side_box.addWidget(self.hero_state)
        side_box.addWidget(self.hero_hex)
        side_box.addSpacing(16)
        power_row = QHBoxLayout()
        power_row.setSpacing(10)
        sun = QLabel("☀")
        sun.setObjectName("sun")
        self.power_label = QLabel(self.tr("rgb.power"))
        self.power = Toggle(self.state["rgb"]["on"])
        self.power.changed.connect(self._power)
        power_row.addWidget(sun)
        power_row.addWidget(self.power_label, 1)
        power_row.addWidget(self.power)
        side_box.addLayout(power_row)
        side_box.addStretch(1)
        hero_row.addWidget(side)
        lay.addWidget(hero)

        board = QHBoxLayout()
        board.setSpacing(12)

        colour = card(spacing=10)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.swatch = Swatch(30)
        head.addWidget(self.swatch)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(section_label(self.tr("rgb.color")))
        self.hex_color = QLabel(self.state["rgb"]["color"])
        self.hex_color.setObjectName("mono")
        names.addWidget(self.hex_color)
        head.addLayout(names)
        head.addStretch(1)
        colour.body.addLayout(head)
        self.wheel = ColorWheel(200)
        self.wheel.set_color(self.state["rgb"]["color"])
        self.wheel.changed.connect(self._color_changed)
        self.wheel.committed.connect(self._color_committed)
        colour.body.addWidget(self.wheel, 0, Qt.AlignHCenter)
        drag = QLabel(self.tr("rgb.drag"))
        drag.setObjectName("note")
        drag.setAlignment(Qt.AlignHCenter)
        drag.setWordWrap(True)
        colour.body.addWidget(drag)
        colour.body.addStretch(1)
        bright = QHBoxLayout()
        bright.setSpacing(10)
        bright_sun = QLabel("☀")
        bright_sun.setObjectName("sun")
        self.brightness = QSlider(Qt.Horizontal)
        self.brightness.setRange(0, 100)
        self.brightness.setValue(int(self.state["rgb"]["brightness"]))
        self.brightness.valueChanged.connect(self._brightness)
        self.brightness_value = QLabel("%d%%" % int(self.state["rgb"]["brightness"]))
        self.brightness_value.setObjectName("value")
        self.brightness_value.setMinimumWidth(42)
        self.brightness_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bright.addWidget(bright_sun)
        bright.addWidget(self.brightness, 1)
        bright.addWidget(self.brightness_value)
        colour.body.addLayout(bright)
        board.addWidget(colour, 1)

        effects = card(spacing=8)
        effects.body.addWidget(section_label(self.tr("rgb.effects")))
        self.effect_buttons = {}
        self.effect_checks = {}
        self.effect_icons = {}
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        for mode in EFFECTS:
            button = QPushButton()
            button.setObjectName("effect")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(60)
            row = QHBoxLayout(button)
            row.setContentsMargins(2, 0, 2, 0)
            row.setSpacing(12)
            icon = EffectIcon(mode)
            row.addWidget(icon)
            texts = QVBoxLayout()
            texts.setSpacing(0)
            texts.addWidget(section_label(self.tr("rgb." + mode)))
            hint = QLabel(self.tr("rgb." + mode + "_hint"))
            hint.setObjectName("note")
            hint.setWordWrap(True)
            texts.addWidget(hint)
            row.addLayout(texts, 1)
            check = QLabel("✓")
            check.setObjectName("check")
            row.addWidget(check)
            button.clicked.connect(lambda _=False, m=mode: self._set_mode(m))
            self.mode_group.addButton(button)
            effects.body.addWidget(button)
            self.effect_buttons[mode] = button
            self.effect_checks[mode] = check
            self.effect_icons[mode] = icon
        effects.body.addWidget(note_label(self.tr("rgb.soft_note")))
        effects.body.addWidget(note_label(self.tr("rgb.keep_hint")))
        effects.body.addStretch(1)
        board.addWidget(effects, 1)
        lay.addLayout(board)
        lay.addStretch(1)

    def _build_fans(self, lay):
        lay.addWidget(page_heading(self.tr("fans.title"),
                                   self.tr("page.fans.subtitle")))
        lay.addWidget(self._banner())

        board = QHBoxLayout()
        board.setSpacing(12)

        curve_card = card(spacing=10)
        head = QHBoxLayout()
        head.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(section_label(self.tr("fans.curve")))
        texts.addWidget(note_label(self.tr("fans.curve_hint")))
        head.addLayout(texts, 1)
        self.curve_state = QLabel("")
        self.curve_state.setObjectName("note")
        head.addWidget(self.curve_state, 0, Qt.AlignVCenter)
        self.curve_switch = Toggle(bool(self.state["fans"].get("enabled", True)))
        self.curve_switch.changed.connect(self._curve_enabled)
        head.addWidget(self.curve_switch, 0, Qt.AlignVCenter)
        curve_card.body.addLayout(head)
        self.curve = Curve()
        self.curve.set_points(self.state["fans"]["curve"])
        self.curve.changed.connect(self._curve_changed)
        curve_card.body.addWidget(self.curve, 1)
        board.addWidget(curve_card, 1)

        side = QWidget()
        side.setFixedWidth(392)
        side_box = QVBoxLayout(side)
        side_box.setContentsMargins(0, 0, 0, 0)
        side_box.setSpacing(10)
        self.fan_tiles = []
        for index, name in enumerate(("CPU", "GPU")):
            tile = FanTile(index, name, self.lang)
            fans = self.state["fans"]["fans"]
            tile.set_config(fans[index] if index < len(fans)
                            else {"auto": True, "speed": 45})
            tile.mode_changed.connect(self._fan_mode)
            tile.speed_changed.connect(self._fan_speed)
            side_box.addWidget(tile)
            self.fan_tiles.append(tile)
        side_box.addWidget(note_label(self.tr("fans.per_fan_hint")))

        help_card = card("tile", spacing=8, margins=(18, 16, 18, 16))
        help_card.body.addWidget(section_label(self.tr("fans.help.title")))
        for key in ("fans.help.curve", "fans.help.profile", "fans.help.keep",
                    "fans.help.windows"):
            line = QHBoxLayout()
            line.setSpacing(10)
            bullet = QLabel("·")
            bullet.setObjectName("note")
            bullet.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
            line.addWidget(bullet)
            line.addWidget(note_label(self.tr(key)), 1)
            help_card.body.addLayout(line)
        side_box.addWidget(help_card)
        side_box.addStretch(1)
        board.addWidget(side)
        lay.addLayout(board, 1)

        self._sync_curve_state()

    # ---- state -> ui -----------------------------------------------------
    def _apply_accent(self):
        color = QColor(self.state["rgb"]["color"])
        accent, on_accent = accent_pair(color.name())
        self._accent = accent
        self.setStyleSheet(stylesheet(accent, on_accent))
        self.swatch.set_color(color)
        self.hex_color.setText(color.name())
        self.hero_hex.setText(color.name())
        self.power.set_accent(accent)
        self.power.setChecked(bool(self.state["rgb"]["on"]))
        for icon in self.effect_icons.values():
            icon.set_color(color)
        for preset_color, button in self.preset_buttons:
            button.setChecked(QColor(preset_color).name() == color.name())
        self.curve.set_accent(accent)
        self._sync_effects()
        self._sync_preview()
        self._sync_curve_state()

    def _sync_effects(self):
        mode = self.state["rgb"]["mode"]
        for key, button in self.effect_buttons.items():
            button.setChecked(key == mode)
            self.effect_checks[key].setVisible(key == mode)

    def _sync_preview(self):
        rgb = self.state["rgb"]
        brightness = int(rgb["brightness"])
        self.preview.set_state(rgb["color"], brightness, rgb["mode"], rgb["on"])
        if not rgb["on"] or brightness <= 0:
            self.hero_state.setText(self.tr("rgb.off"))
        else:
            self.hero_state.setText("%s · %d%%" % (self.tr("rgb." + rgb["mode"]),
                                                   brightness))

    def _sync_curve_state(self):
        enabled = bool(self.state["fans"].get("enabled", True))
        self.curve_state.setText(self.tr("fans.our_curve") if enabled
                                 else self.tr("fans.firmware"))

    # ---- language --------------------------------------------------------
    def set_language(self, code):
        self.state["lang"] = code
        save_state(self.state)
        self.lang = language(code)
        old = self.container
        new = QWidget()
        new.setObjectName("root")
        self.layout().replaceWidget(old, new)
        new.show()
        old.deleteLater()
        self.container = new
        self._build()
        self._apply_accent()
        if self._tray:
            self._tray.setToolTip(self.tr("tray.tooltip"))
            self._refresh_tray_menu()

    # ---- actions ---------------------------------------------------------
    def show_page(self, index):
        self.page = index
        self.stack.setCurrentIndex(index)
        for position, button in enumerate(self.tab_buttons):
            button.setChecked(position == index)

    def _color_changed(self, color):
        """A live drag: cheap repaints now, one throttled ACPI write after.

        Re-applying the whole stylesheet and sending two commands on every
        mouse event is what made the wheel feel stuck; both are moved to the
        release (``_color_committed``) and to a single-shot timer.
        """
        self.state["rgb"]["color"] = color.name()
        self._armed = True
        self.swatch.set_color(color)
        self.hex_color.setText(color.name())
        self.hero_hex.setText(color.name())
        self.preview.set_state(self.state["rgb"]["color"],
                               int(self.state["rgb"]["brightness"]),
                               self.state["rgb"]["mode"],
                               bool(self.state["rgb"]["on"]))
        for icon in self.effect_icons.values():
            icon.set_color(color)
        self._persist()
        self._color_apply.start()

    def _color_committed(self):
        self._color_apply.stop()
        self._apply_accent()
        self._persist()
        self._flush_color()

    def _preset(self, color):
        self.state["rgb"]["color"] = color
        self._armed = True
        self._color_apply.stop()
        self.wheel.set_color(QColor(color))
        self._apply_accent()
        self._persist()
        self._flush_color()

    def _power(self, on):
        self.state["rgb"]["on"] = bool(on)
        self._armed = True
        self._sync_preview()
        self._persist()
        self._apply_rgb()

    def _brightness(self, value):
        self.state["rgb"]["brightness"] = int(value)
        self._armed = True
        self.brightness_value.setText("%d%%" % int(value))
        self._sync_preview()
        self._persist()
        self._rgb_apply.start()

    def _set_mode(self, mode):
        self.state["rgb"]["mode"] = mode
        self._armed = True
        self._sync_effects()
        self._sync_preview()
        self._persist()
        self._apply_rgb()

    def _curve_changed(self, points):
        self.state["fans"]["curve"] = [list(p) for p in points]
        self._persist()
        self._fan_apply.start()

    def _curve_enabled(self, on):
        self.state["fans"]["enabled"] = bool(on)
        self._sync_curve_state()
        self._persist()
        self._apply_fans()

    def _fan_config(self, index):
        fans = self.state["fans"]["fans"]
        while len(fans) <= index:
            fans.append({"auto": True, "speed": 45})
        return fans[index]

    def _fan_mode(self, index, auto):
        config = self._fan_config(index)
        config["auto"] = bool(auto)
        if not auto and index < len(self.fan_tiles):
            config["speed"] = int(self.fan_tiles[index].slider.value())
        self._persist()
        self._fan_apply.start()

    def _fan_speed(self, index, value):
        config = self._fan_config(index)
        config["auto"] = False
        config["speed"] = int(value)
        self._persist()
        self._fan_apply.start()

    def _persist(self):
        self._save_timer.start()

    def _save_now(self):
        save_state(self.state)

    # ---- hardware --------------------------------------------------------
    def _apply_rgb(self):
        if not self.hardware.confirmed:
            return
        rgb = self.state["rgb"]
        self._armed = True
        try:
            if not rgb["on"] or int(rgb["brightness"]) <= 0:
                self.hardware.set_brightness(0)
                self._effect.stop()
                return
            if rgb["mode"] == "static":
                self.hardware.set_color(rgb["color"])
            self.hardware.set_brightness(int(rgb["brightness"]))
        except HardwareError:
            pass
        if rgb["mode"] != self._effect_mode:
            self._effect_mode = rgb["mode"]
            self._effect_t0 = time.time()
            self._last_frame = None
        self._sync_effect_timer()

    def _flush_color(self):
        """The one place a wheel drag writes a colour to the keyboard."""
        rgb = self.state["rgb"]
        if (not self.hardware.confirmed or not rgb["on"]
                or int(rgb["brightness"]) <= 0 or rgb["mode"] != "static"):
            return
        try:
            self.hardware.set_color(rgb["color"])
        except HardwareError:
            pass

    def _effect_color(self):
        rgb = self.state["rgb"]
        t = time.time() - self._effect_t0
        if rgb["mode"] == "rainbow":
            return QColor.fromHsvF((t * 0.055) % 1.0, 1.0, 1.0).name()
        base = QColor(rgb["color"])
        k = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(t * 1.7))
        return QColor(int(round(base.red() * k)),
                      int(round(base.green() * k)),
                      int(round(base.blue() * k))).name()

    def _effect_frame(self):
        rgb = self.state["rgb"]
        if (rgb["mode"] not in ("rainbow", "breathe") or not rgb["on"]
                or int(rgb["brightness"]) <= 0 or not self.hardware.confirmed):
            self._effect.stop()
            return
        color = self._effect_color()
        if color == self._last_frame:      # the same frame twice is a wasted call
            return
        self._last_frame = color
        try:
            self.hardware.set_color(color)
        except HardwareError:
            self._effect.stop()

    def _sync_effect_timer(self):
        rgb = self.state["rgb"]
        should_run = (self._armed and self.hardware.confirmed
                      and rgb["mode"] in ("rainbow", "breathe")
                      and bool(rgb["on"]) and int(rgb["brightness"]) > 0)
        if should_run:
            if not self._effect.isActive():
                self._effect.start()
        else:
            self._effect.stop()

    # ---- tray and autostart ---------------------------------------------
    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(resource("icons", "png", "hassetx9-controlcenter-128.png"))
        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip(self.tr("tray.tooltip"))
        self._tray_menu = QMenu()
        self._tray.activated.connect(self._tray_clicked)
        self._tray.setContextMenu(self._tray_menu)
        self._refresh_tray_menu()
        self._tray.show()

    def _refresh_tray_menu(self):
        if not self._tray:
            return
        menu = self._tray_menu
        menu.clear()
        menu.addAction(self.tr("tray.show"), self._show_from_tray)
        autostart = menu.addAction(self.tr("tray.autostart"))
        autostart.setCheckable(True)
        autostart.setChecked(startup.enabled())
        autostart.triggered.connect(self._toggle_autostart)
        menu.addSeparator()
        menu.addAction(self.tr("tray.quit"), self._quit)

    def _tray_clicked(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible() and not self.isMinimized():
                self.hide()
            else:
                self._show_from_tray()

    def _show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self._sync_effect_timer()

    def _quit(self):
        self._quitting = True
        self._save_now()
        if self._tray:
            self._tray.hide()
        QApplication.quit()

    def _toggle_autostart(self, on=False):
        if not startup.set_enabled(bool(on)):
            QMessageBox.warning(self, self.tr("tray.autostart"),
                                self.tr("tray.autostart_failed"))
        self._sync_autostart_actions()
        self._refresh_tray_menu()

    def _sync_autostart_actions(self):
        state = startup.enabled()
        for action in getattr(self, "_autostart_actions", []):
            try:
                action.setChecked(state)
            except RuntimeError:       # the menu was rebuilt in between
                pass

    # ---- window events ---------------------------------------------------
    def closeEvent(self, event):
        if self._tray and self._tray.isVisible() and not self._quitting:
            self.hide()
            event.ignore()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self._tray.showMessage(self.tr("app.name"),
                                       self.tr("tray.hint"),
                                       QSystemTrayIcon.Information, 4000)
            return
        self._quitting = True
        self._save_now()
        event.accept()
        QApplication.quit()

    def hideEvent(self, event):
        # the window may sit in the tray for hours: keep the effect and the fan
        # readings going, they are what makes the tray useful
        self._sync_effect_timer()
        if not self._armed:
            self._telemetry.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._telemetry.isActive():
            self._telemetry.start(2000)
        self._sync_effect_timer()

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange:
            if self.isMinimized():
                self._sync_effect_timer()
                if not self._armed:
                    self._telemetry.stop()
            elif self.isVisible():
                if not self._telemetry.isActive():
                    self._telemetry.start(2000)
                self._sync_effect_timer()
        super().changeEvent(event)

    @staticmethod
    def _snap_speed(value):
        """the firmware moves in steps of about 5%, and 0 means off"""
        speed = max(0, min(100, int(value)))
        if speed <= 0:
            return 0
        if speed < 25:
            return 25
        return int((speed + 2) / 5) * 5

    def _apply_fans(self):
        """Our curve is a duty curve: turn the temperatures into speeds ourselves.

        The bridge also has a "firmware decides" mode, but that one ignores the
        curve completely, which is why "По кривой" used to do nothing when both
        fans were on it.  Firmware mode is now only for the curve switch being
        off.
        """
        if not self.hardware.confirmed:
            return
        fans = self.state["fans"]
        configs = fans["fans"]
        try:
            if not fans.get("enabled", True):
                if not self._fans_firmware:
                    self.hardware.set_fan_auto(0x0F)
                    self._fans_firmware = True
                    self._duties = None
                return
            self._fans_firmware = False
            duties = []
            for index, fan in enumerate(configs[:2]):
                if fan.get("auto", True):
                    temp = self._last_temps.get(index, 55)
                    speed = self._snap_speed(self._curve_speed(temp))
                else:
                    speed = int(fan.get("speed", 45))
                duties.append(int(max(0, min(100, speed)) * 255 / 100))
            duties += [0, 0]
            if duties != self._duties:      # the same duty twice is a wasted call
                self.hardware.set_fan_duty(duties)
                self._duties = duties
        except HardwareError:
            pass

    def _curve_speed(self, temp):
        points = self.state["fans"]["curve"]
        if not points:
            return 50
        if temp <= points[0][0]:
            return points[0][1]
        for (t1, s1), (t2, s2) in zip(points, points[1:]):
            if temp <= t2:
                return s1 + (s2 - s1) * (temp - t1) / max(1, t2 - t1)
        return points[-1][1]

    def _tick(self):
        if not self.hardware.confirmed:
            return
        reading = self.hardware.read_fans()
        if not reading:
            return
        for tile, key in zip(getattr(self, "fan_tiles", []), ("cpu", "gpu")):
            data = reading.get(key) or {}
            if data.get("temp"):
                self._last_temps[tile.index] = int(data["temp"])
            tile.update_reading(int(data.get("temp") or 0),
                                int(data.get("rpm") or 0),
                                data.get("duty"))
        # a curve is only a curve if it is followed: re-apply it as the
        # temperatures move.  The timer runs while the window is open (that is
        # a user action) and, once something has been changed, in the tray too.
        if self.state["fans"].get("enabled", True):
            self._apply_fans()

    # ---- dialogs ---------------------------------------------------------
    def diagnostics(self):
        report = self.hardware.report()
        text = json.dumps(report, indent=2, ensure_ascii=False)
        dialog = QDialog(self)
        dialog.setStyleSheet(self.styleSheet())
        dialog.setWindowTitle(self.tr("hw.diagnostics"))
        dialog.resize(720, 560)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        info = QLabel(self.tr("hw.no_protocol_hint"))
        info.setWordWrap(True)
        layout.addWidget(info)
        view = QLabel(text)
        view.setObjectName("mono")
        view.setTextInteractionFlags(Qt.TextSelectableByMouse)
        view.setWordWrap(True)
        view.setAlignment(Qt.AlignTop)
        view.setStyleSheet("background: rgba(0,0,0,90); border-radius: 10px;"
                           "padding: 12px;")
        layout.addWidget(view, 1)
        row = QHBoxLayout()
        copy = QPushButton(self.tr("hw.copy"))
        copy.setObjectName("segBtn")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(text))
        save = QPushButton(self.tr("hw.diagnostics"))
        save.setObjectName("accentBtn")
        save.clicked.connect(lambda: self._save_report(dialog))
        row.addStretch(1)
        row.addWidget(copy)
        row.addWidget(save)
        layout.addLayout(row)
        dialog.exec()

    def _save_report(self, dialog):
        path = self.hardware.save_report()
        if path:
            QMessageBox.information(dialog, self.tr("hw.diagnostics"),
                                    "%s\n%s" % (self.tr("hw.saved"), path))
        else:
            QMessageBox.warning(dialog, self.tr("hw.diagnostics"),
                                self.tr("hw.needs_admin"))

    def about(self):
        QMessageBox.about(self, self.tr("app.about"),
                          "%s %s\n\n%s" % (APP_NAME, __version__,
                                           self.tr("app.comment")))


def _single_instance():
    """One window per session: a second launch just brings the first one back."""
    name = "HasseTX9ControlCenter-%s" % (os.environ.get("USERNAME")
                                         or os.environ.get("USER") or "user")
    socket = QLocalSocket()
    socket.connectToServer(name)
    if socket.waitForConnected(300):
        socket.write(b"show")
        socket.waitForBytesWritten(300)
        socket.disconnectFromServer()
        return None
    server = QLocalServer()
    if not server.listen(name):
        QLocalServer.removeServer(name)
        if not server.listen(name):
            return None
    return server


def _serve(server, window):
    while server.hasPendingConnections():
        connection = server.nextPendingConnection()
        if connection is None:
            continue
        connection.disconnected.connect(connection.deleteLater)
        window._show_from_tray()


def run(argv=None):
    argv = list(argv or sys.argv)
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("HasseTX9")
    app.setQuitOnLastWindowClosed(False)   # closing the window keeps the tray alive
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "HasseTX9.ControlCenter")
        except Exception:
            pass
    icon = resource("icons", "png", "hassetx9-controlcenter-128.png")
    if os.path.exists(icon):
        app.setWindowIcon(QIcon(icon))
    owner = _single_instance()
    if owner is None:
        return 0
    hardware = Hardware()
    if hardware.available:
        hardware.check()
    window = Window(hardware)
    owner.newConnection.connect(lambda: _serve(owner, window))
    if "--minimized" in argv and window._tray:
        window._telemetry.stop()
        window.hide()
    else:
        window.show()
    return app.exec()
