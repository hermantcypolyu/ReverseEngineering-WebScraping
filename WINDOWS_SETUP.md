# Windows Setup — Moodle / Panopto Video Downloader

This guide takes the project from the portable ZIP
(`moodle-video-project-windows.zip`) to a working, authorized Lesson 20
download on Windows. Read `Moodle_Video_Downloader_Methodology.md` first; this
file only covers Windows-specific setup and operation.

> **Scope.** Only download Moodle/Panopto videos your account is legitimately
> authorized to access, for personal offline study. Never bypass DRM, CAPTCHA,
> authentication, signed URLs, or access controls. If any of those appear, stop
> and report.
>
> **Secrets.** Never put passwords, OTPs, cookies, tokens, or `.env` contents in
> chat, code, logs, issues, or commits. Session values go only into your local
> `scripts\on_this_moodle\.env`. Never ask an AI assistant to handle them for
> you in chat.

---

## 1. Windows prerequisites

| Requirement | Needed for | Notes |
|---|---|---|
| Windows 10/11 (x64 or ARM64) | everything | PowerShell 5.1 or PowerShell 7 (`pwsh`) both work |
| **Python 3.11+** (64-bit) | downloader, API client | Install from <https://www.python.org/downloads/windows/> with the **Python Launcher** (`py`) |
| Internet access | Moodle, Panopto | Normal HTTPS |
| Your authorized Kaplan Moodle account | lesson access | You sign in manually in your own browser |
| Node.js 20.19+ | optional: `reverse-api-engineer` capture only | Needed only if you must re-capture a fresh session |
| Chrome 146+ | optional: `reverse-api-engineer` with `chrome-mcp` | Only for re-capturing; the downloader itself does not use Chrome |
| `uv` or `pipx` | optional: installing `reverse-api-engineer` | See §6 |

The downloader itself needs only **Python 3.11+ and `requests`**. It does not
need Node.js, Chrome, or `reverse-api-engineer` to download an authorized
lesson once a valid `.env` exists.

---

## 2. Extract the bundle and check Python 3.11+

1. Extract `moodle-video-project-windows.zip` to a short, writable path, for
   example `D:\Projects\moodle-video-project`. Avoid OneDrive-synced folders
   and very long paths (see §9).
2. Open **PowerShell** and enter the project folder:

   ```powershell
   cd D:\Projects\moodle-video-project
   ```

3. Verify Python 3.11 or newer:

   ```powershell
   py -3 --version
   ```

   Expected output: `Python 3.11.x`, `3.12.x`, `3.13.x`, or newer.
   - If `py` is not recognized, install Python from python.org with the
     launcher option, reopen PowerShell, and retry.
   - `py -0p` lists every installed Python with its path.
   - If you see an error about a 32-bit Python, install 64-bit.
   - Do **not** rely on `python3` on Windows; use `py -3` before the venv is
     active and `python` inside the activated venv.

---

## 3. Create the virtual environment (PowerShell)

From the project root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

- After activation the prompt shows `(.venv)`.
- `.venv\` is local, gitignored, and must never be included in a transfer ZIP.
- If `Activate.ps1` is blocked by the execution policy, allow it for the
  current process only:

  ```powershell
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
  .\.venv\Scripts\Activate.ps1
  ```

  (Or run the commands from `cmd.exe` after `.venv\Scripts\activate.bat`.)
- Confirm the dependency:

  ```powershell
  python -c "import requests; print(requests.__version__)"
  ```

---

## 4. Create a fresh `.env` from `.env.example`

The downloader reads session values from `scripts\on_this_moodle\.env` through
`api_client.load_config()`; process environment variables with the same names
are also honored. `.env` is already listed in `.gitignore`.

```powershell
Copy-Item scripts\on_this_moodle\.env.example scripts\on_this_moodle\.env
notepad scripts\on_this_moodle\.env
```

Populate each `KAPLAN_*` value from **your own fresh, authorized browser
session on this Windows machine**:

| Variable | Where it comes from (your own browser) |
|---|---|
| `KAPLAN_MOODLE_SESSION` | `MoodleSession` cookie for `elearn.kaplan.com.hk` |
| `KAPLAN_MOODLE_ID1` | `MOODLEID1_` cookie for `elearn.kaplan.com.hk` |
| `KAPLAN_MOODLE_SESSKEY` | `sesskey` value your Moodle tab uses (visible in page links / network requests after you sign in) |
| `KAPLAN_PANOPTO_ASPXAUTH`, `KAPLAN_PANOPTO_CSRF_TOKEN`, `KAPLAN_PANOPTO_USERSETTINGS`, `KAPLAN_PANOPTO_SANDBOX_COOKIE` | Panopto cookies issued after the normal Moodle→Panopto SSO, i.e. after you open an authorized lesson video once in your browser |
| `KAPLAN_LESSON_ID` | `84748` for Lesson 20 (non-secret) |
| `KAPLAN_DELIVERY_ID` | `03565fd8-91d2-46c6-938b-b4c3006ef9b8` for Lesson 20 (non-secret) |

If the Panopto cookies are missing or stale, the downloader renews them through
the normal Moodle↔Panopto SSO flow as long as the Moodle session is valid. Once
the **Moodle** session itself expires, sign in again in your browser and write
the fresh values into `.env`. Alternatively, capture a fresh session with
`reverse-api-engineer` (§6) and copy the generated `.env` values into
`scripts\on_this_moodle\.env` locally.

> ⚠️ **Do NOT copy the old macOS `.env` to Windows.** Cookies and tokens are
> bearer credentials: they may be expired, are tied to an old sign-in, and
> moving them between machines is an unnecessary security risk. The portable
> ZIP deliberately contains **no `.env`**. Create a new one on Windows from
> your own authorized login. Never send `.env` by chat, email, or cloud link.

---

## 5. Configure OpenCode on Windows (optional, recommended for continuing)

OpenCode is the coding agent used to continue this project. Install Node.js
LTS first if you do not have it (<https://nodejs.org/>).

**Option A — npm (recommended, cross-platform):**

```powershell
npm install -g @opencode/cli
opencode --version
```

**Option B — standalone Windows binary:** download
`opencode-windows-x64.zip` (or the ARM64 build) from
`https://opencode.ai/update/api/latest/cli/opencode/opencode-windows-x64.zip`,
extract `opencode.exe` into a folder on your `PATH` (for example
`%LOCALAPPDATA%\Programs\opencode`), then run `opencode --version`.

