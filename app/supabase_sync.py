"""QASSIMZ account client for FONTs: Supabase auth over plain HTTPS.

Only the standard library is used - the app ships without a Supabase SDK. The
public anon key is what the desktop client sends; the service_role key is never
used here and must never be shipped.

Every call is fail-closed: a network or protocol problem surfaces as a
CloudError with a short machine code the UI can translate, never as a traceback.
"""
from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .auth_store import AuthStore

LOGGER = logging.getLogger("qassimz.fonts.cloud")
TIMEOUT_S = 20
REFRESH_MARGIN_S = 60

FRIENDLY = {
    "invalid_credentials": "invalid_credentials",
    "invalid_grant": "invalid_credentials",
    "email_not_confirmed": "email_not_confirmed",
    "user_already_exists": "user_exists",
    "email_exists": "user_exists",
    "weak_password": "weak_password",
    "over_email_send_rate_limit": "rate_limited",
    "over_request_rate_limit": "rate_limited",
    "validation_failed": "invalid_input",
    "signup_disabled": "signup_disabled",
}


class CloudError(Exception):
    """A cloud operation failed in a way the UI can explain."""

    def __init__(self, code: str, message: str = "", status: int = 0) -> None:
        super().__init__(message or code)
        self.code = code
        self.message = message or code
        self.status = status

    def to_dict(self) -> dict[str, Any]:
        return {"error": self.code, "message": self.message, "status": self.status}


def normalize_url(raw: str) -> str:
    """Accept 'abc.supabase.co', 'https://abc.supabase.co/' and return the base."""
    value = (raw or "").strip().rstrip("/")
    if not value:
        raise CloudError("not_configured", "Cloud project URL is empty")
    if "://" not in value:
        value = "https://" + value
    parts = urllib.parse.urlsplit(value)
    if not parts.hostname or parts.scheme not in {"http", "https"}:
        raise CloudError("bad_config", "Cloud project URL must be an https address")
    host = parts.hostname.lower()
    loopback = host in {"localhost", "127.0.0.1", "::1"}
    if parts.scheme == "http" and not loopback:
        raise CloudError("bad_config", "Cloud project URL must be an https address")
    # plain http is only tolerated for a loopback stub, which the tests use
    scheme = "http" if parts.scheme == "http" and loopback else "https"
    return f"{scheme}://{parts.netloc}{parts.path}".rstrip("/")


