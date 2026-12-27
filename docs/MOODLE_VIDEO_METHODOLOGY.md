# Moodle Video Reverse Engineering Methodology

**Repository:** https://github.com/hermantcypolyu/ReverseEngineering-WebScraping  
**Last verified:** 2026-12-28 (Lesson 20 end-to-end test on macOS)  
**Status:** Direct-MP4 downloader verified; workflow documented for reproduction  

> **Purpose.** This document permanently records the exact methodology used to
> discover and download authorized Moodle/Panopto videos for offline study. It is
> intended to enable future reuse without rediscovering the entire workflow from
> scratch. The downloader operates only on videos the user's account is legitimately
> authorized to access. It never bypasses DRM, authentication, or access controls.

> **Secrets rule.** No password, OTP, cookie value, bearer token, session token,
> `.env` content, or credential-bearing URL may appear in this document, in source
> code, in chat, in logs, or in commits. Secrets live only in
> `scripts/on_this_moodle/.env` (or process environment variables) and in the
> user's own browser session. Never ask the user to paste credentials into chat.

---

## 1. Workflow Overview

The complete pipeline, from Chrome browser to downloaded MP4 file:

1. **Configure reverse-api-engineer (RAE)** with `opencode` SDK and `chrome-mcp` provider
2. **Launch Chrome MCP session** attaching to the user's existing Chrome browser
3. **Complete Moodle login and OTP manually** in the Chrome tab
4. **Instruct the AI agent** to inspect the Moodle course page
5. **Agent inspects network requests** and identifies the video delivery architecture
6. **Resolve lesson -> Panopto delivery** via Moodle AJAX endpoint
7. **Fetch DeliveryInfo.aspx** metadata to obtain media URLs
8. **Download direct MP4** (preferred) or HLS (optional fallback)
9. **Verify file integrity** (SHA-256, MP4 container validation)
10. **Resume interrupted downloads** via HTTP Range requests

---

## 2. Chrome MCP and AI Agent Configuration

This section documents how to reproduce the successful browser inspection workflow.

### 2.1 Required Software and Dependencies

| Component | Version | Notes |
|---|---|---|
| `reverse-api-engineer` | 0.19.0 | Installed via `uv tool install reverse-api-engineer` |
| Node.js | 22.20.0 | Required for RAE agent mode (`npx` must be on `PATH`) |
| OpenCode SDK | big-pickle (free tier) | Configured in `~/.reverse-api/config.json` |
| Chrome | 146+ | With remote debugging enabled (`chrome://inspect/#remote-debugging`) |

### 2.2 reverse-api-engineer Installation

```bash
# Install RAE globally
uv tool install reverse-api-engineer

# Verify installation
reverse-api-engineer --version
# reverse-api-engineer, version 0.19.0
```

### 2.3 OpenCode SDK Configuration

Edit `~/.reverse-api/config.json`:

```json
{
  "sdk": "opencode",
  "agent_provider": "chrome-mcp",
  "output_language": "python"
}
```

- `sdk: "opencode"` uses OpenCode's free default model (no API key required)
- `sdk: "claude"` requires a Claude Code login (`claude` CLI authenticated)
- `agent_provider: "chrome-mcp"` drives the user's own Chrome session
- `agent_provider: "auto"` starts a fresh Playwright browser without existing sessions
- `agent_provider: "agent-browser"` uses Vercel agent-browser CLI

**Preflight check:**

```bash
reverse-api-engineer agent -p "<goal>" -u "<start url>" --dry-run
```

Output will show `would_run.agent_provider` indicating which provider will be used.
`chrome-mcp` means the user's own Chrome with their logins carries over.

### 2.4 Chrome MCP Installation and Configuration

**Chrome remote debugging setup:**

1. Open Chrome 146+
2. Navigate to `chrome://inspect/#remote-debugging`
3. Click "Configure"
4. Ensure "Enable auto-connect" is checked
5. Click "Close"

**Without `--headless`** (default, recommended for logged-in sites):
- RAE attaches to the user's existing Chrome
- Chrome shows a connection prompt when the run starts
- The user must click "Allow" in the Chrome prompt
- Existing sessions, cookies, and auth carry over

