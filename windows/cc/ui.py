"""The window of the Windows build: the same two pages as on Linux, in Qt."""
from __future__ import annotations

import json
import math
import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QConicalGradient, QFont, QIcon,
                           QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFrame,
                               QHBoxLayout, QLabel, QMenu, QMessageBox,
                               QPushButton, QSizePolicy, QSlider, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from . import APP_NAME, __version__
from .hw import Hardware, HardwareError
from .i18n import NAMES, language, tr
from .state import load_state, save_state

BG = "#121119"
CARD = "#1B1A25"
CARD_HIGH = "#242232"
TEXT = "#F3F1F8"
DIM = "#9C98AD"
LINE = "rgba(255,255,255,0.08)"
PRESETS = [
    ("ice", "#8FD4FF"), ("mint", "#7CE8C1"), ("lime", "#C8F26B"),
    ("gold", "#FFD166"), ("coral", "#FF8A7A"), ("rose", "#FF8CA1"),
    ("violet", "#B692FF"), ("blue", "#6E8BFF"),
]
EFFECTS = ("static", "rainbow", "breathe")


def resource(*parts):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, *parts)


def stylesheet(accent):
    accent = QColor(accent)
    soft = QColor(accent)
    soft.setAlpha(48)
    border = QColor(accent)
    border.setAlpha(150)
    return f"""
    QWidget {{
        background: transparent;
        color: {TEXT};
        font-family: "Segoe UI Variable Display", "Segoe UI", "Inter", sans-serif;
        font-size: 14px;
    }}
    QWidget#root {{ background: {BG}; }}
    QFrame#card {{
        background: {CARD};
        border: 1px solid {LINE};
        border-radius: 18px;
    }}
    QFrame#cardHigh {{ background: {CARD_HIGH}; border: 1px solid {LINE}; border-radius: 16px; }}
    QLabel#title {{ font-size: 26px; font-weight: 600; }}
    QLabel#subtitle {{ color: {DIM}; font-size: 13px; }}
    QLabel#caption {{ color: {DIM}; font-size: 12px; }}
    QLabel#section {{ font-size: 16px; font-weight: 600; }}
    QLabel#big {{ font-size: 34px; font-weight: 600; }}
    QLabel#mono {{ font-family: "Cascadia Mono", "Consolas", monospace; font-size: 12px; }}
    QLabel#pill {{
        background: {soft.name(QColor.HexArgb)};
        color: {accent.name()};
        border: 1px solid {border.name(QColor.HexArgb)};
        border-radius: 12px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#tab {{
        background: transparent; color: {DIM};
        border: 1px solid transparent; border-radius: 12px;
        padding: 9px 20px; font-weight: 600;
    }}
    QPushButton#tab:hover {{ color: {TEXT}; }}
    QPushButton#tab:checked {{ background: {soft.name(QColor.HexArgb)}; color: {accent.name()};
        border: 1px solid {border.name(QColor.HexArgb)}; }}
    QPushButton#ghost {{
        background: rgba(255,255,255,0.04); border: 1px solid {LINE};
        border-radius: 10px; padding: 9px 14px; color: {TEXT}; text-align: left;
    }}
    QPushButton#ghost:hover {{ background: rgba(255,255,255,0.09); }}
    QPushButton#ghost:checked {{ border: 1px solid {border.name(QColor.HexArgb)};
        background: {soft.name(QColor.HexArgb)}; color: {accent.name()}; }}
    QPushButton#accent {{
        background: {accent.name()}; color: #12111A; border: none;
        border-radius: 10px; padding: 9px 18px; font-weight: 600;
    }}
    QSlider::groove:horizontal {{ height: 6px; background: rgba(255,255,255,0.10); border-radius: 3px; }}
    QSlider::sub-page:horizontal {{ background: {accent.name()}; border-radius: 3px; }}
    QSlider::handle:horizontal {{
        width: 18px; margin: -6px 0; border-radius: 9px;
        background: {TEXT}; border: 2px solid {accent.name()};
    }}
    QCheckBox {{ color: {DIM}; }}
    QToolButton#menu {{ background: rgba(255,255,255,0.05); border: 1px solid {LINE};
        border-radius: 10px; padding: 6px 12px; color: {DIM}; }}
    QToolButton#menu:hover {{ color: {TEXT}; }}
    QMenu {{ background: {CARD_HIGH}; border: 1px solid {LINE}; border-radius: 10px; padding: 6px; }}
    QMenu::item {{ padding: 7px 26px 7px 14px; border-radius: 6px; color: {TEXT}; }}
    QMenu::item:selected {{ background: {soft.name(QColor.HexArgb)}; }}
    QMenu::indicator {{ width: 0; }}
    """


