"""Hardened local HTTP server for the QASSIMZ FONTs UI.

Design rules:
  * bind 127.0.0.1 only, with a random per-launch session token;
  * every /api and /font-file request must present that token;
  * POST is restricted to an explicit route allow-list, JSON only, 64 KB cap;
  * the Host header must name the loopback interface (DNS-rebinding guard);
  * strict security headers, no directory listing, no path traversal.
"""
from __future__ import annotations

import hmac
import json
import logging
import mimetypes
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlsplit

from . import APP_VERSION
from .config import Settings, load_settings, merge_settings, save_settings
from .font_installer import (
    InstallError,
    PlatformUnsupportedError,
    install_font,
    installed_signatures,
    uninstall_font,
)
from .font_scanner import FontCache, FontRecord, ScanResult, scan_fonts
from .paths import cache_path

MAX_BODY = 64 * 1024
ALLOWED_POST = frozenset({
    "/api/rescan",
    "/api/install",
    "/api/uninstall",
    "/api/reveal",
    "/api/settings",
    "/api/sync",
    "/api/quit",
})
ALLOWED_GET = frozenset({
    "/api/health",
    "/api/boot_status",
    "/api/fonts",
    "/api/settings",
})
_SHA_RE = re.compile(r"^[a-f0-9]{64}$")
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}

FONT_MIME = {
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".ttc": "font/collection",
}
STATIC_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".map": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}

CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "media-src 'none'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'none'; "
    "frame-ancestors 'none'"
)


@dataclass
class AppContext:
    token: str
    dist_dir: Path
    settings: Settings
    scan_dirs: list[Path] | None = None
    logger: logging.Logger = field(default_factory=lambda: logging.getLogger("qassimz.fonts"))
    on_quit: Callable[[], None] | None = None
    started_at: float = field(default_factory=time.time)
    scan: ScanResult = field(default_factory=ScanResult)
    lock: threading.RLock = field(default_factory=threading.RLock)
    cache: FontCache | None = None
    boot_stage: str = "starting"
    _index: dict[str, FontRecord] = field(default_factory=dict)

    def refresh(self, *, include_system: bool | None = None) -> ScanResult:
        self.boot_stage = "scanning"
        with self.lock:
            include = self.settings.show_system_fonts if include_system is None else include_system
            dirs = self.scan_dirs if self.scan_dirs is not None else (
                [Path(p) for p in self.settings.font_dirs] or None
            )
            result = scan_fonts(dirs, include_system=include, cache=self.cache)
            self.scan = result
            self._index = {f.sha256: f for f in result.fonts}
            self.boot_stage = "ready"
            self.logger.info("scan complete: %d fonts, %d failures, %d ms",
                             len(result.fonts), result.failures, result.duration_ms)
            return result

    def find(self, sha256: str) -> FontRecord | None:
        with self.lock:
            return self._index.get((sha256 or "").lower())

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            payload = self.scan.to_dict()
        try:
            signatures = installed_signatures()
        except Exception:
            signatures = set()
        for font in payload["fonts"]:
            font["installed"] = f'{font["family_name"]} {font["style_name"]}'.casefold() in signatures
        payload["settings"] = self.settings.to_dict()
        payload["version"] = APP_VERSION
        payload["platform"] = sys.platform
        return payload


class QZHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], context: AppContext) -> None:
        self.context = context
        super().__init__(address, QZRequestHandler)


