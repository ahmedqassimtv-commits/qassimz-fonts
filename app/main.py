"""QASSIMZ FONTs desktop entry point.

Starts the hardened local server, then opens a frameless pywebview window with
Windows 11 Mica. Handles single-instance locking, window state persistence and
an optional system tray icon (close button hides, Ctrl+Q quits).
"""
from __future__ import annotations

import argparse
import ctypes
import json
import logging
import os
import signal
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Any

from . import APP_NAME, APP_VERSION
from .atomic import atomic_write_json, read_json
from .config import load_settings, merge_settings, save_settings
from .logging_setup import configure_logging
from .paths import log_path, window_state_path
from .server import QZHTTPServer, create_server, server_url, start_server

SINGLE_INSTANCE_PORT = 49731
DEFAULT_SIZE = (1280, 840)
MIN_SIZE = (980, 640)

_log = logging.getLogger("qassimz.fonts")


def acquire_single_instance() -> socket.socket | None:
    """Return a bound socket when this is the first instance, else None."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", SINGLE_INSTANCE_PORT))
        sock.listen(1)
        return sock
    except OSError:
        sock.close()
        return None


def _virtual_screen() -> tuple[int, int, int, int]:
    if sys.platform == "win32":
        try:
            user32 = ctypes.WinDLL("user32")
            return (
                user32.GetSystemMetrics(76),  # SM_XVIRTUALSCREEN
                user32.GetSystemMetrics(77),  # SM_YVIRTUALSCREEN
                user32.GetSystemMetrics(78),  # SM_CXVIRTUALSCREEN
                user32.GetSystemMetrics(79),  # SM_CYVIRTUALSCREEN
            )
        except Exception:
            pass
    return (0, 0, 1920, 1080)


def load_window_state() -> dict[str, int]:
    raw = read_json(window_state_path(), {}) or {}
    vx, vy, vw, vh = _virtual_screen()
    width = int(raw.get("width", DEFAULT_SIZE[0]))
    height = int(raw.get("height", DEFAULT_SIZE[1]))
    width = max(MIN_SIZE[0], min(width, max(MIN_SIZE[0], vw)))
    height = max(MIN_SIZE[1], min(height, max(MIN_SIZE[1], vh)))
    x = int(raw.get("x", vx + (vw - width) // 2))
    y = int(raw.get("y", vy + (vh - height) // 2))
    # Keep at least 120px of the titlebar reachable on some monitor.
    x = max(vx - width + 120, min(x, vx + vw - 120))
    y = max(vy, min(y, vy + vh - 80))
    return {"x": x, "y": y, "width": width, "height": height,
            "maximized": bool(raw.get("maximized", False))}


def save_window_state(window: Any) -> None:
    try:
        state = {
            "x": int(window.x), "y": int(window.y),
            "width": int(window.width), "height": int(window.height),
            "maximized": bool(getattr(window, "maximized", False)),
        }
        atomic_write_json(window_state_path(), state, mode=0o600)
    except Exception:
        _log.debug("could not persist window state", exc_info=True)


def apply_mica(window: Any) -> None:
    """Windows 11 Mica backdrop (DWMWA_SYSTEMBACKDROP_TYPE = 2)."""
    if sys.platform != "win32":
        return
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, window.title)
        if not hwnd:
            return
        value = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        _log.debug("Mica unavailable", exc_info=True)


MIN_SPLASH_S = 1.3
MAX_SPLASH_S = 5.0
SPLASH_FADE_S = 0.22
SPLASH_SIZE = (660, 400)


def reveal_delay(elapsed: float) -> float:
    """How long the splash must still stay up before the main window may take over."""
    if elapsed < 0:
        return MIN_SPLASH_S
    return max(0.0, MIN_SPLASH_S - elapsed)


class BootBridge:
    """Owns the splash -> main handoff. No pywebview imports, so it stays testable."""

    def __init__(self, logger: Any = None) -> None:
        self._logger = logger
        self._lock = threading.Lock()
        self._splash: Any = None
        self._main: Any = None
        self._splash_shown_at: float | None = None
        self._ui_ready = False
        self._revealed = False
        self._safety: threading.Timer | None = None

    def attach(self, splash: Any, main: Any) -> None:
        with self._lock:
            self._splash = splash
            self._main = main

    def splash_ready(self) -> dict[str, Any]:
        with self._lock:
            if self._revealed:
                return {"ok": False, "error": "already_revealed"}
            self._splash_shown_at = time.monotonic()
            splash = self._splash
            self._safety = threading.Timer(MAX_SPLASH_S, self._force_reveal)
            self._safety.daemon = True
            self._safety.start()
        try:
            if splash is not None:
                splash.show()
        except Exception:
            pass
        return {"ok": True}

    def ui_ready(self) -> dict[str, Any]:
        with self._lock:
            if self._ui_ready or self._revealed:
                return {"ok": False, "error": "already_ready"}
            self._ui_ready = True
            shown = self._splash_shown_at
        elapsed = 0.0 if shown is None else time.monotonic() - shown
        delay = reveal_delay(elapsed)
        worker = threading.Timer(delay, self._reveal)
        worker.daemon = True
        worker.start()
        return {"ok": True, "delay_s": round(delay, 3)}

    def _force_reveal(self) -> None:
        if self._logger is not None:
            self._logger.warning("splash safety timeout reached; revealing the main window")
        self._reveal()

    def _reveal(self) -> None:
        with self._lock:
            if self._revealed:
                return
            self._revealed = True
            splash, main = self._splash, self._main
            safety = self._safety
        if safety is not None:
            safety.cancel()
        try:
            if splash is not None:
                splash.evaluate_js("window.__qzExit && window.__qzExit()")
        except Exception:
            pass
        time.sleep(SPLASH_FADE_S)
        try:
            if main is not None:
                main.show()
        except Exception:
            pass
        try:
            if splash is not None:
                splash.destroy()
        except Exception:
            pass


class WindowApi:
    """Bridge exposed to the UI as window.pywebview.api."""

    def __init__(self, window: Any, boot: BootBridge | None = None) -> None:
        self._window = window
        self.boot = boot or BootBridge()

    # ---- splash handoff -------------------------------------------------
    def splash_ready(self) -> dict[str, Any]:
        return self.boot.splash_ready()

    def splash_stage(self, stage: str) -> dict[str, Any]:
        return {"ok": True, "stage": str(stage)}

    def ui_ready(self) -> dict[str, Any]:
        return self.boot.ui_ready()

    def open_external(self, url: str) -> dict[str, Any]:
        try:
            if not isinstance(url, str) or not url.lower().startswith(("http://", "https://")):
                return {"ok": False, "error": "bad_url"}
            import webbrowser

            webbrowser.open(url)
            return {"ok": True}
        except Exception:
            return {"ok": False}

    def window_action(self, action: str) -> dict[str, Any]:
        try:
            if action == "minimize":
                self._window.minimize()
            elif action == "maximize":
                if getattr(self._window, "maximized", False):
                    self._window.restore()
                else:
                    self._window.maximize()
            elif action == "close":
                self._window.destroy()
            else:
                return {"ok": False, "error": "unknown_action"}
            return {"ok": True}
        except Exception:
            return {"ok": False}


def _start_tray(window: Any) -> Any:
    try:
        import pystray  # optional dependency
        from PIL import Image, ImageDraw
    except Exception:
        return None

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(139, 92, 246, 255))
    draw.text((17, 18), "Fn", fill=(255, 255, 255, 255))

    def show(icon: Any, item: Any) -> None:
        window.show()

    def quit_app(icon: Any, item: Any) -> None:
        icon.stop()
        window.destroy()

    tray = pystray.Icon(APP_NAME, image, APP_NAME, menu=pystray.Menu(
        pystray.MenuItem("Open", show, default=True),
        pystray.MenuItem("Quit", quit_app),
    ))
    threading.Thread(target=tray.run, daemon=True).start()
    return tray


def run(args: argparse.Namespace) -> int:
    logger = configure_logging(log_path())
    logger.info("starting %s %s", APP_NAME, APP_VERSION)

    lock = acquire_single_instance()
    if lock is None and not args.allow_multi:
        print(f"{APP_NAME} is already running.")
        return 0

    settings = load_settings()
    if args.show_system_fonts:
        settings = merge_settings(settings, {"show_system_fonts": True})

    base_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    dist = Path(args.dist).resolve() if args.dist else base_root / "frontend" / "dist"
    server: QZHTTPServer = create_server(dist, port=args.port, settings=settings,
                                         use_cache=not args.no_cache)
    start_server(server)
    url = server_url(server)
    print(url, flush=True)

    if args.serve_only:
        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
        return 0

    import webview  # imported lazily so tests and --serve-only never need it

    state = load_window_state()

    def on_quit() -> None:
        try:
            server.shutdown()
        finally:
            for win in webview.windows:
                try:
                    win.destroy()
                except Exception:
                    pass

    server.context.on_quit = on_quit

    theme = str(getattr(settings, "theme", "dark") or "dark")
    lang = str(getattr(settings, "language", "ar") or "ar")
    bg = "#F7F6F2" if theme == "light" else "#111215"
    splash_url = f"{url.replace('/?t=', '/splash.html?t=')}&theme={theme}&lang={lang}"

    boot = BootBridge(logger)
    api = WindowApi(None, boot)

    splash = webview.create_window(
        "",
        splash_url,
        width=SPLASH_SIZE[0],
        height=SPLASH_SIZE[1],
        frameless=True,
        on_top=True,
        hidden=False,
        resizable=False,
        background_color=bg,
        js_api=api,
    )

    window = webview.create_window(
        APP_NAME,
        url,
        width=state["width"],
        height=state["height"],
        x=state["x"],
        y=state["y"],
        min_size=MIN_SIZE,
        frameless=True,
        easy_drag=False,
        background_color=bg,
        text_select=True,
        hidden=True,
        js_api=api,
    )
    api._window = window  # pywebview keeps the api instance by reference
    boot.attach(splash, window)
    boot.splash_ready()
    if state["maximized"]:
        try:
            window.maximize()
        except Exception:
            pass

    tray = _start_tray(window)

    def _on_closing() -> None:
        save_window_state(window)

    window.events.closing += _on_closing

    try:
        webview.start(apply_mica, window, debug=args.debug, private_mode=False)
    finally:
        save_window_state(window)
        if tray is not None:
            try:
                tray.stop()
            except Exception:
                pass
        server.shutdown()
        if lock is not None:
            lock.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qassimz-fonts", description=APP_NAME)
    parser.add_argument("--serve-only", action="store_true", help="run the local server without a window")
    parser.add_argument("--port", type=int, default=0, help="fixed port (default: ephemeral)")
    parser.add_argument("--dist", type=str, default="", help="path to the built frontend")
    parser.add_argument("--debug", action="store_true", help="open webview devtools")
    parser.add_argument("--no-cache", action="store_true", help="ignore the font metadata cache")
    parser.add_argument("--show-system-fonts", action="store_true", help="include Windows system fonts")
    parser.add_argument("--allow-multi", action="store_true", help="skip the single-instance lock")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
