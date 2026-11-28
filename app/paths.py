"""Filesystem locations used by QASSIMZ FONTs."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import APP_ID

_ENV_DATA_DIR = "QASSIMZ_FONTS_DATA_DIR"


def data_dir() -> Path:
    """Writable per-user application data directory."""
    override = os.environ.get(_ENV_DATA_DIR)
    if override:
        path = Path(override).expanduser()
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        path = Path(base) / "QASSIMZ" / "FONTs"
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / "QASSIMZ" / "FONTs"
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        path = Path(base) / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return data_dir() / "settings.json"


def auth_path() -> Path:
    return data_dir() / "auth.json"


def cache_path() -> Path:
    return data_dir() / "font_cache.json"


def window_state_path() -> Path:
    return data_dir() / "window.json"


def log_path() -> Path:
    return data_dir() / "qassimz-fonts.log"


def windows_font_dirs() -> list[Path]:
    """System and per-user font folders on Windows (empty elsewhere)."""
    if sys.platform != "win32":
        return []
    dirs: list[Path] = []
    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
    dirs.append(Path(windir) / "Fonts")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    return dirs