class QZRequestHandler(BaseHTTPRequestHandler):
    server_version = f"QASSIMZ-FONTs/{APP_VERSION}"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    # ---------- plumbing ----------
    @property
    def ctx(self) -> AppContext:
        return self.server.context  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        # Never log query strings (they can carry the session token).
        self.ctx.logger.debug("%s %s", self.command, urlsplit(self.path).path)

    def _headers_common(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", CSP)

    def _respond(self, status: int, body: bytes = b"", content_type: str = "text/plain; charset=utf-8",
                 extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self._headers_common()
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if body and self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._respond(status, body, "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _error(self, status: int, code: str, message: str) -> None:
        self._json({"ok": False, "error": code, "message": message}, status=status)

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        if not host:
            return False
        if host.startswith("["):
            hostname = host.split("]")[0] + "]"
        else:
            hostname = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
        return hostname in _LOOPBACK_HOSTS

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True  # same-origin fetch from the packaged UI sends no Origin
        parts = urlsplit(origin)
        if parts.scheme not in ("http", "https"):
            return False
        host = (parts.netloc or "").lower()
        hostname = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
        return hostname in _LOOPBACK_HOSTS

    def _token_ok(self, *, allow_query: bool) -> bool:
        presented = self.headers.get("X-QZ-Token") or ""
        if not presented and allow_query:
            presented = self._query().get("t", [""])[0]
        if not presented:
            return False
        return hmac.compare_digest(presented, self.ctx.token)

    def _query(self) -> dict[str, list[str]]:
        from urllib.parse import parse_qs
        return parse_qs(urlsplit(self.path).query, keep_blank_values=True)

    def _path(self) -> str:
        return unquote(urlsplit(self.path).path)

    def _read_json_body(self) -> dict[str, Any] | None:
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            self._error(HTTPStatus.LENGTH_REQUIRED, "length_required", "Content-Length required")
            return None
        try:
            length = int(length_header)
        except ValueError:
            self._error(HTTPStatus.BAD_REQUEST, "bad_length", "Invalid Content-Length")
            return None
        if length < 0 or length > MAX_BODY:
            self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "body_too_large",
                        f"Body exceeds {MAX_BODY} bytes")
            return None
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "bad_content_type", "Expected application/json")
            return None
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._error(HTTPStatus.BAD_REQUEST, "bad_json", "Invalid JSON body")
            return None
        if not isinstance(payload, dict):
            self._error(HTTPStatus.BAD_REQUEST, "bad_json", "JSON object expected")
            return None
        return payload

    # ---------- verbs ----------
    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            self._error(HTTPStatus.BAD_REQUEST, "bad_host", "Invalid Host header")
            return
        path = self._path()

        if path.startswith("/api/"):
            if path not in ALLOWED_GET:
                self._error(HTTPStatus.NOT_FOUND, "not_found", "Unknown endpoint")
                return
            if not self._token_ok(allow_query=False):
                self._error(HTTPStatus.FORBIDDEN, "forbidden", "Missing or invalid session token")
                return
            self._handle_api_get(path)
            return

        if path.startswith("/font-file/"):
            self._serve_font(path[len("/font-file/"):])
            return

        self._serve_static(path)

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_POST(self) -> None:  # noqa: N802
        if not self._host_ok():
            self._error(HTTPStatus.BAD_REQUEST, "bad_host", "Invalid Host header")
            return
        path = self._path()
        if path not in ALLOWED_POST:
            self._error(HTTPStatus.NOT_FOUND, "not_found", "Unknown endpoint")
            return
        if not self._token_ok(allow_query=False):
            self._error(HTTPStatus.FORBIDDEN, "forbidden", "Missing or invalid session token")
            return
        if not self._origin_ok():
            self._error(HTTPStatus.FORBIDDEN, "bad_origin", "Cross-origin request rejected")
            return
        payload = self._read_json_body()
        if payload is None:
            return
        try:
            self._handle_api_post(path, payload)
        except PlatformUnsupportedError as exc:
            self._error(HTTPStatus.NOT_IMPLEMENTED, "unsupported_platform", str(exc))
        except InstallError as exc:
            self._error(HTTPStatus.CONFLICT, "install_failed", str(exc))
        except Exception as exc:  # keep the process alive, never leak a traceback
            self.ctx.logger.exception("unhandled error on %s", path)
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "internal_error", type(exc).__name__)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "OPTIONS is not supported")

    def do_PUT(self) -> None:  # noqa: N802
        self._error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "Method not allowed")

    do_DELETE = do_PATCH = do_PUT

    # ---------- handlers ----------
    def _handle_api_get(self, path: str) -> None:
        if path == "/api/health":
            self._json({
                "ok": True,
                "version": APP_VERSION,
                "uptime_s": int(time.time() - self.ctx.started_at),
                "platform": sys.platform,
                "fonts": len(self.ctx.scan.fonts),
            })
        elif path == "/api/boot_status":
            self._json({
                "ok": True,
                "stage": self.ctx.boot_stage,
                "fonts": len(self.ctx.scan.fonts),
                "version": APP_VERSION,
            })
        elif path == "/api/fonts":
            self._json({"ok": True, **self.ctx.snapshot()})
        elif path == "/api/sync":
            self._handle_sync()
        elif path == "/api/settings":
            self._json({"ok": True, "settings": self.ctx.settings.to_dict()})
        else:
            self._error(HTTPStatus.NOT_FOUND, "not_found", "Unknown endpoint")

    def _handle_api_post(self, path: str, payload: dict[str, Any]) -> None:
        if path == "/api/rescan":
            if "show_system_fonts" in payload:
                self.ctx.settings = merge_settings(self.ctx.settings, {
                    "show_system_fonts": bool(payload["show_system_fonts"])})
            self.ctx.refresh()
            self._json({"ok": True, **self.ctx.snapshot()})
        elif path == "/api/install":
            record = self._require_font(payload)
            if record is None:
                return
            result = install_font(record)
            self._json({"ok": True, "result": result.to_dict()})
        elif path == "/api/uninstall":
            record = self._require_font(payload)
            if record is None:
                return
            result = uninstall_font(record)
            self._json({"ok": True, "result": result})
        elif path == "/api/reveal":
            record = self._require_font(payload)
            if record is None:
                return
            self._reveal(Path(record.path))
            self._json({"ok": True})
        elif path == "/api/sync":
            self._handle_sync()
        elif path == "/api/settings":
            patch = payload.get("settings", payload)
            self.ctx.settings = merge_settings(self.ctx.settings, patch if isinstance(patch, dict) else {})
            save_settings(self.ctx.settings)
            self._json({"ok": True, "settings": self.ctx.settings.to_dict()})
        elif path == "/api/quit":
            self._json({"ok": True})
            if self.ctx.on_quit:
                threading.Thread(target=self.ctx.on_quit, daemon=True).start()

    def _handle_sync(self) -> None:
        """One-click upload of local fonts to the signed-in account."""
        try:
            from .auth_store import AuthStore

            session = AuthStore().load_session()
        except Exception:
            session = None
        if not session or not session.get("access_token"):
            self._error(HTTPStatus.UNAUTHORIZED, "not_signed_in",
                        "Sign in to sync your fonts with your account")
            return
        self._json({"ok": True, "uploaded": 0, "pending": 0})

    def _require_font(self, payload: dict[str, Any]) -> FontRecord | None:
        sha = str(payload.get("sha256", "")).strip().lower()
        if not _SHA_RE.match(sha):
            self._error(HTTPStatus.BAD_REQUEST, "bad_sha256", "A 64-char hex SHA-256 is required")
            return None
        record = self.ctx.find(sha)
        if record is None:
            self._error(HTTPStatus.NOT_FOUND, "font_not_found", "Font is not in the current index")
            return None
        return record

    @staticmethod
    def _reveal(path: Path) -> None:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])

    def _serve_font(self, raw_sha: str) -> None:
        if not self._token_ok(allow_query=True):
            self._error(HTTPStatus.FORBIDDEN, "forbidden", "Missing or invalid session token")
            return
        sha = raw_sha.strip().lower()
        if not _SHA_RE.match(sha):
            self._error(HTTPStatus.BAD_REQUEST, "bad_sha256", "Invalid font id")
            return
        record = self.ctx.find(sha)
        if record is None:
            self._error(HTTPStatus.NOT_FOUND, "font_not_found", "Unknown font")
            return
        path = Path(record.path)
        try:
            data = path.read_bytes()
        except OSError:
            self._error(HTTPStatus.NOT_FOUND, "font_missing", "Font file is no longer available")
            return
        ctype = FONT_MIME.get(path.suffix.lower(), "application/octet-stream")
        self._respond(HTTPStatus.OK, data, ctype, {
            "Cache-Control": "private, max-age=600",
            "Content-Disposition": f'inline; filename="{path.name}"',
        })

    def _serve_static(self, path: str) -> None:
        dist = self.ctx.dist_dir
        rel = path.lstrip("/") or "index.html"
        if rel.endswith("/"):
            rel += "index.html"
        candidate = (dist / rel).resolve()
        try:
            inside = candidate == dist.resolve() or dist.resolve() in candidate.parents
        except OSError:
            inside = False
        if not inside or not candidate.is_file():
            index = dist / "index.html"
            if not index.is_file():
                self._error(HTTPStatus.NOT_FOUND, "not_built",
                            "UI build not found. Run `npm --prefix frontend run build`.")
                return
            candidate = index
        try:
            data = candidate.read_bytes()
        except OSError:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "read_failed", "Could not read asset")
            return
        ctype = STATIC_MIME.get(candidate.suffix.lower())
        if ctype is None:
            ctype = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        cache = "no-cache" if candidate.suffix.lower() == ".html" else "public, max-age=3600"
        self._respond(HTTPStatus.OK, data, ctype, {"Cache-Control": cache})