**With `--headless`:**
- RAE starts its own headless Chrome
- No existing sessions are carried over
- Used for public data that does not require login

### 2.5 Connecting to an Existing Chrome Session

```bash
# Preflight with dry-run to validate environment
reverse-api-engineer agent -p "<goal>" -u "<start url>" --dry-run

# Start the capture in the background
reverse-api-engineer agent -p "<goal>" -u "<start url>" --json-stream > rae-run.ndjson 2> rae-run.log &

# The run is finished when the final {"event":"result",...} line appears in rae-run.ndjson
# Or when the background process has exited

# Check progress
tail -f rae-run.log
```

**Important:** Never start a second capture of the same site while one is still running.

### 2.6 Authorizing Browser Control

When the run starts, Chrome will show a connection prompt:

- **`ok`** (from `--dry-run`): Chrome is reachable. The user still has to accept the Chrome connection prompt when the run starts.
- **`error`**: Connection not reachable. Open Chrome 146+, go to `chrome://inspect/#remote-debugging`, and enable "Enable auto-connect".
- **`warn`**: This RAE version cannot test the connection. Confirm Chrome is open with auto-connect enabled before a headed run, or use `--headless` for public data.

**If the connection prompt goes unanswered**, the run times out without a client. Watch the Chrome window and click "Allow" when the prompt appears.

### 2.6 Moodle Login and OTP Manual Completion

- The AI agent will open a tab in the user's Chrome
- The user must complete Moodle login and OTP manually in that tab
- **Never ask the user to paste credentials into chat**
- The agent proceeds once the page fully loads with the authenticated session

### 2.7 Actual Successful Prompts Used

```bash
# First run - dry-run to validate
reverse-api-engineer agent -p "Discover how one Moodle course video lesson is delivered by inspecting network traffic." -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --dry-run

# Main capture (run in background)
reverse-api-engineer agent -p "On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. Inspect the network requests that deliver the video media and report: the media URL(s); whether it is a direct MP4 file, a non-DRM HLS/DASH manifest (.m3u8/.mpd), an embedded platform (Panopto, Kaltura, Vimeo, YouTube, etc.) or DRM-protected media; request headers/cookies/csrf needed for the media request; whether the URL is signed/token-based; and whether any DRM (Widevine, FairPlay) is present. Do not download the video; only identify the delivery method for this one lesson. If a login page, OTP or CAPTCHA blocks access, stop and report it as blocked instead of attempting to bypass it." -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --json-stream > rae-run.ndjson 2> rae-run.log &
```

---

## 3. Kaplan Moodle Video Architecture

### 3.1 Website and Course

- **Course page:** https://elearn.kaplan.com.hk/course/view.php?id=2511
- **Moodle module:** `mod/kaplanvideo` (embedded video player)
- **Lesson 20 ID:** 84748 (Moodle `kaplanvideo` resource)

### 3.2 Technical Discovery Chain

| Step | Endpoint/Component | Purpose | Details |
|---|---|---|---|
| 1 | **Moodle course page** | Entry point | User opens course in authenticated Chrome |
| 2 | **Moodle AJAX** `local_kaplanaccesscontrol_emabed_info` | Resolve lesson to Panopto delivery | `POST https://elearn.kaplan.com.hk/lib/ajax/service.php?sesskey=<sesskey>&info=local_kaplanaccesscontrol_emabed_info` with JSON body `[{"index":0,"methodname":"local_kaplanaccesscontrol_emabed_info","args":{"id":"84748"}}]` |
| 3 | **Panopto SSO** `blocks/panopto/SSO.php` | Exchange Moodle session for Panopto auth | Moodle `GET /blocks/panopto/SSO.php?action=&authCode=&serverName=ELEARN&expiration=&callbackURL=` |
| 4 | **Panopto DeliveryInfo** `DeliveryInfo.aspx` | Return media metadata and URLs | `POST https://kaplan.ap.panopto.com/Panopto/Pages/Viewer/DeliveryInfo.aspx` with form fields `deliveryId`, `isEmbed=true`, `responseType=json` |
| 5 | **Media source extraction** `extract_media_sources` | Identify available formats | `Delivery.Streams` (HLS) + `Delivery.PodcastStreams` (direct MP4) |

