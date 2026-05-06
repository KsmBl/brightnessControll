from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

_BACKLIGHT_DIR = Path("/sys/class/backlight/intel_backlight")
_DRM_DIR       = Path("/sys/class/drm")

# Color-temperature tools tried in order
_TEMP_CMDS = [
    lambda t: ["gammastep", "-O", str(t)],
    lambda t: ["redshift",  "-O", str(t)],
    lambda t: ["wlsunset",  "-t", str(t), "-T", str(t)],
    lambda t: ["hyprsunset", "-t", str(t)],
]

# Night-mode level → temperature (K): 0 = 6500 K (day), 100 = 2700 K (warm)
_TEMP_MAX = 6500
_TEMP_MIN = 2700


def level_to_temp(level: int) -> int:
    return int(_TEMP_MAX - (level / 100) * (_TEMP_MAX - _TEMP_MIN))


def temp_to_level(temp_k: int) -> int:
    return int((_TEMP_MAX - temp_k) / (_TEMP_MAX - _TEMP_MIN) * 100)


@dataclass
class DisplayData:
    brightness_pct: int = 0
    brightness_raw: int = 0
    max_brightness:  int = 1
    night_level:     int = 0
    connector:       str = "—"
    resolution:      str = "—"
    backlight_type:  str = "—"
    gpu_name:        str = "—"


def read_brightness() -> tuple[int, int]:
    """Return (current_raw, max_raw). Uses brightnessctl for reliability."""
    try:
        cur = int(subprocess.check_output(
            ["brightnessctl", "-d", "intel_backlight", "get"],
            stderr=subprocess.DEVNULL,
        ).strip())
        mx = int(subprocess.check_output(
            ["brightnessctl", "-d", "intel_backlight", "max"],
            stderr=subprocess.DEVNULL,
        ).strip())
        return cur, mx
    except Exception:
        try:
            cur = int((_BACKLIGHT_DIR / "brightness").read_text().strip())
            mx  = int((_BACKLIGHT_DIR / "max_brightness").read_text().strip())
            return cur, mx
        except Exception:
            return 0, 1


def set_brightness(pct: int) -> bool:
    """Set brightness to pct (0-100). Returns True on success."""
    cur, mx = read_brightness()
    raw = max(1, int(pct / 100 * mx))
    try:
        result = subprocess.run(
            ["brightnessctl", "-d", "intel_backlight", "set", str(raw)],
            capture_output=True,
        )
        return result.returncode == 0
    except Exception:
        try:
            (_BACKLIGHT_DIR / "brightness").write_text(str(raw))
            return True
        except Exception:
            return False


def set_night_mode(level: int) -> bool:
    """Apply color temperature for the given night-mode level (0-100)."""
    temp = level_to_temp(level)

    # Try native Wayland protocol first (no external tools required)
    from .wayland_gamma import set_temperature
    if set_temperature(temp):
        return True

    # Fallback: external CLI tools
    for make_cmd in _TEMP_CMDS:
        cmd = make_cmd(temp)
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=3)
            if r.returncode == 0:
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return False


def night_tool_available() -> str | None:
    """Return 'wayland' if zwlr_gamma_control is reachable, else a CLI tool name."""
    from .wayland_gamma import set_temperature as _wl
    # Probe with a neutral temperature — no visible change, just a handshake test
    try:
        if _wl(6500):
            return "wayland"
    except Exception:
        pass
    for name in ("gammastep", "redshift", "wlsunset", "hyprsunset"):
        try:
            subprocess.run(["which", name], capture_output=True, check=True)
            return name
        except subprocess.CalledProcessError:
            pass
    return None


def read_display_data(night_level: int = 0) -> DisplayData:
    cur, mx = read_brightness()
    pct = int(cur / mx * 100) if mx else 0

    connector = _find_connected_connector()
    resolution = _read_resolution(connector) if connector != "—" else "—"
    bl_type = _read_backlight_type()
    gpu = _read_gpu_name()

    return DisplayData(
        brightness_pct=pct,
        brightness_raw=cur,
        max_brightness=mx,
        night_level=night_level,
        connector=connector,
        resolution=resolution,
        backlight_type=bl_type,
        gpu_name=gpu,
    )


def _find_connected_connector() -> str:
    try:
        for entry in sorted(_DRM_DIR.iterdir()):
            status = entry / "status"
            if status.exists() and status.read_text().strip() == "connected":
                return entry.name.split("-", 1)[-1] if "-" in entry.name else entry.name
    except Exception:
        pass
    return "—"


def _read_resolution(connector: str) -> str:
    try:
        for entry in _DRM_DIR.iterdir():
            if connector in entry.name:
                modes = (entry / "modes").read_text().strip().splitlines()
                if modes:
                    return modes[0]
    except Exception:
        pass
    return "—"


def _read_backlight_type() -> str:
    try:
        return (_BACKLIGHT_DIR / "type").read_text().strip()
    except Exception:
        return "—"


def _read_gpu_name() -> str:
    try:
        for p in Path("/sys/class/drm").iterdir():
            vendor_path = p / "device" / "vendor"
            device_path = p / "device" / "device"
            if vendor_path.exists() and device_path.exists():
                vid = vendor_path.read_text().strip()
                did = device_path.read_text().strip()
                if vid == "0x8086":
                    return f"Intel ({did})"
                if vid == "0x10de":
                    return f"NVIDIA ({did})"
                if vid == "0x1002":
                    return f"AMD ({did})"
    except Exception:
        pass
    return "—"
