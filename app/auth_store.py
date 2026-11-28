"""Supabase session storage: tokens are sealed with Windows DPAPI.

Nothing sensitive is ever written in plaintext. On a platform without DPAPI the
store degrades to an in-memory session and refuses to persist (fail-closed).
"""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from . import dpapi
from .atomic import atomic_write_json, read_json
from .paths import auth_path

_SENSITIVE_FIELDS = ("access_token", "refresh_token", "provider_token", "provider_refresh_token")


class AuthStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else auth_path()
        self._lock = threading.RLock()
        self._memory: dict[str, Any] | None = None

    @property
    def persistent(self) -> bool:
        return dpapi.is_available()

    def save_session(self, session: dict[str, Any]) -> None:
        if not isinstance(session, dict):
            raise ValueError("session must be a dict")
        payload = {k: v for k, v in session.items() if k in _SENSITIVE_FIELDS and isinstance(v, str)}
        payload["saved_at"] = int(time.time())
        with self._lock:
            self._memory = dict(payload)
            if not self.persistent:
                return  # memory-only on non-Windows; never plaintext on disk
            sealed = {key: dpapi.protect_b64(value) for key, value in payload.items() if isinstance(value, str)}
            atomic_write_json(self.path, {"v": 1, "sealed": sealed, "saved_at": payload["saved_at"]},
                              mode=0o600)

    def load_session(self) -> dict[str, Any] | None:
        with self._lock:
            if self._memory is not None:
                return dict(self._memory)
            raw = read_json(self.path, None)
            if not isinstance(raw, dict) or not isinstance(raw.get("sealed"), dict):
                return None
            if not self.persistent:
                return None
            session: dict[str, Any] = {}
            for key, value in raw["sealed"].items():
                if key not in _SENSITIVE_FIELDS or not isinstance(value, str):
                    continue
                try:
                    session[key] = dpapi.unprotect_b64(value)
                except dpapi.DpapiError:
                    continue
            if not session:
                return None
            self._memory = session
            return dict(session)

    def clear(self) -> None:
        with self._lock:
            self._memory = None
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                pass

    def status(self) -> dict[str, Any]:
        session = self.load_session() or {}
        return {
            "signed_in": bool(session.get("access_token")),
            "persistent": self.persistent,
            "saved_at": session.get("saved_at"),
        }
