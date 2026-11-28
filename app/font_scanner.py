"""Font discovery and metadata extraction.

Reads family/style/weight/language straight out of the font binary with
fontTools, hashes every file with SHA-256 (dedupe + integrity), and knows which
families ship with Windows so the default view stays clean.
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

FONT_EXTENSIONS = (".ttf", ".otf", ".ttc")

# Arabic block plus its presentation forms / supplements.
_ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
                  (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))
_LATIN_RANGES = ((0x0041, 0x005A), (0x0061, 0x007A))

# Families that ship with Windows (and their common aliases). Used by the
# "hide system fonts" filter, which is on by default.
SYSTEM_FONT_FAMILIES = frozenset(name.casefold() for name in (
    "Arial", "Arial Black", "Arial Narrow", "Bahnschrift", "Calibri", "Cambria",
    "Cambria Math", "Candara", "Comic Sans MS", "Consolas", "Constantia", "Corbel",
    "Courier New", "Ebrima", "Franklin Gothic Medium", "Gabriola", "Gadugi",
    "Georgia", "HoloLens MDL2 Assets", "Impact", "Ink Free", "Javanese Text",
    "Leelawadee UI", "Lucida Console", "Lucida Sans Unicode", "Malgun Gothic",
    "Marlett", "Microsoft Himalaya", "Microsoft JhengHei", "Microsoft New Tai Lue",
    "Microsoft PhagsPa", "Microsoft Sans Serif", "Microsoft Tai Le",
    "Microsoft Uighur", "Microsoft YaHei", "MingLiU-ExtB", "Mongolian Baiti",
    "MS Gothic", "MS PGothic", "MS UI Gothic", "MV Boli", "Myanmar Text",
    "Nirmala UI", "Palatino Linotype", "Segoe Fluent Icons", "Segoe MDL2 Assets",
    "Segoe Print", "Segoe Script", "Segoe UI", "Segoe UI Emoji", "Segoe UI Historic",
    "Segoe UI Symbol", "SimSun", "SimSun-ExtB", "Sitka", "Sylfaen", "Symbol",
    "Tahoma", "Times New Roman", "Trebuchet MS", "Verdana", "Webdings",
    "Wingdings", "Yu Gothic", "Yu Mincho", "Aldhabi", "Andalus", "Arabic Typesetting",
    "Arabic Transparent", "Microsoft Uighur", "Sakkal Majalla", "Simplified Arabic",
    "Traditional Arabic", "Urdu Typesetting", "Dubai", "Segoe UI Variable",
))


class FontScanError(RuntimeError):
    pass


@dataclass(slots=True)
class FontRecord:
    sha256: str
    path: str
    file_name: str
    file_ext: str
    file_size_bytes: int
    family_name: str
    style_name: str
    weight_class: int = 400
    is_italic: bool = False
    language_tag: str = "en"
    is_system: bool = False
    face_count: int = 1
    postscript_name: str = ""
    modified_at: float = 0.0
    copyright: str = ""
    manufacturer: str = ""
    designer: str = ""
    license_text: str = ""
    license_url: str = ""
    license_badge: str = "unknown"
    installed: bool = False
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def registry_style(self) -> str:
        return self.style_name or "Regular"


@dataclass(slots=True)
class ScanResult:
    fonts: list[FontRecord] = field(default_factory=list)
    scanned_files: int = 0
    duplicates: int = 0
    failures: int = 0
    duration_ms: int = 0
    scanned_dirs: list[str] = field(default_factory=list)

    @property
    def hidden_system(self) -> int:
        return sum(1 for f in self.fonts if f.is_system)

    def to_dict(self) -> dict[str, Any]:
        return {
            "fonts": [f.to_dict() for f in self.fonts],
            "stats": {
                "scanned_files": self.scanned_files,
                "duplicates": self.duplicates,
                "failures": self.failures,
                "duration_ms": self.duration_ms,
                "total": len(self.fonts),
                "hidden_system": self.hidden_system,
                "scanned_dirs": self.scanned_dirs,
            },
        }


def _normalize(value: str) -> str:
    return " ".join(value.replace("\u0000", "").split()).casefold()


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def default_scan_dirs() -> list[Path]:
    """Scan roots: env override first, then the two Windows font folders."""
    override = os.environ.get("QASSIMZ_FONTS_SCAN_DIRS", "").strip()
    if override:
        return [Path(p).expanduser() for p in override.split(os.pathsep) if p.strip()]
    from .paths import windows_font_dirs
    return windows_font_dirs()


_OFL_RE = re.compile(r"\bsil\s+open\s+font\s+license\b|\bopen\s+font\s+license\b|\bofl\b", re.I)
_FREE_RE = re.compile(r"\bapache\b|\bmit\b", re.I)

LICENSE_LABELS = {
    "ofl": "OFL",
    "free": "Free license",
    "copyrighted": "All rights reserved",
    "unknown": "Unspecified",
}


def classify_license(license_text: str, copyright_text: str = "") -> str:
    """Map the font's license/copyright text to a coarse badge code."""
    license_text = (license_text or "").strip()
    copyright_text = (copyright_text or "").strip()
    haystack = f"{license_text} {copyright_text}"
    if _OFL_RE.search(haystack):
        return "ofl"
    if _FREE_RE.search(haystack):
        return "free"
    if copyright_text or license_text:
        return "copyrighted"
    return "unknown"