### 3.3 Moodle AJAX Embed Info

- **Endpoint:** `POST /lib/ajax/service.php?sesskey=<sesskey>&info=local_kaplanaccesscontrol_emabed_info`
- **Payload:** `[{"index":0,"methodname":"local_kaplanaccesscontrol_emabed_info","args":{"id":"84748"}}]`
- **Response includes:**
  - `session` (Panopto delivery ID): `03565fd8-91d2-46c6-938b-b4c3006ef9b8`
  - `server` (Panopto host): `kaplan.ap.panopto.com`
  - `instance` (Panopto instance): `ELEARN`
  - `canplay` (access flag): `1` (allowed to play)
  - `watermark`: visible personal tracing code overlay

### 3.4 Panopto SSO Integration

- **Moodle → Panopto SSO hop** follows: `Embed.aspx → Login.aspx → Moodle SSO.php → Panopto Login.aspx → CookieCheck.aspx → Embed.aspx`
- **Panopto cookies issued:** `.ASPXAUTH`, `csrfToken`, `UserSettings`, `sandboxCookie`
- **These cookies** are read by the API client via `build_session(config)` from `.env`
- **SSO renewal:** `delivery_info_with_reauth` → `panopto_sso_reauthenticate` → `persist_refreshed_credentials` writes renewed cookies back to `.env`

### 3.5 DeliveryInfo.aspx Metadata

- **Endpoint:** `POST /Panopto/Pages/Viewer/DeliveryInfo.aspx`
- **Required headers:** `x-csrf-token` (equal to URL-encoded `csrfToken` cookie value)
- **Required form fields:** `deliveryId`, `isEmbed=true`, `responseType=json`, `refreshAuthCookie=false`, `isActiveBroadcast=false`, `isEditing=false`, `isKollectiveAgentInstalled=false`, `isEmbed=true`
- **Response includes:**
  - `Delivery.SessionName`: lesson title
  - `Delivery.Duration`: 2400.149 seconds
  - `Delivery.Streams`: HLS master + 3 quality variants
  - `Delivery.PodcastStreams`: direct MP4 URL
  - `drm_fields_present`: boolean (false in our case)

### 3.6 Video Delivery Architecture

#### Direct MP4 (PodcastStreams)

- **URL format:** `https://s-cloudfront.cdn.ap.panopto.com/sessions/<session-id>/<delivery-id>.panobf1`
- **Content-Type:** `application/octet-stream` (not `video/mp4`)
- **Authentication:** No cookies, tokens, or signatures sent to CDN; access gated upstream by Panopto SSO
- **Range support:** `Accept-Ranges: bytes`, `Content-Range` on partial responses
- **File size:** 194,942,071 bytes (≈186 MB) for Lesson 20
- **Duration:** 2400.15 seconds (≈40 minutes)
- **Video track:** H.264 (`avc1`), 1432 pixels wide

#### HLS (browser player)

- **Used by:** `hls.js` in the web player
- **Master playlist:** `.hls/master.panobf2`
- **Variants:** 3 quality levels (712×402 / 1008×570 / 1432×806, ~0.73 / 1.24 / 1.81 Mbps)
- **Fragment format:** fMP4 with `#EXT-X-MAP` + `#EXT-X-BYTERANGE`
- **Fragment duration:** ~9 seconds
- **Range requests:** `Range: bytes=...` for each fragment
- **No encryption:** No `#EXT-X-KEY` / `#EXT-X-SESSION-KEY` observed
- **CDN headers:** `Origin: https://kaplan.ap.panopto.com`, `Referer: https://kaplan.ap.panopto.com/`, `Access-Control-Allow-Origin: https://kaplan.ap.panopto.com`

#### Why Direct MP4 Was Preferred

1. Non-DRM (no encryption tags, no key/license requests)
2. Supports HTTP Range requests for resume
3. Known server Content-Length
4. Downloaded successfully in single pass
5. File size exactly matched server total
6. Valid MP4 container with AVC/H.264 video track
7. Duration matched Panopto metadata
8. Retained visible personal tracing watermark

