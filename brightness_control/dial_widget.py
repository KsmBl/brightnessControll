from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from . import theme

# ── Arc geometry constants ────────────────────────────────────────────────── #
# Arc spans from 8-o'clock (240° CW from top) to 4-o'clock (120° CW from top),
# sweeping clockwise through 12-o'clock.  Dead zone: 120° < θ < 240°.
#
# Qt's drawArc uses CCW-positive angles from 3-o'clock (standard math).
#   8-o'clock = 210° in Qt,  CW sweep = negative span.
_ARC_Y     = 28
_ARC_SIZE  = 138
_ARC_THICK = 13
_HIT_RADIUS = 20   # px — how close the mouse must be to grab the head

# CW-from-top geometry (used in the drag math)
_CW_START = 240   # degrees — arc start (8 o'clock)
_CW_SPAN  = 240   # degrees — total arc sweep


class DialWidget(QWidget):
    """Circular arc dial.  Drag the head, scroll the wheel, or use arrow keys."""

    value_changed = pyqtSignal(int)

    def __init__(
        self,
        label: str,
        icon: str,
        unit: str = "%",
        min_val: int = 0,
        max_val: int = 100,
        step: int = 5,
        color_low: str = theme.SURFACE2,
        color_high: str = theme.YELLOW,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._label      = label
        self._icon       = icon
        self._unit       = unit
        self._min        = min_val
        self._max        = max_val
        self._step       = step
        self._value      = min_val
        self._color_low  = QColor(color_low)
        self._color_high = QColor(color_high)
        self._applied    = True

        self._dragging      = False
        self._hovering_head = False

        self.setFixedSize(168, 210)
        self.setFocusPolicy(Qt.FocusPolicy.WheelFocus)
        self.setMouseTracking(True)   # needed for hover-without-click

    # ── Public API ────────────────────────────────────────────────────────── #

    @property
    def value(self) -> int:
        return self._value

    def set_value(self, v: int, *, emit: bool = False) -> None:
        v = max(self._min, min(self._max, v))
        if v != self._value:
            self._value = v
            self.update()
            if emit:
                self.value_changed.emit(v)

    def mark_applied(self, ok: bool) -> None:
        self._applied = ok
        self.update()

    # ── Geometry helpers ──────────────────────────────────────────────────── #

    def _fraction(self) -> float:
        span = self._max - self._min
        return (self._value - self._min) / span if span else 0.0

    def _arc_center(self) -> tuple[float, float]:
        return self.width() / 2, _ARC_Y + _ARC_SIZE / 2

    def _arc_radius(self) -> float:
        return _ARC_SIZE / 2   # midline of the arc stroke

    def _head_pos(self) -> tuple[float, float]:
        """Pixel position of the arc's moving endpoint (the 'head')."""
        angle = math.radians((_CW_START + self._fraction() * _CW_SPAN) % 360)
        cx, cy = self._arc_center()
        r = self._arc_radius()
        return cx + r * math.sin(angle), cy - r * math.cos(angle)

    def _mouse_angle_cw(self, pos: QPointF) -> float:
        """Mouse position → degrees clockwise from 12-o'clock, in [0, 360)."""
        cx, cy = self._arc_center()
        return math.degrees(math.atan2(pos.x() - cx, -(pos.y() - cy))) % 360

    def _angle_to_fraction(self, angle: float) -> float | None:
        """CW-from-top angle → dial fraction, or None if in dead zone."""
        # Rebase so arc start (240°) = 0, arc end (120°) = _CW_SPAN
        a = (angle - _CW_START + 360) % 360
        # Angles within 5° before arc start wrap to near-360; snap them to 0
        # so floating-point positions at f=0 don't fall into the dead zone.
        if a > 360 - 5:
            return 0.0
        if a > _CW_SPAN:       # dead zone (between arc end and arc start)
            return None
        return a / _CW_SPAN

    def _near_head(self, pos: QPointF) -> bool:
        hx, hy = self._head_pos()
        return math.hypot(pos.x() - hx, pos.y() - hy) < _HIT_RADIUS

    # ── Color helpers ─────────────────────────────────────────────────────── #

    def _arc_color(self) -> QColor:
        f = self._fraction()
        r = int(self._color_low.red()   + f * (self._color_high.red()   - self._color_low.red()))
        g = int(self._color_low.green() + f * (self._color_high.green() - self._color_low.green()))
        b = int(self._color_low.blue()  + f * (self._color_high.blue()  - self._color_low.blue()))
        return QColor(r, g, b)

    def _format_value(self) -> str:
        return f"{self._value} K" if self._unit == "K" else f"{self._value}{self._unit}"

    # ── Painting ──────────────────────────────────────────────────────────── #

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w       = self.width()
        arc_x   = (w - _ARC_SIZE) // 2
        arc_rect = QRectF(arc_x, _ARC_Y, _ARC_SIZE, _ARC_SIZE)
        f        = self._fraction()

        # ── Label ─────────────────────────────────────────────────────────
        font = QFont()
        font.setPointSize(8)
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
        p.setFont(font)
        p.setPen(QColor(theme.SUBTEXT))
        p.drawText(0, 4, w, 20, Qt.AlignmentFlag.AlignHCenter, self._label)

        # ── Track ─────────────────────────────────────────────────────────
        p.setPen(QPen(QColor(theme.SURFACE2), _ARC_THICK,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(arc_rect, 210 * 16, -240 * 16)  # Qt CCW: start=210°, span=-240°

        # ── Progress arc ──────────────────────────────────────────────────
        if f > 0:
            p.setPen(QPen(self._arc_color(), _ARC_THICK,
                          Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, 210 * 16, int(-240 * f) * 16)

        # ── Inner circle ──────────────────────────────────────────────────
        inset    = _ARC_THICK + 7
        inner_sz = _ARC_SIZE - inset * 2
        inner_x  = arc_x + inset
        inner_y  = _ARC_Y + inset
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.SURFACE))
        p.drawEllipse(inner_x, inner_y, inner_sz, inner_sz)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(theme.SURFACE2), 1))
        p.drawEllipse(inner_x, inner_y, inner_sz, inner_sz)

        # ── Icon ──────────────────────────────────────────────────────────
        cx = arc_x + _ARC_SIZE // 2
        cy = int(_ARC_Y + _ARC_SIZE / 2)
        p.setPen(self._arc_color() if f > 0.05 else QColor(theme.SUBTEXT))
        font = QFont()
        font.setPointSize(24)
        p.setFont(font)
        p.drawText(cx - 20, cy - 34, 40, 42, Qt.AlignmentFlag.AlignCenter, self._icon)

        # ── Value text ────────────────────────────────────────────────────
        p.setPen(QColor(theme.TEXT))
        font = QFont()
        font.setPointSize(11)
        font.setBold(True)
        p.setFont(font)
        p.drawText(cx - 40, cy + 12, 80, 22, Qt.AlignmentFlag.AlignCenter,
                   self._format_value())

        # ── Head handle ───────────────────────────────────────────────────
        hx, hy = self._head_pos()
        head_color = self._arc_color() if f > 0 else QColor(theme.SURFACE2)

        if self._dragging:
            # Solid filled circle + bright ring
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(head_color)
            p.drawEllipse(QRectF(hx - 8, hy - 8, 16, 16))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(theme.TEXT), 2.0))
            p.drawEllipse(QRectF(hx - 11, hy - 11, 22, 22))
        elif self._hovering_head:
            # Slightly bigger + accent ring
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(head_color)
            p.drawEllipse(QRectF(hx - 8, hy - 8, 16, 16))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(theme.ACCENT), 1.5))
            p.drawEllipse(QRectF(hx - 10, hy - 10, 20, 20))
        else:
            # Subtle dot at head so users know it's draggable
            p.setPen(Qt.PenStyle.NoPen)
            c = QColor(head_color)
            c.setAlpha(180)
            p.setBrush(c)
            p.drawEllipse(QRectF(hx - 5, hy - 5, 10, 10))

        # ── Error dot ─────────────────────────────────────────────────────
        if not self._applied:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.RED))
            p.drawEllipse(w - 14, _ARC_Y + 4, 8, 8)

        # ── Bottom hints ──────────────────────────────────────────────────
        font = QFont(); font.setPointSize(7)
        p.setFont(font)
        p.setPen(QColor(theme.SURFACE2))
        bottom_y = _ARC_Y + _ARC_SIZE + 8
        p.drawText(arc_x - 6,             bottom_y, 24, 16, Qt.AlignmentFlag.AlignCenter, "–")
        p.drawText(arc_x + _ARC_SIZE - 18, bottom_y, 24, 16, Qt.AlignmentFlag.AlignCenter, "+")
        p.drawText(0, bottom_y, w, 16, Qt.AlignmentFlag.AlignCenter,
                   "drag · scroll")

        p.end()

    # ── Input events ──────────────────────────────────────────────────────── #

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        if self._near_head(pos):
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        if self._dragging:
            angle    = self._mouse_angle_cw(pos)
            fraction = self._angle_to_fraction(angle)
            if fraction is not None:
                raw = self._min + fraction * (self._max - self._min)
                self.set_value(round(raw), emit=True)
        else:
            near = self._near_head(pos)
            if near != self._hovering_head:
                self._hovering_head = near
                self.setCursor(Qt.CursorShape.OpenHandCursor if near
                               else Qt.CursorShape.ArrowCursor)
                self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            near = self._near_head(event.position())
            self._hovering_head = near
            self.setCursor(Qt.CursorShape.OpenHandCursor if near
                           else Qt.CursorShape.ArrowCursor)
            self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802
        delta = self._step if event.angleDelta().y() > 0 else -self._step
        self.set_value(self._value + delta, emit=True)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Right):
            self.set_value(self._value + self._step, emit=True)
        elif event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Left):
            self.set_value(self._value - self._step, emit=True)
