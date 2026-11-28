# QASSIMZ FONTs

Local font manager and Supabase sync for the QASSIMZ suite. Python 3.12 + PyWebView backend, React 19 + TypeScript + Tailwind v4 frontend, Editorial Monochrome Ink palette (ink #0C0C0E / warm paper #F7F6F2) with a single QASSIMZ amber accent (#F59E0B), a frameless 48px titlebar with centred tabs, and a floating specimen dock.

## Quick start

```bash
# backend deps
python -m pip install -r requirements.txt

# frontend
npm --prefix frontend install
npm --prefix frontend run build

# run the desktop app
python -m app.main
```

Headless smoke run (prints the local URL with a session token):

```bash
python -m app.main --serve-only --port 8765
```

## Tests

```bash
python -m unittest discover -s tests -v
npm --prefix frontend run build      # runs tsc --noEmit, then vite build
```

## Layout

- `app/` — font scanning, per-user installation, hardened loopback server, DPAPI token store, window lifecycle.
- `frontend/` — the UI (titlebar, sidebar, live specimen bar, virtualised font list, preview sheet, command palette).
- `tests/` — 62 unittest cases covering scanning, installation guards, the HTTP security model and storage.

## Security model (phase 1)

- The server binds `127.0.0.1` only and requires a random per-launch token (`X-QZ-Token`; `?t=` for font files).
- POST is limited to an explicit route allow-list, JSON only, 64 KB max body, with `Host` and `Origin` checks.
- Responses carry CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- Static serving is path-traversal safe and never lists directories.
- Supabase tokens are sealed with Windows DPAPI; without DPAPI the session stays in memory and is never written in plaintext.
- `qassimz-fonts.log` is scrubbed by a redaction filter before anything is written.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `QASSIMZ_FONTS_DATA_DIR` | Override the per-user data directory (settings, logs, token store). |
| `QASSIMZ_FONTS_SCAN_DIRS` | Extra font folders to scan, separated by `os.pathsep` (tests and demos). |
| `QZ_PORT` | Fixed port for `python -m app.server`. |

## Phase plan

See `PLAN.md` for the folder structure and the four delivery phases. Phase 1 (this drop) ships the Python core plus the React shell; phases 2–4 add Supabase sync, collections, and packaging/auto-update.