#### HLS Status

- HLS is the browser player's delivery method
- Not implemented in the downloader
- Only to be used if user explicitly approves and confirms non-DRM
- The downloader never auto-fallbacks to HLS

---

## 4. Video Format Findings: Lesson 20

### 4.1 Direct MP4 (Verified)

| Property | Value |
|---|---|
| File format | ISO Base Media MP4 |
| Container | `ftypisom … avc1mp41`; boxes `ftyp → free → mdat → moov`; ends exactly at EOF |
| Video codec | H.264 (`avc1`) |
| Video width | 1432 pixels |
| Duration | ≈2400.15 seconds (matches Panopto `Duration` 2400.149 s) |
| File size | 194,942,071 bytes (≈186 MB) |
| SHA-256 | `5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8` |
| Watermark | Visible personal tracing code embedded in video picture |
| Download method | Direct streaming MP4 via `PodcastStreams` |
| CDN headers | `Origin: https://kaplan.ap.panopto.com`, `Referer: https://kaplan.ap.panopto.com/` |

### 4.2 HLS Playlist (Inspected, Not Downloaded)

| Property | Value |
|---|---|
| Master playlist | `.hls/master.panobf2` |
| Variants | 3 quality levels (712×402 / 1008×570 / 1432×806) |
| Fragment format | fMP4 with `#EXT-X-MAP` + `#EXT-X-BYTERANGE` |
| Fragment duration | ~9 seconds |
| Encryption | None observed (`#EXT-X-KEY` absent) |
| CDN headers | `Origin`, `Referer`, `Access-Control-Allow-Origin: https://kaplan.ap.panopto.com` |
| Usage | Browser player (`hls.js`); not implemented in downloader |

### 4.2 Distinguishing Transport Encryption from DRM

- **Transport encryption:** CDN serves over HTTPS with valid TLS certificate
  - No per-request signatures or tokens in media URLs
  - CDN responds to `Origin`/`Referer` headers
  - **Not DRM** — just standard secure transport

- **DRM indicators** (not present in our case):
  - `#EXT-X-KEY` in HLS playlist
  - `#EXT-X-SESSION-KEY` in HLS playlist
  - EME/Widevine/FairPlay/PlayReady license requests
  - License API endpoints requiring authentication
  - Opaque signed/tokenized media URLs
  - Player reports `encrypted: true`

---

## 5. Working Downloader Methodology

### 5.1 Files Involved

| File | Purpose |
|---|---|
| `scripts/on_this_moodle/api_client.py` | Moodle/Panopto API client: loads session from `.env`/environment, resolves lesson → Panopto delivery, normal Moodle↔Panopto SSO renewal, `DeliveryInfo.aspx` metadata, media source extraction |
| `scripts/on_this_moodle/download_video.py` | Direct-MP4 downloader: 256 KB streaming, `.part` + `Range` resume, `Content-Range`/`ftyp` validation, retries with backoff, sanitized filenames, atomic rename |
| `scripts/on_this_moodle/.env` | **SECRET** — holds user's captured Moodle and Panopto session cookies/tokens. Must never be committed or shared. |
| `scripts/on_this_moodle/.env.example` | Placeholder variable names only — may be shared |

### 5.2 Downloader Flow

```
download_video.py --lesson-id 84748
```

1. **Load config** from `.env` via `api_client.load_config()`
2. **Build session** via `api_client.build_session(config)` — reads Moodle/Panopto cookies
3. **Resolve lesson** via `resolve_lesson_mp4(session, config, lesson_id)`:
   - Calls `moodle_embed_info(session, lesson_id, sesskey)` → reads `canplay`; refuses if `canplay=0`
   - Calls `delivery_info_with_reauth(session, delivery_id, config)` → `DeliveryInfo.aspx` metadata
   - Calls `extract_media_sources(info)` → must yield MP4 URL, otherwise fail
