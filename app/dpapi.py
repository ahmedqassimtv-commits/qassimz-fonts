"""Windows DPAPI wrapper (CryptProtectData / CryptUnprotectData) via ctypes.

Tokens are encrypted with the current Windows user's credentials, so the
ciphertext is useless on another account or machine. On non-Windows platforms
the functions raise ``DpapiUnavailable`` and callers must degrade to
memory-only sessions (never plaintext on disk).
"""
from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes

_ENTROPY = b"qassimz-fonts/v1"
_CRYPTPROTECT_UI_FORBIDDEN = 0x01


class DpapiError(RuntimeError):
    """DPAPI failed (or is unavailable on this platform)."""


class DpapiUnavailable(DpapiError):
    """Running on a platform without DPAPI."""


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _make_blob(data: bytes):
    buf = ctypes.create_string_buffer(data, len(data))
    blob = _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    return blob, buf


def _crypt(data: bytes, protect: bool) -> bytes:
    if sys.platform != "win32":
        raise DpapiUnavailable("Windows DPAPI is only available on Windows")

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    in_blob, in_buf = _make_blob(data)
    entropy_blob, entropy_buf = _make_blob(_ENTROPY)
    out_blob = _DataBlob()
    _ = (in_buf, entropy_buf)  # keep buffers alive for the call

    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if protect:
        ok = fn(ctypes.byref(in_blob), None, ctypes.byref(entropy_blob), None, None,
                _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out_blob))
    else:
        ok = fn(ctypes.byref(in_blob), None, ctypes.byref(entropy_blob), None, None,
                _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out_blob))
    if not ok:
        raise DpapiError(f"Crypt{'Protect' if protect else 'Unprotect'}Data failed: {ctypes.get_last_error()}")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def protect(data: bytes) -> bytes:
    return _crypt(data, protect=True)


def unprotect(data: bytes) -> bytes:
    return _crypt(data, protect=False)


def protect_b64(text: str) -> str:
    return base64.b64encode(protect(text.encode("utf-8"))).decode("ascii")


def unprotect_b64(blob: str) -> str:
    return unprotect(base64.b64decode(blob.encode("ascii"))).decode("utf-8")


def is_available() -> bool:
    return sys.platform == "win32"