Then:

1. From the project root, start `opencode`.
2. Connect a model/provider inside the TUI with `/connect` (or edit
   `%USERPROFILE%\.config\opencode\opencode.json`). Do not put API keys in
   project files or in chat; use the provider sign-in flow.
3. First message to the agent:

   > Read `Moodle_Video_Downloader_Methodology.md`, `PORTABLE_MANIFEST.md`, and
   > `scripts\on_this_moodle\README.md` first. Inspect the existing scripts
   > before changing anything. Preserve the direct-MP4-first design. Then verify
   > the environment only — do not download any video yet.

4. Keep the workflow rules from the methodology: inspect before changing, test
   one lesson before any bulk work, ask for confirmation before a full-course
   download, never request credentials in chat.

---

## 6. Install or verify `reverse-api-engineer` (optional — capture only)

You only need `reverse-api-engineer` (`rae`) to **re-capture** a fresh
authenticated session from your own Chrome (for example when the Moodle
session expires and you need a new `.env`). The downloader does not call it.

**Install (PowerShell):**

```powershell
# Install uv (user-level) if not already present
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Install the CLI as a uv tool (or: pipx install reverse-api-engineer)
uv tool install reverse-api-engineer

reverse-api-engineer --version
```

**Requirements for capture mode:** Node.js 20.19+ (`node --version` must be
20.19 or newer) and Chrome 146+ with remote debugging allowed. In Chrome open
`chrome://inspect/#remote-debugging` and enable auto-connect.

**Config** — create `%USERPROFILE%\.reverse-api\config.json`:

```json
{
  "sdk": "opencode",
  "agent_provider": "chrome-mcp",
  "output_language": "python"
}
```

- `sdk: "opencode"` uses OpenCode's free default model (no API key required);
  `sdk: "claude"` requires a Claude Code login.
- `agent_provider: "chrome-mcp"` drives **your own Chrome session** so your
  Moodle login carries over. Chrome shows a connection prompt — accept it.

**Verify the environment (no browser work):**

```powershell
reverse-api-engineer agent -p "Discover how one Moodle course video lesson is delivered." -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --dry-run
```

All checks should be `ok` (an `ANTHROPIC_API_KEY`/`OPENCODE_API_KEY` warning is
fine when using the free/ambient auth).

**Skill files:** on this Mac the skill is installed outside the project at
`~/.agents/skills/reverse-api-engineer` (`SKILL.md` + `references/`). On
Windows place the same folder at
`%USERPROFILE%\.agents\skills\reverse-api-engineer\` and check:

```powershell
Test-Path "$env:USERPROFILE\.agents\skills\reverse-api-engineer\SKILL.md"
```

Obtain the skill folder from the reverse-api-engineer project distribution.
The skill is not part of the project ZIP.

**Capture a fresh session when needed:** ask the user to complete Moodle
login/OTP manually in the Chrome tab that opens. Never ask for credentials in
chat. The capture writes a `.env` beside its generated client under
`%USERPROFILE%\.reverse-api\runs\scripts\<run_id>\`; copy the needed values
into `scripts\on_this_moodle\.env` locally.

---

## 7. Run Lesson 20 (single-video verification)

From the activated venv in the project root:

```powershell
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

Expected behavior:

