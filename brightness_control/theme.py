# Catppuccin Mocha palette
BACKGROUND = "#1e1e2e"
SURFACE    = "#313244"
SURFACE2   = "#45475a"
TEXT       = "#cdd6f4"
SUBTEXT    = "#a6adc8"
GREEN      = "#a6e3a1"
YELLOW     = "#f9e2af"
ORANGE     = "#fab387"
RED        = "#f38ba8"
ACCENT     = "#89b4fa"

CORNER_RADIUS = 14

STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: transparent;
    color: {TEXT};
    font-size: 13px;
}}
QLabel {{
    color: {TEXT};
    background: transparent;
}}
QLabel#title_label {{
    color: {SUBTEXT};
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 2px;
    background: transparent;
}}
QLabel#section_header {{
    color: {ACCENT};
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 1px;
}}
QLabel#value_label {{
    color: {TEXT};
    font-size: 14px;
    font-weight: bold;
}}
QLabel#field_label {{
    color: {SUBTEXT};
    font-size: 12px;
}}
QLabel#hint_label {{
    color: {SURFACE2};
    font-size: 10px;
}}
QPushButton#wm_btn {{
    background: transparent;
    color: {SUBTEXT};
    border: none;
    border-radius: 11px;
    font-size: 12px;
    padding: 0px;
}}
QPushButton#wm_btn:hover {{
    background-color: {SURFACE2};
    color: {TEXT};
}}
QPushButton#wm_btn_close {{
    background: transparent;
    color: {SUBTEXT};
    border: none;
    border-radius: 11px;
    font-size: 12px;
    padding: 0px;
}}
QPushButton#wm_btn_close:hover {{
    background-color: {RED};
    color: {BACKGROUND};
}}
QFrame#divider {{
    background-color: {SURFACE2};
    max-height: 1px;
}}
"""