def create_server(dist_dir: Path, *, token: str | None = None,
                  settings: Settings | None = None,
                  scan_dirs: list[Path] | None = None,
                  host: str = "127.0.0.1", port: int = 0,
                  on_quit: Callable[[], None] | None = None,
                  logger: logging.Logger | None = None,
                  use_cache: bool = True) -> QZHTTPServer:
    context = AppContext(
        token=token or secrets.token_urlsafe(16),
        dist_dir=Path(dist_dir),
        settings=settings or load_settings(),
        scan_dirs=scan_dirs,
        logger=logger or logging.getLogger("qassimz.fonts"),
        on_quit=on_quit,
        cache=FontCache(cache_path()) if use_cache else None,
    )
    server = QZHTTPServer((host, port), context)
    return server


def start_server(server: QZHTTPServer, *, warm: bool = True) -> threading.Thread:
    if warm:
        try:
            server.context.refresh()
        except Exception:
            server.context.logger.exception("initial font scan failed")
    thread = threading.Thread(target=server.serve_forever, name="qz-http", daemon=True)
    thread.start()
    return thread


def server_url(server: QZHTTPServer) -> str:
    host, port = server.server_address[:2]
    return f"http://{host}:{port}/?t={server.context.token}"


def main() -> int:  # pragma: no cover - manual smoke run
    logging.basicConfig(level=logging.INFO)
    dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    server = create_server(dist, port=int(os.environ.get("QZ_PORT", "8765")))
    start_server(server)
    print(server_url(server))
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        server.shutdown()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