4. **Download file** via `download_file()`:
   - Streams to `<name>.mp4.part` in 256 KB chunks (`CHUNK_SIZE = 1024 * 256`)
   - Sends `Range: bytes=<part size>-` for resume
   - Validates `Content-Range` on `206` responses
   - Retries timeouts, HTTP 5xx, HTTP 429 with backoff (`min(2**attempt, 20)` s)
   - Rejects HTML, text, audio-only and invalid responses
   - Checks MP4 `ftyp` header and video codec (`avc1`, `avc3`, `hvc1`, `hev1`, `vp09`, `av01`, `mp4v`)
   - On first chunk: validates `ftyp` header identifies video MP4
   - On resume: confirms existing `.part` head is already MP4
   - Renames `.part → .mp4` atomically via `os.replace()` only after byte count matches server total
   - Leaves no `.part` file after success
   - **Never calls** Moodle `change_status.php`, `start=1`, or `moodle_playback_status()`
   - **Refuses** if Moodle reports `canplay=0`

### 5.3 Resume from Existing `.part` File

If `<name>.mp4.part` exists and is non-empty:

1. Read existing size from disk
2. Send `Range: bytes=<existing size>-` with the request
3. Server responds with `206 Partial Content` and `Content-Range: bytes <start>-<end>/<total>`
4. Validate `Content-Range` start matches existing size
5. Append new chunks to the existing file
6. On completion, verify total byte count equals server total
7. `os.replace(.part → .mp4)` and remove `.part`

**Tested:** Seeded a 5 MB `.part` → resumed the remaining 189,942,071 bytes → SHA-256 matched the original exactly; no `.part` remained.

### 5.4 Filename Generation

`sanitize_filename()` takes the Panopto `SessionName`,:

1. Normalizes Unicode (NFC)
2. Converts en/em dashes to `-`
3. Removes control characters and filesystem-forbidden characters (`<>:"/\|?*`)
4. Collapses whitespace
5. Trims to 160 characters
6. Appends `.mp4`

**Lesson 20 result:** `20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4`

### 5.5 Verification

- **MP4 ftyp check:** Bytes must begin with ISO-BMFF `ftyp` box (offset 4 = `ftyp`, brand not `qt  `)
- **Video fourcc:** Header must name a video sample entry (`avc1`, `avc3`, `hvc1`, `hev1`, `vp09`, `av01`, or `mp4v`)
- **Byte count:** Completed `.part` size must equal expected total from `Content-Range`/`Content-Length`
- **SHA-256:** Final file verified against server total

---

## 6. Reproducibility on a New Windows Computer

### 6.1 Prerequisites

- Windows 10/11 (x64 or ARM64)
- Python 3.11+ (64-bit) from python.org with launcher (`py`)
- PowerShell 5.1 or PowerShell 7 (`pwsh`)
- Internet access
- Authorized Kaplan Moodle account
- Chrome 146+ (for RAE chrome-mcp capture, optional for downloader only)

### 6.2 Step-by-Step Windows Setup

```powershell
# 1. Extract the portable ZIP to a short path
#    Example: D:\Projects\moodle-video-project
#    Avoid OneDrive-synced folders and very long paths

# 2. Open PowerShell and enter the project folder
cd D:\Projects\moodle-video-project

# 3. Verify Python 3.11+
py -3 --version
# Expected: Python 3.11.x, 3.12.x, or 3.13.x

# 4. Create and activate virtual environment
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
# If Activate.ps1 is blocked by execution policy:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1

# 5. Install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
# Verify
python -c "import requests; print(requests.__version__)"

# 6. Create fresh .env from .env.example
Copy-Item scripts\on_this_moodle\.env.example scripts\on_this_moodle\.env
notepad scripts\on_this_moodle\.env

# Populate each KAPLAN_* value from YOUR OWN fresh, authorized browser session
# on this Windows machine:
# - KAPLAN_MOODLE_SESSION: MoodleSession cookie for elearn.kaplan.com.hk
# - KAPLAN_MOODLE_ID1: MOODLEID1_ cookie for elearn.kaplan.com.hk
# - KAPLAN_MOODLE_SESSKEY: sesskey value (visible in page links after sign-in)
# - KAPLAN_PANOPTO_ASPXAUTH, KAPLAN_PANOPTO_CSRF_TOKEN, KAPLAN_PANOPTO_USERSETTINGS, KAPLAN_PANOPTO_SANDBOX_COOKIE: Panopto cookies issued after normal Moodle→Panopto SSO
# - KAPLAN_LESSON_ID: 84748 (for Lesson 20; non-secret)
# - KAPLAN_DELIVERY_ID: 03565fd8-91d2-46c6-938b-b4c3006ef9b8 (for Lesson 20; non-secret)

# ⚠� Never copy the old macOS .env to Windows. Cookies are bearer credentials:
#   they may be expired, are tied to an old sign-in, and should not be moved
#   between machines. The portable ZIP deliberately contains NO .env.
#   Create a new one from your own authorized login.

# 7. Run lesson 20 download
python scripts\on_this_moodle\download_video.py --lesson-id 84748

# Expected: Downloads to downloads\20. M11 KN 1 ...mp4 (194,942,071 bytes)
#          JSON output: {"status":"ok","path":"...","bytes":194942071,...}

# 8. Verify
Get-Item "downloads\20. *.mp4" | Select-Object Name, Length
Get-FileHash "downloads\20. *.mp4" -Algorithm SHA256
# Should be: 5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8
```