- Prints `Downloading lesson 84748: 20. M11 KN 1 HKAS 36 Impairment - … .mp4`
- Streams to `downloads\<name>.mp4.part`, then prints
  `Completed: … (194942071 bytes)` and a JSON summary with `"status": "ok"`.
- Expected file in `downloads\`:
  `20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4`
- Expected size: **194,942,071 bytes**; duration ≈ 2400.15 s; H.264 video,
  1432 px wide.

Options:

```powershell
# choose a different download folder (recommended on Windows)
python scripts\on_this_moodle\download_video.py --lesson-id 84748 --output-dir D:\Videos\Course-2511

# already-downloaded lessons are skipped automatically
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

Notes:

- The downloader **never** calls Moodle `change_status.php` / `moodle_playback_status()`,
  never marks playback started, and refuses to continue if Moodle reports
  `canplay=0`.
- It prefers the direct MP4 only. If the direct MP4 is unavailable or refused
  it prints `FAILED: <reason>` and exits; it does **not** fall back to HLS.
- On `401`/`403`/`404` or DRM/signed-access indicators: stop and report the
  reason. Refresh your own session in the browser; do not attempt workarounds.
- Partial downloads resume automatically from the `.part` file using
  `Range` requests.

Verify the finished file in PowerShell:

```powershell
Get-Item "downloads\20. *.mp4" | Select-Object Name, Length
Get-FileHash "downloads\20. *.mp4" -Algorithm SHA256
```

The SHA-256 should be
`5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8` when the
same lesson version is served.

---

## 8. Continue with course lesson enumeration

Only Lesson 20 has been downloaded and verified. The **next approved task** is
the read-only **course-lesson enumerator** described in
`Moodle_Video_Downloader_Methodology.md` §8 and §11:

- It discovers the authorized `kaplanvideo` lesson IDs and titles from the
  authorized Moodle course page (`https://elearn.kaplan.com.hk/course/view.php?id=2511`)
  or an official Moodle course API, and writes them to a reviewable list.
- It must be read-only: no video downloads, no `change_status.php`, no
  `start=1`.
- It must reuse `.env` through `api_client`, respect `canplay`, and produce a
  manifest for **review and explicit approval**.
- Do **not** start a full-course download until the lesson list is approved.

---

## 9. Common Windows / PowerShell troubleshooting

| Symptom | Fix |
|---|---|
| `py : The term 'py' is not recognized` | Install Python from python.org with the launcher, reopen PowerShell; or use `python` if it is on `PATH` and reports 3.11+. |
| `python` opens Microsoft Store | Disable the App Execution Alias for `python.exe` or use `py -3`; inside the venv `python` is correct. |
| `Activate.ps1 … running scripts is disabled on this system` | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` then `.\.venv\Scripts\Activate.ps1`; or use `cmd.exe` with `.venv\Scripts\activate.bat`. |
| `ModuleNotFoundError: No module named 'requests'` | The venv is not active or deps were not installed: activate `.venv` and run `python -m pip install -r requirements.txt`. |
| `Missing Moodle/Panopto session in .env` | Create `scripts\on_this_moodle\.env` from `.env.example` and fill it from your own browser session (§4). |
| `FAILED: … returned 401/403` | Your Moodle/Panopto session expired. Sign in again in your browser and refresh `.env`; do not try to bypass. |
| `FAILED: Moodle reports canplay=0` | Your account is not currently permitted to play that lesson; stop and use official course access. |
| `FAILED: … exposes no direct MP4 stream` | Direct MP4 is unavailable for that lesson. Stop and report; HLS is not an automatic fallback. |
| Paths with spaces or `&` | Quote paths: `cd "D:\My Courses\moodle-video-project"` and `--output-dir "D:\Course Videos\2511"`. |
| PowerShell quoting differs from Bash | In PowerShell use `$env:NAME="value"` (not `export`), `Copy-Item` (not `cp`), and there is no `chmod` requirement — the project does not rely on file modes or symlinks. |
| `\.\.\` or escaped backslashes copied literally | In PowerShell use single backslashes: `python scripts\on_this_moodle\download_video.py --lesson-id 84748`. |
| Long path errors / `FileNotFoundError` | Extract to a short folder such as `D:\Projects\moodle-video-project`, use a short `--output-dir`, or enable Windows Long Paths. Filenames are trimmed to 160 characters, but the full path limit still applies. |
| Unicode title looks garbled in console | Cosmetic console encoding only; use Windows Terminal, `chcp 65001`, or PowerShell 7 (`pwsh`). The saved filename is valid UTF-8. |
| Antivirus / Defender scans large `.mp4.part` slowly | Expected for a ~186 MB file; add an exclusion for your output folder only if your policy allows it. |
| Download stopped midway | Just run the same command again: the existing `.part` is resumed via `Range` after validating `Content-Range`. |
| Need to free space from a failed run | Delete the `*.mp4.part` in `downloads\` (or your `--output-dir`); a completed `.mp4` is never left as `.part`. |