class SupabaseAuth:
    """Email/password sessions against a Supabase project."""

    def __init__(self, url: str, anon_key: str, store: AuthStore | None = None) -> None:
        self.base = normalize_url(url)
        self.anon_key = (anon_key or "").strip()
        if not self.anon_key:
            raise CloudError("not_configured", "Cloud key is empty")
        # Supabase is retiring the legacy anon JWT in favour of sb_publishable_*.
        # Both are public client keys; the publishable form is also sent as the
        # bearer token, which is what the new key model expects.
        self.publishable = self.anon_key.startswith("sb_publishable_")
        self.store = store or AuthStore()

    # ---------- transport ----------
    def _request(
        self,
        path: str,
        *,
        method: str = "GET",
        body: dict[str, Any] | None = None,
        bearer: str | None = None,
        raw: bool = False,
    ) -> Any:
        url = f"{self.base}{path}"
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "apikey": self.anon_key,
            "Accept": "application/json",
            "User-Agent": "QASSIMZ-FONTs/0.1",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        elif self.publishable:
            headers["Authorization"] = f"Bearer {self.anon_key}"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                payload = response.read()
                if raw:
                    return payload
                return json.loads(payload.decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            detail = b""
            try:
                detail = exc.read()
            except Exception:  # pragma: no cover - body already consumed
                pass
            raise self._error_from(exc.code, detail) from None
        except urllib.error.URLError as exc:
            raise CloudError("network", f"Cannot reach the cloud project: {exc.reason}") from None
        except TimeoutError:
            raise CloudError("network", "The cloud project did not answer in time") from None
        except ValueError:
            raise CloudError("bad_response", "The cloud project returned an unreadable answer") from None

    @staticmethod
    def _error_from(status: int, detail: bytes) -> CloudError:
        code = ""
        message = ""
        try:
            parsed = json.loads(detail.decode("utf-8") or "{}")
            if isinstance(parsed, dict):
                code = str(parsed.get("error_code") or parsed.get("error") or parsed.get("code") or "")
                message = str(parsed.get("msg") or parsed.get("message") or parsed.get("error_description") or "")
        except Exception:
            message = detail.decode("utf-8", "replace")[:200]
        friendly = FRIENDLY.get(code) or ("rate_limited" if status == 429 else "cloud_error")
        if status >= 500:
            friendly = "cloud_unavailable"
        return CloudError(friendly, message or f"Cloud request failed ({status})", status)

    # ---------- session ----------
    def _save(self, session: dict[str, Any]) -> dict[str, Any]:
        access = str(session.get("access_token") or "")
        refresh = str(session.get("refresh_token") or "")
        if not access or not refresh:
            raise CloudError("bad_response", "The cloud project returned no session")
        user = session.get("user") if isinstance(session.get("user"), dict) else {}
        expires_in = int(session.get("expires_in") or 3600)
        meta = {
            "email": str((user or {}).get("email") or ""),
            "user_id": str((user or {}).get("id") or ""),
            "expires_at": int(time.time()) + max(60, expires_in),
        }
        self.store.save_session(
            {"access_token": access, "refresh_token": refresh},
            meta=meta,
        )
        return self.status()

    def sign_up(self, email: str, password: str) -> dict[str, Any]:
        payload = self._request(
            "/auth/v1/signup",
            method="POST",
            body={"email": (email or "").strip(), "password": password or ""},
        )
        if isinstance(payload, dict) and payload.get("access_token"):
            return self._save(payload)
        # email confirmation is switched on: the account exists, no session yet
        return {
            "signed_in": False,
            "needs_confirmation": True,
            "email": (email or "").strip(),
            "persistent": self.store.persistent,
        }

    def sign_in(self, email: str, password: str) -> dict[str, Any]:
        payload = self._request(
            "/auth/v1/token?grant_type=password",
            method="POST",
            body={"email": (email or "").strip(), "password": password or ""},
        )
        if not isinstance(payload, dict):
            raise CloudError("bad_response", "The cloud project returned no session")
        return self._save(payload)

    def refresh(self) -> dict[str, Any] | None:
        session = self.store.load_session() or {}
        token = session.get("refresh_token")
        if not token:
            return None
        try:
            payload = self._request(
                "/auth/v1/token?grant_type=refresh_token",
                method="POST",
                body={"refresh_token": token},
            )
        except CloudError as exc:
            if exc.code in {"invalid_credentials", "cloud_error"}:
                self.store.clear()
                return None
            raise
        if not isinstance(payload, dict):
            return None
        return self._save(payload)

    def sign_out(self) -> dict[str, Any]:
        session = self.store.load_session() or {}
        token = session.get("access_token")
        if token:
            try:
                self._request("/auth/v1/logout", method="POST", body={}, bearer=token)
            except CloudError:
                pass  # local sign-out always wins
        self.store.clear()
        return self.status()

    def access_token(self) -> str | None:
        session = self.store.load_session() or {}
        if not session.get("access_token"):
            return None
        expires_at = int(session.get("expires_at") or 0)
        if expires_at and time.time() > expires_at - REFRESH_MARGIN_S:
            refreshed = self.refresh()
            if refreshed is None:
                return None
            session = self.store.load_session() or {}
        return session.get("access_token")

    def status(self) -> dict[str, Any]:
        session = self.store.load_session() or {}
        return {
            "signed_in": bool(session.get("access_token")),
            "email": session.get("email") or "",
            "user_id": session.get("user_id") or "",
            "persistent": self.store.persistent,
            "expires_at": session.get("expires_at") or 0,
            "saved_at": session.get("saved_at") or 0,
        }
