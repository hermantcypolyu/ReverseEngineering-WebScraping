# Portable Manifest — `moodle-video-project-windows.zip`

Portable transfer bundle of the Moodle/Panopto direct-MP4 downloader, prepared
on macOS for use on Windows. Everything inside the ZIP is listed below; the
archive was built from an explicit allow-list and then verified.

## Included files (inside the ZIP under `moodle-video-project/`)

| Path | Purpose |
|---|---|
| `moodle-video-project/.gitignore` | Root ignore rules: blocks `.env` everywhere, virtualenvs, caches, `downloads/`, `*.part`, `*.mp4`, capture artifacts, HAR/log files, OS noise |
| `moodle-video-project/requirements.txt` | Runtime dependency: `requests>=2.31,<3` |
| `moodle-video-project/Moodle_Video_Downloader_Methodology.md` | Complete methodology: discovery chain, why direct MP4, downloader guarantees, Lesson 20 verification, bulk methodology, Windows portability plan, OpenCode/DeepSeek continuation plan, Next Approved Task |
| `moodle-video-project/WINDOWS_SETUP.md` | Step-by-step Windows setup: prerequisites, Python 3.11+ check, PowerShell venv, dependencies, fresh `.env` creation, OpenCode configuration, `reverse-api-engineer` install/verify, Lesson 20 run, lesson enumeration, troubleshooting |
| `moodle-video-project/PORTABLE_MANIFEST.md` | This manifest |
| `moodle-video-project/scripts/on_this_moodle/api_client.py` | Moodle/Panopto API client: loads session from `.env`/environment, resolves lesson → Panopto delivery, normal Moodle↔Panopto SSO renewal, `DeliveryInfo.aspx` metadata, media source extraction. No embedded credentials. |
| `moodle-video-project/scripts/on_this_moodle/download_video.py` | Direct-MP4 downloader: 256 KB streaming, `.part` + `Range` resume, `Content-Range`/`ftyp` validation, retries with backoff, sanitized filenames, atomic rename, byte-count verification. No HLS fallback; no `change_status.php`/`playback_status` calls; refuses `canplay=0`. |
| `moodle-video-project/scripts/on_this_moodle/README.md` | Usage notes: discovered API surface, auth/renewal behavior, Lesson 20 delivery findings, downloader usage |
| `moodle-video-project/scripts/on_this_moodle/.env.example` | Placeholder variable names only (`KAPLAN_*`); no values. Copy to `.env` on Windows and fill from your own authorized session |
| `moodle-video-project/scripts/on_this_moodle/.gitignore` | Ignores `.env` beside the scripts |

## Excluded categories (not in the ZIP, by design)

| Category | Item(s) on the macOS project | Reason |
|---|---|---|
| Secrets — session file | `scripts/on_this_moodle/.env` | Contains live Moodle/Panopto cookies and session tokens. **Never transfer, commit, or share.** |
| Downloads | `downloads/` including the Lesson 20 `.mp4` (194,942,071 bytes) and `download-lesson20.log` | Large video media; re-downloaded on Windows after authorized setup |
| Capture artifacts | `rae-run.log`, `rae-run.ndjson`, `rae-run-attempt1.log`, `rae-run-attempt1.ndjson`, `rae-run.pid` | Browser-capture session logs/prompts; not needed at runtime |
| Python caches | `scripts/on_this_moodle/__pycache__/` (`*.pyc`) | macOS-built bytecode; regenerated on first run |
| Virtual environments | `.venv/`, `venv/`, `env/` (none present in source tree) | Platform/architecture-specific |
| Node / test caches | `node_modules/`, `.pytest_cache/` (none present) | Not part of project |
| macOS / OS metadata | `.DS_Store`, `._*`, `.Spotlight-V100`, `.Trashes` (none present) | macOS-only runtime noise |
| Browser traffic captures | `*.har` (none present) | Can contain cookies/tokens |
| Partial / temp files | `*.part`, `__pycache__`, temp files (none present at bundle time) | Incomplete or runtime-only |
| Git metadata | `.git/` (not present — project is not a git repo) | Not required |
| Symlinks / permission bits | none created | ZIP stores regular files only; no chmod/symlink dependency |

## Security confirmation

- ✅ **No `.env` file** (root or nested) is in the ZIP.
- ✅ **No cookie, token, password, OTP, API key, bearer token, or session file** is in the ZIP; included text files were scanned against the live `.env` values and generic credential patterns.
- ✅ **No video file** (`*.mp4`, `*.part`, or any other media) is in the ZIP.
- ✅ **No HAR file or browser-traffic log** is in the ZIP.
- ✅ **No macOS-specific runtime directory** (`__pycache__`, `.DS_Store`, `.venv`, `*.pyc`) is in the ZIP.
- ✅ Code is Windows-portable: `pathlib` paths, no `/Users/...`, `/tmp/...`, `chmod`, symlinks, or shell calls; configurable `--output-dir` (default `<project>\downloads`); direct-MP4-first preserved with no automatic HLS fallback; never calls Moodle `change_status.php` or `moodle_playback_status()`; refuses `canplay=0`; no DRM/CAPTCHA/auth/signed-URL/access-control bypass.
- ✅ The working downloader and API client were copied unchanged from the verified macOS versions.

## Expected first task on Windows

1. Extract the ZIP to a short path, e.g. `D:\Projects\moodle-video-project`.
2. Follow `WINDOWS_SETUP.md`: verify `py -3 --version` (3.11+), create and
   activate `.venv`, install `requirements.txt`.
3. Create a **fresh** `scripts\on_this_moodle\.env` from `.env.example` using
   your own authorized Moodle session in a browser on the Windows machine.
   Do **not** copy the old macOS `.env`.
4. Run the single-lesson verification:

   ```powershell
   python scripts\on_this_moodle\download_video.py --lesson-id 84748
   ```

   Confirm ~194,942,071 bytes and a valid MP4 (or `skipped` if already present).
5. Open the project in OpenCode, have it read
   `Moodle_Video_Downloader_Methodology.md` first, and continue with the
   **Next Approved Task**: build the read-only course-lesson enumerator and
   review the lesson list. Do **not** bulk-download until the list is approved.