def _face_names(font) -> tuple[str, str, str]:
    family = style = postscript = ""
    try:
        name_table = font["name"]
        family = (name_table.getDebugName(16) or name_table.getDebugName(1) or "").strip()
        style = (name_table.getDebugName(17) or name_table.getDebugName(2) or "").strip()
        postscript = (name_table.getDebugName(6) or "").strip()
    except Exception:
        pass
    return family, style, postscript


def _name_string(font, name_id: int, limit: int = 4000) -> str:
    try:
        value = font["name"].getDebugName(name_id) or ""
    except Exception:
        return ""
    return " ".join(str(value).split())[:limit]


def read_license_fields(font) -> dict[str, str]:
    """Rights metadata from the name table (IDs 0, 8, 9, 13, 14)."""
    copyright_text = _name_string(font, 0)
    license_text = _name_string(font, 13, limit=8000)
    license_url = _name_string(font, 14, limit=500)
    fields = {
        "copyright": copyright_text,
        "manufacturer": _name_string(font, 8, limit=300),
        "designer": _name_string(font, 9, limit=300),
        "license_text": license_text,
        "license_url": license_url,
    }
    fields["license_badge"] = classify_license(license_text, copyright_text)
    return fields


def _face_metrics(font) -> tuple[int, bool]:
    weight, italic = 400, False
    try:
        os2 = font["OS/2"]
        weight = int(getattr(os2, "usWeightClass", 400) or 400)
        italic = bool(int(getattr(os2, "fsSelection", 0)) & 0x01)
    except Exception:
        pass
    try:
        head = font["head"]
        italic = italic or bool(int(getattr(head, "macStyle", 0)) & 0x02)
    except Exception:
        pass
    return max(1, min(weight, 1000)), italic


def detect_language(font) -> str:
    """'ar', 'en' or 'both' based on the font's character map."""
    try:
        cmap = font.getBestCmap() or {}
    except Exception:
        return "en"
    keys = cmap.keys()
    has_arabic = any(lo <= cp <= hi for cp in keys for lo, hi in _ARABIC_RANGES)
    has_latin = any(lo <= cp <= hi for cp in keys for lo, hi in _LATIN_RANGES)
    if has_arabic and has_latin:
        return "both"
    if has_arabic:
        return "ar"
    return "en"


def _open_faces(path: Path) -> tuple[list[Any], int]:
    from fontTools.ttLib import TTCollection, TTFont

    if path.suffix.lower() in (".ttc", ".otc"):
        collection = TTCollection(str(path), lazy=True)
        return list(collection.fonts), len(collection.fonts)
    font = TTFont(str(path), lazy=True, recalcBBoxes=False, recalcTimestamp=False)
    return [font], 1


