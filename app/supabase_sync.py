"""QASSIMZ account client for FONTs: Supabase auth over plain HTTPS.

Only the standard library is used - the app ships without a Supabase SDK. The
public anon key is what the desktop client sends; the service_role key is never
used here and must never be shipped.

Every call is fail-closed: a network or protocol problem surfaces as a
CloudError with a short machine code the UI can translate, never as a traceback.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from pathlib import Path

from .auth_store import AuthStore

LOGGER = logging.getLogger("qassimz.fonts.cloud")
TIMEOUT_S = 20
REFRESH_MARGIN_S = 60
_SHA_RE = re.compile(r"^[a-f0-9]{64}$")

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
        raw_body: bytes | None = None,
        bearer: str | None = None,
        raw: bool = False,
        headers_extra: dict[str, str] | None = None,
    ) -> Any:
        url = f"{self.base}{path}"
        data = raw_body if raw_body is not None else (
            None if body is None else json.dumps(body).encode("utf-8"))
        headers = {
            "apikey": self.anon_key,
            "Accept": "application/json",
            "User-Agent": "QASSIMZ-FONTs/0.1",
        }
        if data is not None and raw_body is None:
            headers["Content-Type"] = "application/json"
        if headers_extra:
            headers.update(headers_extra)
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
            err = self._error_from(exc.code, detail)
            # Log the failure (code + path + status only — never headers or
            # bodies, so no token or key can reach the log; the redaction
            # filter in logging_setup.py stays as a second line of defence).
            LOGGER.warning("cloud request failed: %s %s -> %s", method, path, err.code)
            raise err from None
        except urllib.error.URLError as exc:
            LOGGER.warning("cloud request failed: %s %s -> network", method, path)
            raise CloudError("network", f"Cannot reach the cloud project: {exc.reason}") from None
        except TimeoutError:
            LOGGER.warning("cloud request failed: %s %s -> network", method, path)
            raise CloudError("network", "The cloud project did not answer in time") from None
        except ValueError:
            LOGGER.warning("cloud request failed: %s %s -> bad_response", method, path)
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


class SupabaseCloud(SupabaseAuth):
    """Font files and their metadata for the signed-in account."""

    BUCKET = "user-fonts"

    def _token(self) -> tuple[str, str]:
        token = self.access_token()
        if not token:
            raise CloudError("not_signed_in", "Sign in to sync your fonts")
        user_id = (self.store.load_session() or {}).get("user_id") or ""
        if not user_id:
            raise CloudError("not_signed_in", "The session has no account id, sign in again")
        return token, user_id

    def _object_path(self, user_id: str, sha256: str, suffix: str) -> str:
        return f"{self.BUCKET}/{user_id}/{sha256}{suffix}"

    def upload(self, record: Any) -> bool:
        """Upload one font file and its metadata row."""
        token, user_id = self._token()
        sha = str(record.sha256)
        suffix = (getattr(record, "file_ext", "") or Path(record.path).suffix or ".ttf").lower()
        if not suffix.startswith("."):
            suffix = "." + suffix
        path = self._object_path(user_id, sha, suffix)
        payload = Path(record.path).read_bytes()
        if len(payload) > 32 * 1024 * 1024:
            raise CloudError("too_large", "That font file is larger than 32 MB")
        self._request(
            f"/storage/v1/object/{path}",
            method="POST",
            raw_body=payload,
            bearer=token,
            headers_extra={
                "Content-Type": "font/ttf" if suffix == ".ttf" else "application/octet-stream",
                "x-upsert": "true",
            },
            raw=True,
        )
        row = {
            "user_id": user_id,
            "sha256": sha,
            "family": record.family_name,
            "style": record.style_name,
            "file_name": getattr(record, "file_name", "") or Path(record.path).name,
            "size_bytes": int(getattr(record, "file_size_bytes", 0) or len(payload)),
            "language_tag": record.language_tag,
            "license": getattr(record, "license_badge", "") or "",
            "storage_path": f"{user_id}/{sha}{suffix}",
        }
        self._request(
            "/rest/v1/fonts?on_conflict=user_id,sha256",
            method="POST",
            body=row,
            bearer=token,
            headers_extra={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )
        return True

    def list_fonts(self) -> list[dict[str, Any]]:
        token, _user_id = self._token()
        rows = self._request(
            "/rest/v1/fonts?select=sha256,family,style,file_name,size_bytes,language_tag,"
            "license,storage_path,created_at&order=created_at.desc",
            bearer=token,
        )
        if not isinstance(rows, list):
            return []
        return [row for row in rows if isinstance(row, dict) and str(row.get("sha256", ""))]

    def fetch(self, row: dict[str, Any]) -> bytes:
        """Fetch one cloud font into memory, verified. Nothing touches the disk."""
        token, user_id = self._token()
        sha = str(row.get("sha256", "")).lower()
        stored = str(row.get("storage_path") or "")
        if not _SHA_RE.match(sha):
            raise CloudError("bad_response", "The cloud row has no valid checksum")
        if not stored.startswith(f"{user_id}/"):
            raise CloudError("bad_response", "The cloud row points outside the account")
        payload = self._request(f"/storage/v1/object/{self.BUCKET}/{stored}", bearer=token, raw=True)
        if hashlib.sha256(payload).hexdigest() != sha:
            raise CloudError("checksum_mismatch", "The downloaded file does not match its checksum")
        return payload

    def download(self, row: dict[str, Any], dest_dir: Path) -> Path:
        """Fetch one cloud font, verify its SHA-256, and write it under dest_dir."""
        payload = self.fetch(row)
        sha = str(row.get("sha256", "")).lower()
        stored = str(row.get("storage_path") or "")
        dest_dir.mkdir(parents=True, exist_ok=True)
        suffix = Path(stored).suffix or ".ttf"
        dest = dest_dir / f"{sha}{suffix}"
        tmp = dest.with_suffix(dest.suffix + ".part")
        tmp.write_bytes(payload)
        os.replace(tmp, dest)
        return dest

    def delete(self, sha256: str, storage_path: str) -> None:
        token, user_id = self._token()
        sha = str(sha256).lower()
        stored = str(storage_path or "")
        if stored.startswith(f"{user_id}/"):
            try:
                self._request(f"/storage/v1/object/{self.BUCKET}/{stored}", method="DELETE",
                              bearer=token, raw=True)
            except CloudError:
                pass  # the row is the source of truth; a missing object is fine
        self._request(f"/rest/v1/fonts?sha256=eq.{sha}", method="DELETE", bearer=token, raw=True)
