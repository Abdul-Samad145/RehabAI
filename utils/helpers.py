from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_DIR = PROJECT_ROOT / "config"


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def safe_text(value: str, fallback: str = "Unknown") -> str:
    value = (value or "").strip()
    return value if value else fallback


def camera_index() -> int:
    raw = os.getenv("REHABAI_CAMERA_INDEX", "0")
    try:
        return int(raw)
    except ValueError:
        return 0