class Toggle(QWidget):
    """A small animated switch."""

    changed = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self._checked = bool(checked)
        self._pos = 1.0 if checked else 0.0
        self._accent = QColor("#FF8CA1")
        self.setFixedSize(48, 28)
        self.setCursor(Qt.PointingHandCursor)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def _tick(self):
        step = 0.14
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
        track = QRectF(1, 3, self.width() - 2, self.height() - 6)
        color = QColor(self._accent)
        color.setAlphaF(0.38 + 0.62 * self._pos)
        p.setPen(Qt.NoPen)
        p.setBrush(color if self._checked else QColor(255, 255, 255, 38))
        p.drawRoundedRect(track, track.height() / 2, track.height() / 2)
        x = 4 + (self.width() - self.height()) * self._pos
        p.setBrush(QColor(TEXT))
        p.drawEllipse(QRectF(x, 4, self.height() - 8, self.height() - 8))


class ColorWheel(QWidget):
    changed = Signal(QColor)

    def __init__(self, size=228, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CrossCursor)
        self._color = QColor("#FF8CA1")

    def set_color(self, color):
        self._color = QColor(color)
        self.update()

    def _pick(self, pos):
        center = QPointF(self.width() / 2, self.height() / 2)
        dx, dy = pos.x() - center.x(), pos.y() - center.y()
        radius = min(self.width(), self.height()) / 2 - 8
        dist = min(1.0, math.hypot(dx, dy) / radius)
        hue = (math.degrees(math.atan2(dy, dx)) + 360) % 360
        self._color = QColor.fromHsvF(hue / 360.0, dist, 1.0)
        self.changed.emit(self._color)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pick(event.position())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._pick(event.position())

    def _marker(self):
        hole = self._color.hsvHueF() if self._color.hsvHueF() >= 0 else 0.0
        sat = self._color.saturationF()
        angle = math.radians(hole * 360)
        radius = (min(self.width(), self.height()) / 2 - 8) * sat
        center = QPointF(self.width() / 2, self.height() / 2)
        return QPointF(center.x() + math.cos(angle) * radius,
                       center.y() + math.sin(angle) * radius)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(8, 8, self.width() - 16, self.height() - 16)
        center = rect.center()
        conic = QConicalGradient(center, 0)
        for step in range(0, 361, 10):
            conic.setColorAt((step % 360) / 360.0, QColor.fromHsv(step % 360, 255, 255))
        p.setPen(Qt.NoPen)
        p.setBrush(conic)
        p.drawEllipse(rect)
        radial = QRadialGradient(center, rect.width() / 2)
        radial.setColorAt(0.0, QColor(255, 255, 255, 235))
        radial.setColorAt(0.85, QColor(255, 255, 255, 0))
        p.setBrush(radial)
        p.drawEllipse(rect)
        p.setBrush(self._color)
        p.setPen(QPen(QColor(255, 255, 255, 235), 3))
        p.drawEllipse(self._marker(), 10, 10)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 90), 2))
        p.drawEllipse(rect)


class Preset(QToolButton):
    def __init__(self, color, parent=None):
        super().__init__(parent)
        self.color = QColor(color)
        self.setFixedSize(30, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)
        self.setToolTip(color)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        chosen = self.isChecked()
        p.setPen(QPen(QColor(255, 255, 255, 220), 2) if chosen else QPen(Qt.NoPen))
        p.setBrush(self.color)
        p.drawEllipse(QRectF(3, 3, 24, 24))


