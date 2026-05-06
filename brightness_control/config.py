from __future__ import annotations
import json
from pathlib import Path

_CONFIG_PATH = Path.home() / ".config" / "brightnesscontrol" / "config.json"


def load_config() -> dict:
    try:
        return json.loads(_CONFIG_PATH.read_text())
    except Exception:
        return {}


def save_config(data: dict) -> None:
    _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    cfg.update(data)
    _CONFIG_PATH.write_text(json.dumps(cfg, indent=2))
