"""Persisted user settings (atomic writes, validated on load)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .atomic import atomic_write_json, read_json
from .paths import config_path

THEMES = ("dark", "light", "system")
LANGUAGES = ("ar", "en")
TABS = ("cloud", "local", "collections")

# The QASSIMZ cloud project ships with the app: users sign in and get their own
# private space, they never see or type a project URL or key. Both values below
# are public client credentials (a publishable key), safe to embed and to share.
DEFAULT_CLOUD_URL = "https://zlxudjxdufbfnhdjxlod.supabase.co"
DEFAULT_CLOUD_KEY = "sb_publishable_almFyE_wbY9Rx70xklrpxw_ZYHxYBvH"

DEFAULT_SPECIMEN_AR = "الخط الجميل يروي الحكاية قبل أن تُقرأ"
DEFAULT_SPECIMEN_EN = "The quick brown fox jumps over the lazy dog"


@dataclass
class Settings:
    theme: str = "dark"
    language: str = "ar"
    specimen_ar: str = DEFAULT_SPECIMEN_AR
    specimen_en: str = DEFAULT_SPECIMEN_EN
    specimen_size: int = 34
    show_system_fonts: bool = False
    font_dirs: list[str] = field(default_factory=list)
    last_tab: str = "local"
    cloud_url: str = DEFAULT_CLOUD_URL
    cloud_anon_key: str = DEFAULT_CLOUD_KEY
    window: dict[str, Any] = field(default_factory=dict)

    def sanitized(self) -> "Settings":
        theme = self.theme if self.theme in THEMES else "dark"
        language = self.language if self.language in LANGUAGES else "ar"
        size = max(16, min(int(self.specimen_size or 34), 72))
        tab = self.last_tab if self.last_tab in TABS else "local"
        dirs = [str(Path(d)) for d in (self.font_dirs or []) if str(d).strip()][:8]
        window = self.window if isinstance(self.window, dict) else {}
        return Settings(
            theme=theme,
            language=language,
            specimen_ar=(self.specimen_ar or DEFAULT_SPECIMEN_AR)[:280],
            specimen_en=(self.specimen_en or DEFAULT_SPECIMEN_EN)[:280],
            specimen_size=size,
            show_system_fonts=bool(self.show_system_fonts),
            font_dirs=dirs,
            last_tab=tab,
            cloud_url=(self.cloud_url or DEFAULT_CLOUD_URL).strip()[:200],
            cloud_anon_key=(self.cloud_anon_key or DEFAULT_CLOUD_KEY).strip()[:400],
            window=window,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self.sanitized())


def load_settings(path: Path | None = None) -> Settings:
    raw = read_json(path or config_path(), {}) or {}
    if not isinstance(raw, dict):
        raw = {}
    known = {f: raw[f] for f in Settings.__dataclass_fields__ if f in raw}
    try:
        return Settings(**known).sanitized()
    except (TypeError, ValueError):
        return Settings()


def save_settings(settings: Settings, path: Path | None = None) -> Settings:
    clean = settings.sanitized()
    atomic_write_json(path or config_path(), clean.to_dict(), mode=0o600)
    return clean


def merge_settings(current: Settings, patch: dict[str, Any]) -> Settings:
    if not isinstance(patch, dict):
        return current
    data = current.to_dict()
    for key, value in patch.items():
        if key in data:
            data[key] = value
    return Settings(**data).sanitized()
