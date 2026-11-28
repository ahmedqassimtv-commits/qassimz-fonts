"""Shared test fixtures: real font files from the host."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/tahoma.ttf",
]


def available_fonts() -> list[Path]:
    found: list[Path] = []
    for candidate in CANDIDATES:
        path = Path(candidate)
        if path.is_file():
            found.append(path)
    return found


def make_font_dir() -> tuple[Path, list[Path]]:
    """Temp folder holding copies of the sample fonts (empty if none exist)."""
    tmp = Path(tempfile.mkdtemp(prefix="qz-fonts-"))
    copies: list[Path] = []
    for src in available_fonts()[:3]:
        dest = tmp / src.name
        shutil.copyfile(src, dest)
        copies.append(dest)
    return tmp, copies
