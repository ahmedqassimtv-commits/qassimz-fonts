"""Per-user font installation without administrator rights.

Copies the font into %LOCALAPPDATA%\\Microsoft\\Windows\\Fonts, registers it
under HKCU\\...\\CurrentVersion\\Fonts, then calls gdi32.AddFontResourceW and
broadcasts WM_FONTCHANGE so Premiere / After Effects / Photoshop pick it up
without a restart.
"""
from __future__ import annotations

import ctypes
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .font_scanner import FontRecord, sha256_file

FONTS_REG_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
_HWND_BROADCAST = 0xFFFF
_WM_FONTCHANGE = 0x001D
_REG_SZ = 1

_SLUG_RE = re.compile(r"[^A-Za-z0-9]+")


class PlatformUnsupportedError(RuntimeError):
    """Font installation is a Windows-only feature."""


class InstallError(RuntimeError):
    """Installation failed."""


@dataclass(slots=True)
class InstallResult:
    sha256: str
    installed: bool
    target_path: str
    registry_value: str
    requires_restart: bool = False
    already_present: bool = False
    message: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "sha256": self.sha256,
            "installed": self.installed,
            "target_path": self.target_path,
            "registry_value": self.registry_value,
            "requires_restart": self.requires_restart,
            "already_present": self.already_present,
            "message": self.message,
        }


def is_supported() -> bool:
    return sys.platform == "win32"


def user_font_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise PlatformUnsupportedError("LOCALAPPDATA is not set")
    return Path(local) / "Microsoft" / "Windows" / "Fonts"


def _slug(value: str) -> str:
    cleaned = _SLUG_RE.sub("-", value or "").strip("-")
    return cleaned or "Font"


def target_file_name(family: str, style: str, ext: str, sha256: str) -> str:
    """Deterministic, collision-free file name inside the user font folder."""
    suffix = ext if ext.startswith(".") else f".{ext}"
    return f"QZ-{_slug(family)}-{_slug(style)}-{sha256[:8]}{suffix.lower()}"


def registry_value_name(family: str, style: str, ext: str) -> str:
    kind = "OpenType" if ext.lower() in (".otf", ".ttc") else "TrueType"
    return f"{family} {style} ({kind})"


def _registry_open():
    if not is_supported():
        raise PlatformUnsupportedError("Windows registry is not available on this platform")
    import winreg  # noqa: WPS433 (Windows-only import)
    return winreg


def verify_sha256(path: Path, expected: str) -> None:
    """Fail-closed integrity check before a downloaded font is installed."""
    actual = sha256_file(Path(path))
    if actual.lower() != (expected or "").lower():
        raise InstallError("SHA-256 mismatch: refusing to install a corrupted font")


def _broadcast_font_change() -> None:
    if not is_supported():
        return
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.SendMessageW(_HWND_BROADCAST, _WM_FONTCHANGE, 0, 0)
    except Exception:
        pass


def _register_with_gdi(path: Path) -> bool:
    try:
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        added = gdi32.AddFontResourceW(str(path))
        return bool(added)
    except Exception:
        return False


def _unregister_with_gdi(path: Path) -> None:
    try:
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        gdi32.RemoveFontResourceW(str(path))
    except Exception:
        pass


def installed_font_paths() -> dict[str, str]:
    """Registry view of installed fonts: value name -> file path."""
    winreg = _registry_open()
    entries: dict[str, str] = {}
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, FONTS_REG_KEY) as key:
                index = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, index)
                    except OSError:
                        break
                    entries[name] = str(value)
                    index += 1
        except OSError:
            continue
    return entries


def _signature(family: str, style: str) -> str:
    return f"{family} {style}".strip().casefold()


def installed_signatures() -> set[str]:
    """Families/styles currently registered for the current user or machine."""
    if not is_supported():
        return set()
    try:
        entries = installed_font_paths()
    except Exception:
        return set()
    signatures: set[str] = set()
    for value_name in entries:
        base = value_name.split("(")[0].strip()
        if base:
            signatures.add(base.casefold())
    return signatures


def is_installed(family: str, style: str) -> bool:
    return _signature(family, style) in installed_signatures()


def install_font(record: FontRecord | str, *, family: str | None = None,
                 style: str | None = None, sha256: str | None = None) -> InstallResult:
    """Install one font for the current user (no admin prompt)."""
    if isinstance(record, FontRecord):
        source = Path(record.path)
        family = family or record.family_name
        style = style or record.style_name
        sha256 = sha256 or record.sha256
    else:
        source = Path(record)
    if not is_supported():
        raise PlatformUnsupportedError("Font installation requires Windows")
    if not family:
        raise InstallError("family name is required")
    if not sha256:
        sha256 = sha256_file(source)
    if not source.is_file():
        raise InstallError(f"font file not found: {source.name}")

    verify_sha256(source, sha256)

    ext = source.suffix.lower()
    destination_dir = user_font_dir()
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / target_file_name(family, style or "Regular", ext, sha256)
    value_name = registry_value_name(family, style or "Regular", ext)

    already = destination.exists() and sha256_file(destination) == sha256
    if not already:
        fd, tmp_name = tempfile.mkstemp(prefix=".qzfont-", suffix=ext, dir=str(destination_dir))
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            shutil.copyfile(source, tmp)
            os.replace(tmp, destination)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass

    winreg = _registry_open()
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, FONTS_REG_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, value_name, 0, winreg.REG_SZ, str(destination))

    activated = _register_with_gdi(destination)
    _broadcast_font_change()

    return InstallResult(
        sha256=sha256,
        installed=True,
        target_path=str(destination),
        registry_value=value_name,
        requires_restart=not activated,
        already_present=already,
        message="Font installed" if activated else "Font copied; restart the app to activate it",
    )


def uninstall_font(record: FontRecord | str, *, family: str | None = None,
                   style: str | None = None) -> dict[str, object]:
    """Remove a per-user installed font. System fonts are never touched."""
    if isinstance(record, FontRecord):
        family = family or record.family_name
        style = style or record.style_name
        path = Path(record.path)
    else:
        path = Path(record)
    if not is_supported():
        raise PlatformUnsupportedError("Font uninstall requires Windows")

    fonts_dir = user_font_dir().resolve()
    removed_file = False
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    inside_user_dir = fonts_dir == resolved.parent or fonts_dir in resolved.parents
    if inside_user_dir and resolved.exists():
        _unregister_with_gdi(resolved)
        try:
            resolved.unlink()
            removed_file = True
        except OSError as exc:
            raise InstallError(f"could not delete font file: {exc}") from exc

    winreg = _registry_open()
    removed_values: list[str] = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, FONTS_REG_KEY, 0, winreg.KEY_ALL_ACCESS) as key:
            if family:
                value_name = registry_value_name(family, style or "Regular", path.suffix)
                try:
                    winreg.DeleteValue(key, value_name)
                    removed_values.append(value_name)
                except FileNotFoundError:
                    pass
    except FileNotFoundError:
        pass

    _broadcast_font_change()
    return {"removed_file": removed_file, "removed_registry_values": removed_values}