def read_font(path: Path) -> FontRecord:
    """Extract a FontRecord for one font file. Raises FontScanError on bad files."""
    path = Path(path)
    try:
        stat = path.stat()
    except OSError as exc:
        raise FontScanError(f"cannot stat {path.name}: {exc}") from exc
    if not path.is_file():
        raise FontScanError(f"not a file: {path.name}")
    ext = path.suffix.lower()
    if ext not in FONT_EXTENSIONS:
        raise FontScanError(f"unsupported extension: {ext}")

    try:
        faces, face_count = _open_faces(path)
    except Exception as exc:  # fontTools raises many different errors
        raise FontScanError(f"unreadable font {path.name}: {exc}") from exc

    try:
        family, style, postscript = _face_names(faces[0])
        weight, italic = _face_metrics(faces[0])
        language = detect_language(faces[0])
        rights = read_license_fields(faces[0])
    finally:
        for face in faces:
            try:
                face.close()
            except Exception:
                pass

    if not family:
        family = path.stem
    if not style:
        style = "Regular"

    return FontRecord(
        sha256=sha256_file(path),
        path=str(path),
        file_name=path.name,
        file_ext=ext,
        file_size_bytes=int(stat.st_size),
        family_name=family,
        style_name=style,
        weight_class=weight,
        is_italic=italic,
        language_tag=language,
        is_system=_normalize(family) in SYSTEM_FONT_FAMILIES,
        face_count=face_count,
        postscript_name=postscript,
        modified_at=float(stat.st_mtime),
        copyright=rights["copyright"],
        manufacturer=rights["manufacturer"],
        designer=rights["designer"],
        license_text=rights["license_text"],
        license_url=rights["license_url"],
        license_badge=rights["license_badge"],
    )


def _iter_font_files(dirs: Iterable[Path]) -> Iterable[Path]:
    for root in dirs:
        root = Path(root)
        if not root.is_dir():
            continue
        try:
            entries = sorted(root.iterdir(), key=lambda p: p.name.casefold())
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_file() and entry.suffix.lower() in FONT_EXTENSIONS:
                    yield entry
            except OSError:
                continue


CACHE_SCHEMA = 2  # bump when FontRecord gains fields, so stale caches never drop them


class FontCache:
    """Metadata cache keyed by schema+path+mtime+size, so rescans stay instant."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else None
        self._entries: dict[str, dict[str, Any]] = {}
        if self.path:
            from .atomic import read_json
            data = read_json(self.path, {}) or {}
            if isinstance(data, dict):
                self._entries = {k: v for k, v in data.items() if isinstance(v, dict)}

    @staticmethod
    def _key(path: Path, stat: os.stat_result) -> str:
        return f"v{CACHE_SCHEMA}|{path}|{int(stat.st_mtime)}|{stat.st_size}"

    def get(self, path: Path, stat: os.stat_result) -> FontRecord | None:
        raw = self._entries.get(self._key(path, stat))
        if not raw:
            return None
        try:
            return FontRecord(**raw)
        except TypeError:
            return None

    def put(self, path: Path, stat: os.stat_result, record: FontRecord) -> None:
        payload = record.to_dict()
        payload.pop("installed", None)
        self._entries[self._key(path, stat)] = payload

    def save(self) -> None:
        if not self.path:
            return
        from .atomic import atomic_write_json
        try:
            atomic_write_json(self.path, self._entries, mode=0o600)
        except OSError:
            pass


def scan_fonts(
    dirs: Sequence[Path] | None = None,
    *,
    include_system: bool = False,
    cache: FontCache | None = None,
    limit: int | None = None,
) -> ScanResult:
    """Scan font folders, dedupe by SHA-256 and sort by family then weight."""
    started = time.perf_counter()
    roots = [Path(p) for p in (dirs if dirs is not None else default_scan_dirs())]
    result = ScanResult(scanned_dirs=[str(p) for p in roots])
    seen: dict[str, FontRecord] = {}

    for path in _iter_font_files(roots):
        if limit is not None and result.scanned_files >= limit:
            break
        result.scanned_files += 1
        try:
            stat = path.stat()
        except OSError:
            result.failures += 1
            continue
        record = cache.get(path, stat) if cache else None
        if record is None:
            try:
                record = read_font(path)
            except FontScanError:
                result.failures += 1
                continue
            if cache:
                cache.put(path, stat, record)
        if not include_system and record.is_system:
            continue
        if record.sha256 in seen:
            result.duplicates += 1
            continue
        seen[record.sha256] = record

    result.fonts = sorted(seen.values(),
                          key=lambda f: (_normalize(f.family_name), f.weight_class, f.style_name))
    result.duration_ms = int((time.perf_counter() - started) * 1000)
    if cache:
        cache.save()
    return result
