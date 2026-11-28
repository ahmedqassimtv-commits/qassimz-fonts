from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

from app import dpapi
from app.atomic import atomic_write_json, read_json
from app.auth_store import AuthStore
from app.config import DEFAULT_SPECIMEN_AR, Settings, load_settings, merge_settings, save_settings


class AtomicTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="qz-atomic-"))

    def tearDown(self) -> None:
        for item in self.dir.iterdir():
            item.unlink()
        self.dir.rmdir()

    def test_roundtrip(self) -> None:
        path = self.dir / "x.json"
        atomic_write_json(path, {"a": 1, "عربي": "قيمة"})
        self.assertEqual(read_json(path), {"a": 1, "عربي": "قيمة"})

    def test_corrupt_file_returns_default(self) -> None:
        path = self.dir / "bad.json"
        path.write_text("{not json")
        self.assertEqual(read_json(path, {"fallback": True}), {"fallback": True})

    def test_missing_file_returns_default(self) -> None:
        self.assertIsNone(read_json(self.dir / "nope.json"))

    @unittest.skipIf(sys.platform == "win32", "POSIX permissions only")
    def test_file_is_private(self) -> None:
        path = self.dir / "secret.json"
        atomic_write_json(path, {"token": "x"})
        mode = stat.S_IMODE(path.stat().st_mode)
        self.assertEqual(mode, 0o600)

    def test_no_temp_files_left_behind(self) -> None:
        atomic_write_json(self.dir / "y.json", {"b": 2})
        self.assertEqual([p.name for p in self.dir.iterdir()], ["y.json"])


class ConfigTests(unittest.TestCase):
    def test_defaults(self) -> None:
        settings = Settings()
        self.assertEqual(settings.language, "ar")
        self.assertEqual(settings.theme, "dark")
        self.assertEqual(settings.specimen_ar, DEFAULT_SPECIMEN_AR)

    def test_sanitizes_bad_values(self) -> None:
        settings = Settings(theme="neon", language="fr", specimen_size=500, last_tab="nope").sanitized()
        self.assertEqual(settings.theme, "dark")
        self.assertEqual(settings.language, "ar")
        self.assertEqual(settings.specimen_size, 72)
        self.assertEqual(settings.last_tab, "local")

    def test_clamps_small_size(self) -> None:
        self.assertEqual(Settings(specimen_size=2).sanitized().specimen_size, 16)

    def test_merge_ignores_unknown_keys(self) -> None:
        merged = merge_settings(Settings(), {"theme": "light", "evil": "<script>"})
        self.assertEqual(merged.theme, "light")
        self.assertFalse(hasattr(merged, "evil"))

    def test_save_and_load(self) -> None:
        path = Path(tempfile.mkdtemp(prefix="qz-cfg-")) / "settings.json"
        save_settings(Settings(theme="light", specimen_size=48), path)
        loaded = load_settings(path)
        self.assertEqual(loaded.theme, "light")
        self.assertEqual(loaded.specimen_size, 48)

    def test_truncates_long_specimen(self) -> None:
        self.assertEqual(len(Settings(specimen_ar="ا" * 900).sanitized().specimen_ar), 280)


@unittest.skipIf(sys.platform == "win32", "non-Windows behaviour only")
class DpapiTests(unittest.TestCase):
    def test_unavailable_off_windows(self) -> None:
        self.assertFalse(dpapi.is_available())
        with self.assertRaises(dpapi.DpapiUnavailable):
            dpapi.protect(b"secret")
        with self.assertRaises(dpapi.DpapiUnavailable):
            dpapi.unprotect(b"secret")


class AuthStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = Path(tempfile.mkdtemp(prefix="qz-auth-")) / "auth.json"

    @unittest.skipIf(sys.platform == "win32", "non-Windows behaviour only")
    def test_memory_only_off_windows(self) -> None:
        store = AuthStore(self.path)
        store.save_session({"access_token": "abc", "refresh_token": "def", "ignored": "x"})
        self.assertFalse(self.path.exists(), "tokens must never be written in plaintext")
        session = store.load_session()
        self.assertEqual(session["access_token"], "abc")
        self.assertNotIn("ignored", session)

    @unittest.skipIf(sys.platform == "win32", "non-Windows behaviour only")
    def test_clear_removes_memory(self) -> None:
        store = AuthStore(self.path)
        store.save_session({"access_token": "abc"})
        store.clear()
        self.assertIsNone(store.load_session())
        self.assertFalse(store.status()["signed_in"])


if __name__ == "__main__":
    unittest.main()