class KeyboardPreview(QWidget):
    """A small keyboard that lights up with the chosen colour and effect."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(138)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._color = QColor("#FF8CA1")
        self._brightness = 0.8
        self._mode = "static"
        self._on = True
        self._phase = 0.0

    def set_state(self, color, brightness, mode, on):
        self._color = QColor(color)
        self._brightness = max(0.0, min(1.0, brightness / 100.0))
        self._mode = mode
        self._on = on
        self.update()

    def set_phase(self, phase):
        self._phase = phase
        if self._mode != "static" and self._on:
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rows = (14, 14, 13, 12, 7)
        gap = 5
        margin = 6
        key_h = min(22.0, (self.height() - margin * 2 - gap * (len(rows) - 1)) / len(rows))
        for row_index, count in enumerate(rows):
            offset = row_index * 6
            available = self.width() - margin * 2 - offset
            key_w = (available - gap * (count - 1)) / count
            y = margin + row_index * (key_h + gap)
            for column in range(count):
                x = margin + offset + column * (key_w + gap)
                color = QColor(self._color)
                if self._mode == "rainbow":
                    hue = int((self._phase * 90 + column * 24 + row_index * 12) % 360)
                    color = QColor.fromHsv(hue, 210, 255)
                alpha = 210 if self._on else 22
                if self._mode == "breathe" and self._on:
                    alpha = int(60 + 170 * (0.5 + 0.5 * math.sin(self._phase * 2.2)))
                color.setAlpha(int(alpha * max(0.18, self._brightness)))
                p.setPen(QPen(QColor(255, 255, 255, 18), 1))
                p.setBrush(color)
                p.drawRoundedRect(QRectF(x, y, key_w, key_h), 4, 4)


class Curve(QWidget):
    changed = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.points = [[35, 0], [45, 25], [55, 35], [65, 50], [75, 65], [85, 82], [95, 100]]
        self._drag = None
        self._accent = QColor("#FF8CA1")

    def set_points(self, points):
        self.points = sorted([list(p) for p in points], key=lambda p: p[0])
        self.update()

    def set_accent(self, color):
        self._accent = QColor(color)
        self.update()

    def _area(self):
        return QRectF(44, 22, max(50, self.width() - 66), max(50, self.height() - 58))

    def _to_widget(self, temp, speed):
        area = self._area()
        x = area.left() + (max(30, min(100, temp)) - 30) / 70.0 * area.width()
        y = area.bottom() - (max(0, min(100, speed)) / 100.0) * area.height()
        return QPointF(x, y)

    def _from_widget(self, pos):
        area = self._area()
        temp = 30 + (pos.x() - area.left()) / area.width() * 70
        speed = (area.bottom() - pos.y()) / area.height() * 100
        return max(30, min(100, temp)), max(0, min(100, speed))

    def _nearest(self, pos):
        best, dist = None, 18
        for index, (temp, speed) in enumerate(self.points):
            point = self._to_widget(temp, speed)
            d = math.hypot(point.x() - pos.x(), point.y() - pos.y())
            if d < dist:
                best, dist = index, d
        return best

    def mousePressEvent(self, event):
        pos = event.position()
        index = self._nearest(pos)
        if event.button() == Qt.RightButton:
            if index is not None and 1 < len(self.points) - 1:
                del self.points[index]
                self.changed.emit(self.points)
                self.update()
            return
        if index is None and event.button() == Qt.LeftButton:
            temp, speed = self._from_widget(pos)
            self.points.append([round(temp), round(speed)])
            self.points.sort(key=lambda p: p[0])
            index = self._nearest(pos)
            self.changed.emit(self.points)
        self._drag = index

    def mouseMoveEvent(self, event):
        if self._drag is None:
            return
        temp, speed = self._from_widget(event.position())
        index = self._drag
        low = self.points[index - 1][0] + 2 if index > 0 else 30
        high = self.points[index + 1][0] - 2 if index < len(self.points) - 1 else 100
        self.points[index] = [round(max(low, min(high, temp))), round(speed)]
        self.changed.emit(self.points)
        self.update()

    def mouseReleaseEvent(self, event):
        self._drag = None

    def mouseDoubleClickEvent(self, event):
        temp, speed = self._from_widget(event.position())
        self.points.append([round(temp), round(speed)])
        self.points.sort(key=lambda p: p[0])
        self.changed.emit(self.points)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        area = self._area()
        p.setFont(QFont(p.font().family(), 8))
        for step in range(0, 101, 10):
            y = area.bottom() - step / 100.0 * area.height()
            p.setPen(QPen(QColor(255, 255, 255, 16), 1))
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            p.setPen(QColor(DIM))
            p.drawText(QRectF(0, y - 8, 38, 16), Qt.AlignRight | Qt.AlignVCenter, str(step))
        for temp in (30, 40, 50, 60, 70, 80, 90, 100):
            x = area.left() + (temp - 30) / 70.0 * area.width()
            p.setPen(QPen(QColor(255, 255, 255, 16), 1))
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
            p.setPen(QColor(DIM))
            p.drawText(QRectF(x - 16, area.bottom() + 6, 40, 16),
                       Qt.AlignLeft | Qt.AlignVCenter, str(temp))
        if len(self.points) < 2:
            return
        path = QPainterPath()
        first = self._to_widget(*self.points[0])
        path.moveTo(first.x(), area.bottom())
        for temp, speed in self.points:
            path.lineTo(self._to_widget(temp, speed))
        last = self._to_widget(*self.points[-1])
        path.lineTo(last.x(), area.bottom())
        path.closeSubpath()
        grad = QLinearGradient(0, area.top(), 0, area.bottom())
        fill = QColor(self._accent)
        fill.setAlpha(96)
        clear = QColor(self._accent)
        clear.setAlpha(0)
        grad.setColorAt(0, fill)
        grad.setColorAt(1, clear)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPath(path)
        line = QPainterPath()
        line.moveTo(self._to_widget(*self.points[0]))
        for temp, speed in self.points[1:]:
            line.lineTo(self._to_widget(temp, speed))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(self._accent, 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(line)
        for temp, speed in self.points:
            point = self._to_widget(temp, speed)
            p.setPen(QPen(QColor(BG), 2))
            p.setBrush(QColor(TEXT))
            p.drawEllipse(point, 5.5, 5.5)


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(22, 20, 22, 22)
        self.body.setSpacing(12)


def heading(title, subtitle=None):
    box = QVBoxLayout()
    box.setSpacing(3)
    label = QLabel(title)
    label.setObjectName("section")
    box.addWidget(label)
    if subtitle:
        sub = QLabel(subtitle)
        sub.setObjectName("subtitle")
        sub.setWordWrap(True)
        box.addWidget(sub)
    return box


class FanCard(QFrame):
    toggled = Signal(bool)
    speed = Signal(int)

    def __init__(self, name, accent, lang="en", parent=None):
        super().__init__(parent)
        self.lang = lang
        self.setObjectName("cardHigh")
        self.body = QHBoxLayout(self)
        self.body.setContentsMargins(20, 16, 20, 16)
        left = QVBoxLayout()
        left.setSpacing(2)
        self.name = QLabel(name)
        self.name.setObjectName("caption")
        self.temp = QLabel("—°")
        self.temp.setObjectName("big")
        self.rpm = QLabel("—")
        self.rpm.setObjectName("caption")
        left.addWidget(self.name)
        left.addWidget(self.temp)
        left.addWidget(self.rpm)
        self.body.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(6)
        row = QHBoxLayout()
        self.auto = QCheckBox()
        self.auto.setChecked(True)
        self.mode = QLabel()
        self.mode.setObjectName("caption")
        row.addWidget(self.auto)
        row.addWidget(self.mode)
        row.addStretch(1)
        right.addLayout(row)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(45)
        right.addWidget(self.slider)
        self.body.addLayout(right, 1)
        self.auto.stateChanged.connect(
            lambda _=0: (self._refresh(), self.toggled.emit(self.auto.isChecked())))
        self.slider.valueChanged.connect(lambda v: self.speed.emit(v))
        self._refresh()

    def _refresh(self):
        auto = self.auto.isChecked()
        self.slider.setEnabled(not auto)
        self.mode.setText(tr("fans.auto", self.lang) if auto else tr("fans.manual", self.lang))

    def set_accent(self, color):
        self.slider.setStyleSheet(
            "QSlider::handle:horizontal{background:#F3F1F8;border:2px solid %s;}"
            "QSlider::sub-page:horizontal{background:%s;}" % (color, color))


class Window(QWidget):
    def __init__(self, hardware, parent=None):
        super().__init__(parent)
        self.hardware = hardware
        self.state = load_state()
        self.lang = language(self.state.get("lang", ""))
        self.page = 0
        self.fans = None
        self._phase = 0.0
        self.setObjectName("root")
        self.setWindowTitle(APP_NAME)
        self.resize(1120, 800)
        self.setMinimumSize(980, 720)
        icon = resource("icons", "png", "hassetx9-controlcenter-128.png")
        if os.path.exists(icon):
            self.setWindowIcon(QIcon(icon))
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.container = QWidget()
        root.addWidget(self.container)
        self._build()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(2000)
        self._effect_timer = QTimer(self)
        self._effect_timer.timeout.connect(self._animate)
        self._effect_timer.start(300)
        self._apply_all()

    # ---- text ------------------------------------------------------------
    def tr(self, key):
        return tr(key, self.lang)

    # ---- building --------------------------------------------------------
    def _build(self):
        outer = QVBoxLayout(self.container)
        outer.setContentsMargins(30, 24, 30, 26)
        outer.setSpacing(18)

        top = QHBoxLayout()
        top.setSpacing(14)
        icon_path = resource("icons", "png", "hassetx9-controlcenter-64.png")
        if os.path.exists(icon_path):
            image = QLabel()
            image.setPixmap(QIcon(icon_path).pixmap(34, 34))
            top.addWidget(image)
        names = QVBoxLayout()
        names.setSpacing(0)
        title = QLabel(APP_NAME)
        title.setObjectName("title")
        sub = QLabel(self.tr("app.comment"))
        sub.setObjectName("subtitle")
        names.addWidget(title)
        names.addWidget(sub)
        top.addLayout(names)
        top.addStretch(1)
        pill = QLabel(self.tr("hw.ready") if self.hardware.confirmed
                      else (self.tr("hw.no_protocol") if self.hardware.available
                            else self.tr("hw.no_bridge")))
        pill.setObjectName("pill")
        top.addWidget(pill)
        language_button = QToolButton()
        language_button.setObjectName("menu")
        language_button.setText("%s  ▾" % self.tr("lang.menu"))
        menu = QMenu(language_button)
        for code in ("", "ru", "en"):
            label = self.tr("lang.system") if not code else NAMES[code]
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked((self.state.get("lang") or "") == code)
            action.triggered.connect(lambda _=False, c=code: self.set_language(c))
        language_button.setMenu(menu)
        language_button.setPopupMode(QToolButton.InstantPopup)
        top.addWidget(language_button)
        more = QToolButton()
        more.setObjectName("menu")
        more.setText("⋯")
        more_menu = QMenu(more)
        more_menu.addAction(self.tr("hw.diagnostics"), self.diagnostics)
        more_menu.addAction(self.tr("app.about"), self.about)
        more.setMenu(more_menu)
        more.setPopupMode(QToolButton.InstantPopup)
        top.addWidget(more)
        outer.addLayout(top)

        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        self.tab_buttons = []
        for index, key in enumerate(("page.keyboard", "page.fans")):
            button = QPushButton(self.tr(key))
            button.setObjectName("tab")
            button.setCheckable(True)
            button.setChecked(index == self.page)
            button.clicked.connect(lambda _=False, i=index: self.show_page(i))
            tabs.addWidget(button)
            self.tab_buttons.append(button)
        tabs.addStretch(1)
        outer.addLayout(tabs)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._keyboard_page())
        self.stack.addWidget(self._fans_page())
        self.stack.setCurrentIndex(self.page)
        outer.addWidget(self.stack, 1)
        self._apply_accent()

    def _keyboard_page(self):
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)

        left = Card()
        left.body.addLayout(heading(self.tr("rgb.title"), self.tr("rgb.drag")))
        self.wheel = ColorWheel(232)
        self.wheel.set_color(self.state["rgb"]["color"])
        self.wheel.changed.connect(self._color_changed)
        left.body.addSpacing(2)
        left.body.addWidget(self.wheel, 0, Qt.AlignHCenter)
        left.body.addSpacing(2)
        presets_label = QLabel(self.tr("rgb.presets"))
        presets_label.setObjectName("caption")
        left.body.addWidget(presets_label)
        presets = QHBoxLayout()
        presets.setSpacing(8)
        self.preset_buttons = []
        for key, color in PRESETS:
            button = Preset(color)
            button.setToolTip(self.tr("rgb.preset_" + key))
            button.setChecked(QColor(color).name() == QColor(self.state["rgb"]["color"]).name())
            button.clicked.connect(lambda _=False, c=color: self._preset(c))
            presets.addWidget(button)
            self.preset_buttons.append(button)
        presets.addStretch(1)
        left.body.addLayout(presets)
        left.body.addSpacing(4)
        self.preview = KeyboardPreview()
        left.body.addWidget(self.preview)
        left.body.addStretch(1)
        row.addWidget(left, 5)

        right = QVBoxLayout()
        right.setSpacing(14)

        power = Card()
        power_row = QHBoxLayout()
        power_text = QVBoxLayout()
        power_text.setSpacing(2)
        label = QLabel(self.tr("rgb.power"))
        label.setObjectName("section")
        self.power_hint = QLabel(self.tr("rgb.on") if self.state["rgb"]["on"]
                                 else self.tr("rgb.off"))
        self.power_hint.setObjectName("caption")
        power_text.addWidget(label)
        power_text.addWidget(self.power_hint)
        power_row.addLayout(power_text, 1)
        self.power = Toggle(self.state["rgb"]["on"])
        self.power.changed.connect(self._power)
        power_row.addWidget(self.power)
        power.body.addLayout(power_row)
        right.addWidget(power)

        brightness = Card()
        head = QHBoxLayout()
        label = QLabel(self.tr("rgb.brightness"))
        label.setObjectName("section")
        self.brightness_value = QLabel("%d%%" % self.state["rgb"]["brightness"])
        self.brightness_value.setObjectName("caption")
        head.addWidget(label)
        head.addStretch(1)
        head.addWidget(self.brightness_value)
        brightness.body.addLayout(head)
        self.brightness = QSlider(Qt.Horizontal)
        self.brightness.setRange(0, 100)
        self.brightness.setValue(self.state["rgb"]["brightness"])
        self.brightness.valueChanged.connect(self._brightness)
        brightness.body.addWidget(self.brightness)
        right.addWidget(brightness)

        effects = Card()
        effects.body.addLayout(heading(self.tr("rgb.effects")))
        self.effect_buttons = {}
        for mode in EFFECTS:
            button = QPushButton()
            button.setObjectName("ghost")
            button.setCheckable(True)
            button.setToolTip(self.tr("rgb." + mode + "_hint"))
            button.clicked.connect(lambda _=False, m=mode: self._effect(m))
            effects.body.addWidget(button)
            self.effect_buttons[mode] = button
        right.addWidget(effects)
        note = Card()
        note_text = QLabel(self.tr("rgb.keep_hint"))
        note_text.setObjectName("caption")
        note_text.setWordWrap(True)
        note.body.addWidget(note_text)
        right.addWidget(note)
        right.addStretch(1)
        row.addLayout(right, 4)
        self._sync_effects()
        return page

    def _fans_page(self):
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)

        left = Card()
        left.body.addLayout(heading(self.tr("fans.curve"), self.tr("fans.curve_hint")))
        self.curve = Curve()
        self.curve.set_points(self.state["fans"]["curve"])
        self.curve.changed.connect(self._curve_changed)
        left.body.addWidget(self.curve, 1)
        row.addWidget(left, 6)

        right = QVBoxLayout()
        right.setSpacing(14)
        self.fan_cards = []
        for index, name in enumerate(("CPU", "GPU")):
            card = FanCard(name, self.state["rgb"]["color"], self.lang)
            if index < len(self.state["fans"]["fans"]):
                card.auto.setChecked(self.state["fans"]["fans"][index]["auto"])
                card.slider.setValue(self.state["fans"]["fans"][index]["speed"])
            card._refresh()
            card.rpm.setText(self.tr("fans.no_data"))
            card.toggled.connect(self._fan_mode)
            card.speed.connect(self._fan_speed)
            right.addWidget(card)
            self.fan_cards.append(card)
        help_card = Card()
        help_card.body.addLayout(heading(self.tr("fans.help.title")))
        for key in ("fans.help.curve", "fans.help.profile", "fans.help.keep",
                    "fans.help.windows"):
            label = QLabel("·  " + self.tr(key))
            label.setObjectName("caption")
            label.setWordWrap(True)
            help_card.body.addWidget(label)
        right.addWidget(help_card)
        right.addStretch(1)
        row.addLayout(right, 4)
        return page

    def _sync_effects(self):
        mode = self.state["rgb"]["mode"]
        for key, button in getattr(self, "effect_buttons", {}).items():
            button.setChecked(key == mode)
            button.setText(("●  " if key == mode else "") + self.tr("rgb." + key))

    def _sync_preview(self):
        if hasattr(self, "preview"):
            rgb = self.state["rgb"]
            self.preview.set_state(rgb["color"], rgb["brightness"], rgb["mode"], rgb["on"])

    def _apply_accent(self):
        color = QColor(self.state["rgb"]["color"])
        self.setStyleSheet(stylesheet(color.name()))
        if hasattr(self, "wheel"):
            self.wheel.set_color(color)
        if hasattr(self, "preview"):
            self.preview.set_state(color, self.state["rgb"]["brightness"],
                                   self.state["rgb"]["mode"], self.state["rgb"]["on"])
        if hasattr(self, "curve"):
            self.curve.set_accent(color)
        if hasattr(self, "power"):
            self.power.set_accent(color)
        for card in getattr(self, "fan_cards", []):
            card.set_accent(color.name())

    # ---- language --------------------------------------------------------
    def set_language(self, code):
        self.state["lang"] = code
        self.lang = language(code)
        save_state(self.state)
        old = self.container
        self.container = QWidget()
        self.container.setObjectName("root")
        self._build()
        self.layout().replaceWidget(old, self.container)
        self.container.show()
        old.deleteLater()
        self._apply_all()

    # ---- actions ---------------------------------------------------------
    def show_page(self, index):
        self.page = index
        self.stack.setCurrentIndex(index)
        for position, button in enumerate(self.tab_buttons):
            button.setChecked(position == index)

    def _color_changed(self, color):
        self.state["rgb"]["color"] = color.name()
        for button in getattr(self, "preset_buttons", []):
            button.setChecked(button.color.name() == color.name())
        self._apply_accent()
        self._persist()
        self._apply_rgb()

    def _preset(self, color):
        self.state["rgb"]["color"] = color
        self._apply_accent()
        self._persist()
        self._apply_rgb()

    def _power(self, on):
        self.state["rgb"]["on"] = on
        if hasattr(self, "power_hint"):
            self.power_hint.setText(self.tr("rgb.on") if on else self.tr("rgb.off"))
        self._sync_preview()
        self._persist()
        self._apply_rgb()

    def _brightness(self, value):
        self.state["rgb"]["brightness"] = value
        if hasattr(self, "brightness_value"):
            self.brightness_value.setText("%d%%" % value)
        self._sync_preview()
        self._persist()
        self._apply_rgb()

    def _effect(self, mode):
        self.state["rgb"]["mode"] = mode
        self._sync_effects()
        self._sync_preview()
        self._persist()
        self._apply_rgb()

    def _curve_changed(self, points):
        self.state["fans"]["curve"] = [list(p) for p in points]
        self._persist()

    def _fan_mode(self, _=False):
        for index, card in enumerate(self.fan_cards):
            if index < len(self.state["fans"]["fans"]):
                self.state["fans"]["fans"][index]["auto"] = card.auto.isChecked()
        self._persist()
        self._apply_fans()

    def _fan_speed(self, value):
        for index, card in enumerate(self.fan_cards):
            if card.slider.value() == value and index < len(self.state["fans"]["fans"]):
                self.state["fans"]["fans"][index]["speed"] = value
        self._persist()
        self._apply_fans()

    def _persist(self):
        save_state(self.state)

    # ---- hardware --------------------------------------------------------
    def _apply_rgb(self):
        if not self.hardware.confirmed:
            return
        rgb = self.state["rgb"]
        try:
            self.hardware.apply_keyboard(rgb["on"], rgb["brightness"], rgb["color"], rgb["mode"])
        except HardwareError:
            pass

    def _apply_all(self):
        self._apply_rgb()
        self._apply_fans()

    def _apply_fans(self):
        if not self.hardware.confirmed or not self.state["fans"]["enabled"]:
            return
        try:
            if all(fan["auto"] for fan in self.state["fans"]["fans"]):
                self.hardware.set_fan_auto(0x0F)
                return
            duties = []
            for fan in self.state["fans"]["fans"][:2]:
                duties.append(0 if fan["auto"] else int(fan["speed"] * 255 / 100))
            self.hardware.set_fan_duty(duties + [0, 0])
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
        fans = self.hardware.read_fans()
        if not fans:
            return
        self.fans = fans
        for card, key in zip(getattr(self, "fan_cards", []), ("cpu", "gpu")):
            data = fans[key]
            card.temp.setText("%d°" % data["temp"] if data["temp"] else "—°")
            card.rpm.setText("%d rpm" % data["rpm"] if data["rpm"] else "—")

    def _animate(self):
        rgb = self.state["rgb"]
        if not self.hardware.confirmed or not rgb["on"] or rgb["mode"] == "static":
            return
        self._phase += 0.08
        if hasattr(self, "preview"):
            self.preview.set_phase(self._phase)
        try:
            if rgb["mode"] == "rainbow":
                color = QColor.fromHsv(int((self._phase * 60) % 360), 220, 255)
                self.hardware.set_color(color.name())
            else:
                level = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(self._phase * 2.2))
                self.hardware.set_brightness(int(rgb["brightness"] * level))
        except HardwareError:
            pass

    # ---- dialogs ---------------------------------------------------------
    def diagnostics(self):
        report = self.hardware.report()
        text = json.dumps(report, indent=2, ensure_ascii=False)
        dialog = QDialog(self)
        dialog.setWindowTitle(self.tr("hw.diagnostics"))
        dialog.resize(720, 560)
        layout = QVBoxLayout(dialog)
        info = QLabel(self.tr("hw.no_protocol_hint"))
        info.setWordWrap(True)
        layout.addWidget(info)
        view = QLabel(text)
        view.setObjectName("mono")
        view.setTextInteractionFlags(Qt.TextSelectableByMouse)
        view.setWordWrap(True)
        view.setAlignment(Qt.AlignTop)
        view.setStyleSheet("background:#0C0B12;border-radius:10px;padding:12px;")
        layout.addWidget(view, 1)
        row = QHBoxLayout()
        copy = QPushButton(self.tr("hw.copy"))
        copy.setObjectName("ghost")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(text))
        save = QPushButton(self.tr("hw.diagnostics"))
        save.setObjectName("accent")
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
                          "%s %s\n\n%s" % (APP_NAME, __version__, self.tr("app.comment")))


def run(argv=None):
    app = QApplication(argv or sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("HasseTX9")
    hardware = Hardware()
    if hardware.available:
        hardware.check()
    window = Window(hardware)
    window.show()
    return app.exec()
