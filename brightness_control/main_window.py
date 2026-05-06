from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import (
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .config        import load_config, save_config
from .dial_widget   import DialWidget
from .display_source import (
    DisplayData,
    level_to_temp,
    night_tool_available,
    read_display_data,
    set_brightness,
    set_night_mode,
)
from . import theme

POLL_INTERVAL_MS = 2_000


def _label(object_name: str, text: str = "—") -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName(object_name)
    return lbl


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    line.setFrameShape(QFrame.Shape.HLine)
    line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return line


class _RoundedPanel(QWidget):
    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(),
                            theme.CORNER_RADIUS, theme.CORNER_RADIUS)
        p.setClipPath(path)
        p.fillPath(path, QColor(theme.BACKGROUND))


class _TitleBar(QWidget):
    def __init__(self, window: QMainWindow, title: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._window   = window
        self._drag_pos: QPoint | None = None

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 10, 6)
        row.setSpacing(4)
        row.addWidget(_label("title_label", title.upper()))
        row.addStretch()

        for text, name, slot in [
            ("─", "wm_btn",       window.showMinimized),
            ("✕", "wm_btn_close", window.close),
        ]:
            btn = QPushButton(text)
            btn.setObjectName(name)
            btn.setFixedSize(22, 22)
            btn.clicked.connect(slot)
            row.addWidget(btn)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (
                event.globalPosition().toPoint()
                - self._window.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802
        self._drag_pos = None

    def mouseDoubleClickEvent(self, _event) -> None:  # noqa: N802
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        cfg = load_config()
        self._night_level: int = int(cfg.get("night_level", 0))
        self._night_tool  = night_tool_available()

        self._setup_ui()
        self._setup_timer()
        self._poll()

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #

    def _setup_ui(self) -> None:
        panel = _RoundedPanel()
        self.setCentralWidget(panel)

        root = QVBoxLayout(panel)
        root.setContentsMargins(0, 0, 0, 18)
        root.setSpacing(0)
        root.addWidget(_TitleBar(self, "Brightness Control"))

        body = QVBoxLayout()
        body.setContentsMargins(20, 6, 20, 0)
        body.setSpacing(14)
        root.addLayout(body, stretch=1)

        # ── Dials ─────────────────────────────────────────────────────────
        self._dial_brightness = DialWidget(
            label="BRIGHTNESS",
            icon="☀",
            unit="%",
            min_val=1,
            max_val=100,
            step=5,
            color_low=theme.SURFACE2,
            color_high=theme.YELLOW,
        )
        self._dial_brightness.value_changed.connect(self._on_brightness_changed)

        self._dial_night = DialWidget(
            label="NIGHT MODE",
            icon="🌙",
            unit="%",
            min_val=0,
            max_val=100,
            step=5,
            color_low=theme.ACCENT,
            color_high=theme.ORANGE,
        )
        self._dial_night.value_changed.connect(self._on_night_changed)
        self._dial_night.set_value(self._night_level)

        if self._night_tool is None:
            self._dial_night.setToolTip(
                "No color-temperature tool found.\n"
                "Install gammastep, redshift, or wlsunset."
            )
            self._dial_night.mark_applied(False)

        dials_row = QHBoxLayout()
        dials_row.setSpacing(10)
        dials_row.addStretch()
        dials_row.addWidget(self._dial_brightness)
        dials_row.addStretch()
        dials_row.addWidget(self._dial_night)
        dials_row.addStretch()
        body.addLayout(dials_row)

        body.addWidget(_divider())

        # ── Screen info ────────────────────────────────────────────────────
        body.addWidget(_label("section_header", "DISPLAY INFO"))

        self._lbl_connector   = _label("value_label")
        self._lbl_resolution  = _label("value_label")
        self._lbl_backlight   = _label("value_label", "intel_backlight")
        self._lbl_bl_type     = _label("value_label")
        self._lbl_gpu         = _label("value_label")
        self._lbl_temperature = _label("value_label")

        form = QFormLayout()
        form.setSpacing(5)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        for label, widget in [
            ("Connector",    self._lbl_connector),
            ("Resolution",   self._lbl_resolution),
            ("Backlight",    self._lbl_backlight),
            ("Type",         self._lbl_bl_type),
            ("GPU",          self._lbl_gpu),
            ("Temperature",  self._lbl_temperature),
        ]:
            form.addRow(_label("field_label", label), widget)

        body.addLayout(form)

        # ── Night-mode tool hint ───────────────────────────────────────────
        if self._night_tool is None:
            hint = _label(
                "hint_label",
                "Night mode needs: gammastep / redshift / wlsunset",
            )
            body.addWidget(hint, alignment=Qt.AlignmentFlag.AlignHCenter)
        else:
            hint = _label("hint_label", f"Night mode via {self._night_tool}")
            body.addWidget(hint, alignment=Qt.AlignmentFlag.AlignHCenter)

    # ------------------------------------------------------------------ #
    # Timer & polling
    # ------------------------------------------------------------------ #

    def _setup_timer(self) -> None:
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(POLL_INTERVAL_MS)

    def _poll(self) -> None:
        data = read_display_data(night_level=self._night_level)

        # Sync brightness dial without emitting (avoids feedback loop)
        self._dial_brightness.set_value(data.brightness_pct)

        self._lbl_connector.setText(data.connector)
        self._lbl_resolution.setText(data.resolution)
        self._lbl_bl_type.setText(data.backlight_type)
        self._lbl_gpu.setText(data.gpu_name)

        temp = level_to_temp(self._night_level)
        self._lbl_temperature.setText(f"{temp} K")

    # ------------------------------------------------------------------ #
    # Dial callbacks
    # ------------------------------------------------------------------ #

    def _on_brightness_changed(self, pct: int) -> None:
        ok = set_brightness(pct)
        self._dial_brightness.mark_applied(ok)

    def _on_night_changed(self, level: int) -> None:
        self._night_level = level
        save_config({"night_level": level})

        temp = level_to_temp(level)
        self._lbl_temperature.setText(f"{temp} K")

        ok = set_night_mode(level) if self._night_tool else False
        self._dial_night.mark_applied(ok)