### 6.3 OpenCode Configuration on Windows

**Option A — npm (recommended, cross-platform):**

```powershell
npm install -g @opencode/cli
opencode --version
```

**Option B — standalone Windows binary:**

1. Download `opencode-windows-x64.zip` from
   `https://opencode.ai/update/api/latest/cli/opencode/opencode-windows-x64.zip`
2. Extract `opencode.exe` into a folder on your `PATH` (e.g.
   `%LOCALAPPDATA%\Programs\opencode`)
3. Run `opencode --version`

**Then, from the project root:**

```powershell
opencode
# Inside the TUI, connect a model with /connect
# First message to the agent:
# "Read docs/MOODLE_VIDEO_METHODOLOGY.md, docs/CHROME_MCP_SETUP.md, and
#  docs/REPRODUCE_KAPLAN_MOODLE.md first. Inspect the existing scripts before
#  changing anything. Preserve the direct-MP4-first design. Then verify the
#  environment only — do not download any video yet."
```

### 6.4 Install or Verify `reverse-api-engineer` (Optional)

Only needed to re-capture a fresh session (e.g., when Moodle session expires).

```powershell
# Install uv (user-level)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Install the CLI as a uv tool
uv tool install reverse-api-engineer

reverse-api-engineer --version

# Verify the environment (no browser work):
reverse-api-engineer agent -p "Discover how one Moodle course video lesson is delivered." -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --dry-run
# All checks should be ok (an ANTHROPIC_API_KEY/OPENCODE_API_KEY warning is fine
# when using the free/ambient auth).
```

### 6.5 Course Lesson Enumeration (Next Approved Task)

Only after Lesson 20 verification:

1. Discover the authorized `kaplanvideo` lesson IDs and titles from the
   authorized Moodle course page (`https://elearn.kaplan.com.hk/course/view.php?id=2511`)
   or an officially available Moodle course API
2. Write them to a reviewable list (e.g., `lesson_manifest.json`/`.csv`)
3. **Review and approve** the list before any bulk download
4. Only after approval: extend the downloader to iterate the approved list,
   prefer direct MP4 only, skip duplicates via lesson ID / delivery ID / URL /
   size / SHA-256, preserve lesson number and title in filenames, resume
   interrupted downloads, produce a success/failure report, and stop on any
   access restriction or DRM/signed-access indicator

---

## 6. Agent Prompts Collection

### 6.1 Prompt: Lesson Discovery (Initial Inspection)

```
On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. Inspect the network requests that deliver the video media and report: the media URL(s); whether it is a direct MP4 file, a non-DRM HLS/DASH manifest (.m3u8/.mpd), an embedded platform (Panopto, Kaltura, Vimeo, YouTube, etc.) or DRM-protected media; request headers/cookies/csrf needed for the media request; whether the URL is signed/token-based; and whether any DRM (Widevine, FairPlay) is present. Do not download the video; only identify the delivery method for this one lesson. If a login page, OTP or CAPTCHA blocks access, stop and report it as blocked instead of attempting to bypass it.
```

