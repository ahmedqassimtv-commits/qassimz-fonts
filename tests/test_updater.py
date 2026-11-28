"""Unit tests for QASSIMZ FONTs in-app self-updater."""
from __future__ import annotations

import unittest

from app.updater import is_allowed_download_url, is_newer, parse_version


class UpdaterTests(unittest.TestCase):
    def test_version_comparison(self) -> None:
        self.assertEqual(parse_version("v0.1.2"), (0, 1, 2))
        self.assertTrue(is_newer("0.2.0", "0.1.2"))
        self.assertFalse(is_newer("0.1.2", "0.1.2"))
        self.assertFalse(is_newer("0.1.1", "0.1.2"))

    def test_download_url_allowlist(self) -> None:
        self.assertTrue(
            is_allowed_download_url(
                "https://github.com/ahmedqassimtv-commits/qassimz-fonts/releases/download/v0.2.0/QASSIMZ-FONTs-Setup-0.2.0.exe"
            )
        )
        self.assertFalse(is_allowed_download_url("https://evil.example.com/setup.exe"))
        self.assertFalse(is_allowed_download_url(""))


if __name__ == "__main__":
    unittest.main()
