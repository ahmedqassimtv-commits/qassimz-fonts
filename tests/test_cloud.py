"""Cloud account tests: Supabase auth client and its local endpoints.

A stub HTTP server stands in for a Supabase project, so the whole sign-in path
runs here without network access or a real project.
"""
from __future__ import annotations

import json
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app.auth_store import AuthStore
from app.config import Settings
from app.server import create_server, start_server
from app.supabase_sync import CloudError, SupabaseAuth, normalize_url

TOKEN = "test-token-cloud-1234567890"
ANON = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiIsInRlc3QiOjF9.c2lnbmF0dXJlLXRlc3Q"
PUBLISHABLE = "sb_publishable_test_0123456789abcdef"
EMAIL = "ahmed@example.com"
PASSWORD = "correct-horse-battery"


class StubSupabase(BaseHTTPRequestHandler):
    """Minimal Supabase auth surface: signup, password grant, refresh, logout."""

    protocol_version = "HTTP/1.1"
    calls: list[tuple[str, str]] = []
    last_headers: dict = {}

    def log_message(self, *args):  # keep test output clean
        return

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _session(self, refresh: str = "refresh-1") -> dict:
        return {
            "access_token": "access-1",
            "refresh_token": refresh,
            "expires_in": 3600,
            "user": {"id": "user-uuid-1", "email": EMAIL},
        }

    def do_POST(self):  # noqa: N802
        parts = urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        body = json.loads(raw.decode() or "{}")
        StubSupabase.calls.append((parts.path, parts.query))
        StubSupabase.last_headers = {k.lower(): v for k, v in self.headers.items()}
        if self.headers.get("apikey") not in {ANON, PUBLISHABLE}:
            self._json(401, {"msg": "Invalid API key"})
            return
        if parts.path == "/auth/v1/token" and "grant_type=password" in parts.query:
            if body.get("email") == EMAIL and body.get("password") == PASSWORD:
                self._json(200, self._session())
            else:
                self._json(400, {"error_code": "invalid_credentials", "msg": "Invalid login credentials"})
            return
        if parts.path == "/auth/v1/token" and "grant_type=refresh_token" in parts.query:
            if body.get("refresh_token") == "refresh-1":
                self._json(200, self._session("refresh-2"))
            else:
                self._json(400, {"error_code": "invalid_grant", "msg": "Invalid Refresh Token"})
            return
        if parts.path == "/auth/v1/signup":
            if body.get("email") == "taken@example.com":
                self._json(422, {"error_code": "user_already_exists", "msg": "User already registered"})
            elif len(str(body.get("password", ""))) < 6:
                self._json(422, {"error_code": "weak_password", "msg": "Password too short"})
            else:
                self._json(200, self._session("refresh-signup"))
            return
        if parts.path == "/auth/v1/logout":
            self._json(204, {})
            return
        self._json(404, {"msg": "not found"})

    def do_GET(self):  # noqa: N802
        self._json(404, {"msg": "not found"})


class CloudClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubSupabase)
        threading.Thread(target=cls.stub.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.stub.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.stub.shutdown()
        cls.stub.server_close()

    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="qz-cloud-"))
        self.store = AuthStore(self.dir / "auth.json")
        self.client = SupabaseAuth(self.base, ANON, store=self.store)

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_url_normalisation(self) -> None:
        self.assertEqual(normalize_url("abc.supabase.co"), "https://abc.supabase.co")
        self.assertEqual(normalize_url("https://abc.supabase.co/"), "https://abc.supabase.co")
        self.assertEqual(normalize_url("https://abc.supabase.co/"), "https://abc.supabase.co")
        with self.assertRaises(CloudError):
            normalize_url("")
        with self.assertRaises(CloudError):
            normalize_url("ftp://abc.supabase.co")

    def test_sign_in_then_status(self) -> None:
        result = self.client.sign_in(EMAIL, PASSWORD)
        self.assertTrue(result["signed_in"])
        self.assertEqual(result["email"], EMAIL)
        self.assertEqual(self.client.status()["user_id"], "user-uuid-1")
        self.assertEqual(self.client.access_token(), "access-1")

    def test_bad_password_is_friendly(self) -> None:
        with self.assertRaises(CloudError) as ctx:
            self.client.sign_in(EMAIL, "wrong-password")
        self.assertEqual(ctx.exception.code, "invalid_credentials")
        self.assertFalse(self.client.status()["signed_in"])

    def test_sign_up_reports_existing_account(self) -> None:
        with self.assertRaises(CloudError) as ctx:
            self.client.sign_up("taken@example.com", PASSWORD)
        self.assertEqual(ctx.exception.code, "user_exists")

    def test_refresh_rotates_the_token(self) -> None:
        self.client.sign_in(EMAIL, PASSWORD)
        refreshed = self.client.refresh()
        self.assertIsNotNone(refreshed)
        session = self.store.load_session() or {}
        self.assertEqual(session["refresh_token"], "refresh-2")
        self.assertEqual(session["email"], EMAIL)

    def test_sign_out_clears_the_session(self) -> None:
        self.client.sign_in(EMAIL, PASSWORD)
        result = self.client.sign_out()
        self.assertFalse(result["signed_in"])
        self.assertIsNone(self.client.access_token())

    def test_publishable_key_is_sent_as_bearer(self) -> None:
        client = SupabaseAuth(self.base, PUBLISHABLE, store=self.store)
        result = client.sign_in(EMAIL, PASSWORD)
        self.assertTrue(result["signed_in"])
        self.assertEqual(StubSupabase.last_headers.get("apikey"), PUBLISHABLE)
        self.assertEqual(StubSupabase.last_headers.get("authorization"), f"Bearer {PUBLISHABLE}")

    def test_wrong_anon_key_is_rejected(self) -> None:
        client = SupabaseAuth(self.base, "x" * 48, store=self.store)
        with self.assertRaises(CloudError) as ctx:
            client.sign_in(EMAIL, PASSWORD)
        self.assertEqual(ctx.exception.status, 401)


class CloudEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubSupabase)
        threading.Thread(target=cls.stub.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.stub.server_address[1]}"
        cls.dist = Path(tempfile.mkdtemp(prefix="qz-dist-"))
        (cls.dist / "index.html").write_text("<!doctype html><title>QASSIMZ FONTs</title>", encoding="utf-8")
        cls.data = Path(tempfile.mkdtemp(prefix="qz-data-"))
        cls.server = create_server(cls.dist, token=TOKEN,
                                   settings=Settings(cloud_url=cls.base, cloud_anon_key=ANON),
                                   scan_dirs=[cls.data], use_cache=False)
        start_server(cls.server)
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.dist, ignore_errors=True)
        shutil.rmtree(cls.data, ignore_errors=True)

    def _call(self, method: str, path: str, payload: dict | None = None):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"X-QZ-Token": TOKEN}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
            headers["Origin"] = f"http://127.0.0.1:{self.port}"
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode() or "{}")
        conn.close()
        return response.status, data

    def test_status_configured_signed_out(self) -> None:
        status, data = self._call("GET", "/api/cloud")
        self.assertEqual(status, 200)
        self.assertTrue(data["configured"])
        self.assertFalse(data["signed_in"])

    def test_sign_in_and_out_through_the_api(self) -> None:
        status, data = self._call("POST", "/api/cloud/sign_in", {"email": EMAIL, "password": PASSWORD})
        self.assertEqual(status, 200, data)
        self.assertTrue(data["signed_in"])
        status, data = self._call("GET", "/api/cloud")
        self.assertTrue(data["signed_in"])
        self.assertEqual(data["email"], EMAIL)
        status, data = self._call("POST", "/api/cloud/sign_out", {})
        self.assertEqual(status, 200)
        self.assertFalse(data["signed_in"])

    def test_sign_in_rejects_bad_password(self) -> None:
        status, data = self._call("POST", "/api/cloud/sign_in", {"email": EMAIL, "password": "nope-nope"})
        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "invalid_credentials")

    def test_sign_in_validates_input(self) -> None:
        status, data = self._call("POST", "/api/cloud/sign_in", {"email": "not-an-email", "password": PASSWORD})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid_input")
        status, data = self._call("POST", "/api/cloud/sign_up", {"email": EMAIL, "password": "123"})
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "weak_password")

    def test_config_accepts_a_project_url_and_rejects_junk(self) -> None:
        status, data = self._call("POST", "/api/cloud/config", {"url": self.base, "anon_key": ANON})
        self.assertEqual(status, 200, data)
        status, data = self._call("POST", "/api/cloud/config", {"url": "", "anon_key": ANON})
        self.assertEqual(status, 400)
        status, data = self._call("POST", "/api/cloud/config", {"url": self.base, "anon_key": "short"})
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