### 6.2 Prompt: Architecture Inspection (Detailed)

```
On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. Inspect the network requests that deliver the video media and report: the media URL(s); whether it is a direct MP4 file, a non-DRM HLS/DASH manifest (.m3u8/.mpd), an embedded platform (Panopto, Kaltura, Vimeo, YouTube, etc.) or DRM-protected media; request headers/cookies/csrf needed for the media request; whether the URL is signed/token-based; and whether any DRM (Widevine, FairPlay) is present. Do not download the video; only identify the delivery method for this one lesson. If a login page, OTP or CAPTCHA blocks access, stop and report it as blocked instead of attempting to bypass it.
```

### 6.3 Prompt: Downloader Test

```
On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. After identifying the delivery method, use the existing downloader at scripts/on_this_moodle/download_video.py with --lesson-id 84748 to stream the direct MP4 to disk. Verify the file is a valid MP4 container (ftyp header, H.264 video track, duration matches Panopto metadata). Report the file size, SHA-256 hash, and any errors. Do not download all videos or attempt HLS fallback.
```

### 6.4 Prompt: Resume Test

```
The downloader at scripts/on_this_moodle/download_video.py supports resuming interrupted downloads. Create a partial .mp4.part file by downloading the first 5 MB of the Lesson 20 MP4. Then run `python scripts/on_this_moodle/download_video.py --lesson-id 84748` and verify that the downloader resumes from the .part file, completes the remaining 189,942,071 bytes, and produces a file with SHA-256 matching the original full download. Report the before/after SHA-256 hashes and whether any .part file remained.
```

---

## 7. Known Limitations

- **Direct MP4 only:** If a lesson offers no direct MP4 URL, the downloader stops
  with `FAILED: ...` and does **not** fall back to HLS
- **Authorized access only:** The downloader respects Moodle's `canplay` check and
  refuses `canplay=0`; it does not bypass access controls
- **Session expiry:** If the Moodle/Panopto session expires, the automatic
  renewal cannot succeed; the user must re-authenticate in Chrome and regenerate
  `.env` from their own browser session
- **One lesson at a time:** The downloader processes one lesson at a time; bulk
  downloads require an approved lesson list first (see Next Approved Task)
- **HLS not implemented:** HLS is the browser player's method; not auto-fallbacked;
  only to be used with explicit user approval and non-DRM confirmation
- **Course-specific:** The architecture may vary between different Moodle /
  Panopto installations; this methodology applies to the Kaplan `elearn.kaplan.com.hk`
  instance

---

## 8. File Inventory

| File | Purpose |
|---|---|
| `docs/MOODLE_VIDEO_METHODOLOGY.md` | Comprehensive technical record |
| `docs/CHROME_MCP_SETUP.md` | Chrome MCP, RAE, OpenCode configuration |
| `docs/REPRODUCE_KAPLAN_MOODLE.md` | Practical step-by-step guide |
| `docs/AGENT_PROMPTS.md` | Collection of actual successful prompts |
| `Moodle_Video_Downloader_Methodology.md` | High-level methodology (earlier version) |
| `WINDOWS_SETUP.md` | Windows-specific setup guide |
| `PORTABLE_MANIFEST.md` | Portable bundle manifest |
| `scripts/on_this_moodle/api_client.py` | API client library |
| `scripts/on_this_moodle/download_video.py` | Direct-MP4 downloader |
| `scripts/on_this_moodle/README.md` | Usage notes |
| `scripts/on_this_moodle/.env.example` | Placeholder variables |
| `scripts/on_this_moodle/.gitignore` | Nested gitignore |
| `README.md` | Root-level project entry point (update needed) |

---

## 9. GitHub Repository Update

After creating these documents:

1. `docs/MOODLE_VIDEO_METHODOLOGY.md`
2. `docs/CHROME_MCP_SETUP.md`
3. `docs/REPRODUCE_KAPLAN_MOODLE.md`
4. `docs/AGENT_PROMPTS.md`
5. Update `README.md` to link to these documents
6. Commit all changes
7. Push to `https://github.com/hermantcypolyu/ReverseEngineering-WebScraping.git`

Do not force-push or overwrite existing history.
