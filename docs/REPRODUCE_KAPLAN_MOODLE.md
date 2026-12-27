# Reproducing the Kaplan Moodle Workflow on a New Computer

**Repository:** https://github.com/hermantcypolyu/ReverseEngineering-WebScraping  
**Purpose:** Step-by-step guide to repeat the successful Moodle/Panopto video discovery and download workflow on a fresh machine.

> **This is a read-only workflow for authorized videos only.** Never bypass DRM,
> authentication, or access controls. The user must have permission to access and
> download the content.

---

## 1. Prerequisites Checklist

Before starting, ensure you have:

- [ ] Windows 10/11 (x64 or ARM64) or macOS
- [ ] Python 3.11+ (64-bit) installed from python.org with the launcher (`py`)
- [ ] PowerShell 5.1+ (Windows) or Terminal (macOS)
- [ ] Google Chrome 146+ (for initial session capture; optional for downloader-only use)
- [ ] Authorized Kaplan Moodle account (course access)
- [ ] Internet access to `elearn.kaplan.com.hk` and `kaplan.ap.panopto.com`
- [ ] ~300 MB free disk space (for the downloader and one sample video)
- [ ] ~200 MB free disk space (for Git repository and docs)

---

## 2. Install the Tools

### 2.1 Install Python 3.11+

**Windows:**

1. Download from: https://www.python.org/downloads/windows/
2. Install with the option "Add Python to PATH"
3. Open PowerShell and verify:
   ```powershell
   py -3 --version
   # Expected: Python 3.11.x, 3.12.x, or 3.13.x
   ```

**macOS:**

```bash
# If using Homebrew
brew install python@3.11

# Verify
python3 --version
# Expected: Python 3.11.x, 3.12.x, or 3.13.x
```

### 2.2 Install Git

**Windows:**

1. Download from: https://git-scm.com/download/win
2. Run the installer (default options are fine)
3. Verify:
   ```powershell
   git --version
   # Expected: git version 2.x.x
   ```

**macOS:**

```bash
# If using Homebrew
brew install git

# Verify
git --version
```

### 2.3 Clone the Repository

```powershell
# Windows PowerShell
cd D:\Projects
git clone https://github.com/hermantcypolyu/ReverseEngineering-WebScraping.git
cd .\ReverseEngineering-WebScraping

# macOS Terminal
cd ~/Projects
git clone https://github.com/hermantcypolyu/ReverseEngineering-WebScraping.git
cd ReverseEngineering-WebScraping
```

### 2.4 Create the Python Virtual Environment

```powershell
# Windows PowerShell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
# If Activate.ps1 is blocked by execution policy:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1

# macOS Terminal
python3 -m venv .venv
source .venv/bin/activate
```

Your prompt should now show `(.venv)` indicating the venv is active.

### 2.5 Install Dependencies

```powershell
# Windows PowerShell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Verify
python -c "import requests; print(requests.__version__)"
# Should print a version number like '2.32.3'
```

### 2.6 Optional: Install reverse-api-engineer (only if re-capturing)

```powershell
# Install uv (user-level, if not present)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Install the CLI
uv tool install reverse-api-engineer

# Verify
reverse-api-engineer --version
# Expected: reverse-api-engineer, version 0.19.0
```

---

## 3. Configure the Environment

### 3.1 Create a Fresh `.env` (CRITICAL)

**Do not copy the old macOS `.env` to Windows.** Cookies and tokens are bearer
credentials that may be expired and are tied to an old sign-in. The portable ZIP
deliberately contains **no `.env`**.

```powershell
# Copy the placeholder example
Copy-Item scripts\on_this_moodle\.env.example scripts\on_this_moodle\.env

# Open in Notepad
notepad scripts\on_this_moodle\.env
```

**Populate each `KAPLAN_*` value from YOUR OWN authorized browser session:**

| Variable | Where to find it (in Chrome) |
|---|---|
| `KAPLAN_MOODLE_SESSION` | MoodleSession cookie for `elearn.kaplan.com.hk` (Application tab in DevTools, or via `document.cookie`) |
| `KAPLAN_MOODLE_ID1` | MOODLEID1_ cookie for `elearn.kaplan.com.hk` |
| `KAPLAN_MOODLE_SESSKEY` | sesskey value (visible in Moodle page links, e.g., `mod/kaplanvideo/view.php?id=84748&sesskey=...`) |
| `KAPLAN_PANOPTO_ASPXAUTH` | .ASPXAUTH cookie (issued after Moodle→Panopto SSO) |
| `KAPLAN_PANOPTO_CSRF_TOKEN` | csrfToken cookie (URL-encoded value) |
| `KAPLAN_PANOPTO_USERSETTINGS` | Usually `LastLoginMembershipProvider=ELEARN` |
| `KAPLAN_PANOPTO_SANDBOX_COOKIE` | sandboxCookie value |
| `KAPLAN_LESSON_ID` | `84748` (for Lesson 20; the lesson ID) |
| `KAPLAN_DELIVERY_ID` | `03565fd8-91d2-46c6-938b-b4c3006ef9b8` (for Lesson 20; the Panopto delivery ID) |

> **Important:** The first four variables (`KAPLAN_MOODLE_SESSION`, `KAPLAN_MOODLE_ID1`,
> `KAPLAN_MOODLE_SESSKEY`, `KAPLAN_PANOPTO_ASPXAUTH`) are the critical ones needed
> for the downloader to authenticate. The remaining ones support automatic SSO
> renewal.

### 3.2 Verify the `.env` Works

```powershell
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

Expected output:
```
Downloading lesson 84748: 20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4
Completed: downloads\20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4 (194942071 bytes)
{"status": "ok", "path": "downloads\20. M11 KN 1 ...mp4", "bytes": 194942071, "lesson_id": "84748", ...}
```

If you get `FAILED: Missing Moodle/Panopto session in .env`, check that `.env` has
the required values and that they match your current browser session.

---

## 4. Run the Downloader

### 4.1 Single Lesson Download

```powershell
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

**Expected:**

```
Downloading lesson 84748: 20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4
Completed: downloads\20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4 (194942071 bytes)
{"status": "ok", "path": "C:\...\moodle-video-project\downloads\20. M11 KN 1 ...mp4", "bytes": 194942071, "lesson_id": "84748", "delivery_id": "03565fd8-91d2-46c6-938b-b4c3006ef9b8", "title": "20. M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026)", "mp4_url": "https://s-cloudfront.cdn.ap.panopto.com/sessions/.../ca1be2b2-d54f-4644-adbb-b4190054746e-acd279d9-713d-4b4b-9eb8-b41900584198.panobf1"}
```

**The file** will be saved as:
`downloads\20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4`

### 4.2 Skip Already-Downloaded Lessons

If the final `.mp4` already exists and is non-empty, the downloader skips it:

```powershell
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

Output:
```
Already downloaded, skipping: downloads\20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4
{"status": "skipped", "path": "downloads\20. M11 KN 1 ...mp4", "lesson_id": "84748", ...}
```

### 4.3 Choose a Different Output Directory

```powershell
python scripts\on_this_moodle\download_video.py --lesson-id 84748 --output-dir D:\Videos\Course-2511
```

---

## 4. Troubleshooting Download Issues

| Problem | Cause | Fix |
|---|---|---|
| `FAILED: Missing Moodle/Panopto session in .env` | `.env` missing or incomplete | Fill `.env` from your own browser session (§3.1) |
| `FAILED: Moodle reports canplay=0` | Your account is not permitted to play this lesson | Stop; use official course access only |
| `FAILED: No Panopto delivery ID found` | Lesson ID incorrect or session expired | Verify `KAPLAN_LESSON_ID` and `KAPLAN_DELIVERY_ID` in `.env` |
| `FAILED: Exposes no direct MP4 stream` | Direct MP4 not available for this lesson | This lesson may only have HLS; HLS is not an automatic fallback |
| `FAILED: Unexpected HTTP 401/403` | Session expired or insufficient permissions | Refresh `.env` from your browser; re-authenticate Moodle |
| Download stalls at ~0 bytes | Network interference or timeout | Re-run the command; the downloader retries with backoff |
| `FAILED: Short read` | Network interrupted mid-transfer | Re-run; the downloader resumes from the `.part` file via `Range` requests |
| Existing `.mp4` is 0 bytes | Previous run deleted or quarantined | Re-run the download command |

---

## 4. Resume an Interrupted Download

If a download was interrupted partway:

1. The existing `downloads\<name>.mp4.part` file will be present
2. Re-run the same command:
   ```powershell
   python scripts\on_this_moodle\download_video.py --lesson-id 84748
   ```
3. The downloader will:
   - Detect the existing `.part` file
   - Send `Range: bytes=<part size>-` to the server
   - Append the remaining chunks
   - Verify the total byte count matches the server total
   - `os.replace(.part → .mp4)` when complete
   - Leave no `.part` file after success

**Tested:** Seeded a 5 MB `.part` → resumed the remaining 189,942,071 bytes →
SHA-256 matched the original exactly; no `.part` remained.

---

## 5. Course Lesson Enumeration (Next Approved Task)

Only after verifying Lesson 20 download:

1. **Discover the lesson list:** From the Moodle course page
   (`https://elearn.kaplan.com.hk/course/view.php?id=2511`) or an official Moodle
   course API, extract all `kaplanvideo` lesson IDs and titles.

2. **Write to a manifest:**
   ```json
   [
     {"lesson_id": "84748", "title": "20. M11 KN 1 HKAS 36 Impairment – …"},
     {"lesson_id": "84749", "title": "21. Next Lesson Title"},
     ...
   ]
   ```
   Save as `lesson_manifest.json` or `lesson_manifest.csv`.

3. **Review and approve:** The user checks lesson IDs, titles, and order before
   any bulk download starts.

4. **Bulk download (after approval):** Extend the downloader to iterate the
   approved list, prefer direct MP4 only, skip duplicates via lesson ID /
   delivery ID / URL / size / SHA-256, preserve lesson number and title in
   filenames, resume interrupted downloads, produce a success/failure report,
   and stop on any access restriction or DRM/signed-access indicator.

---

## 5. Updating Dependencies

```powershell
# Upgrade pip
python -m pip install --upgrade pip

# Upgrade requests
python -m pip install --upgrade requests

# Or upgrade all deps at once
python -m pip install -r requirements.txt --upgrade
```

---

## 6. Updating Browser Tools (If Needed)

If RAE capture is needed again:

```powershell
# Re-install reverse-api-engineer
uv tool install reverse-api-engineer

# Verify Chrome remote debugging is enabled
# chrome://inspect/#remote-debugging → Enable "Enable auto-connect"

# Re-run the capture workflow (docs/CHROME_MCP_SETUP.md has full details)
```

---

## 7. Backing Up Media Files

- The downloaded `.mp4` files are in `downloads/`
- Back up the entire `downloads/` folder to your preferred location
- **Do not back up `.env`** — regenerate from your own browser session if needed
- **Do not include `downloads/` in version control** — it is gitignored

---

## 8. Release a New Version

When the project has meaningful changes (new downloader features, methodology
updates, etc.):

1. Update `Moodle_Video_Downloader_Methodology.md` and/or the docs/
2. Update `WINDOWS_SETUP.md` if Windows steps change
3. Bump version (add a version file or use git tags)
4. Commit and push to GitHub
5. Tag the release (e.g., `git tag v1.1.0` and `git push origin v1.1.0`)

---

## 9. Final Verification Checklist

Before considering the setup complete:

- [ ] `py -3 --version` shows Python 3.11+
- [ ] `python -m pip install -r requirements.txt` completes without errors
- [ ] `scripts\on_this_moodle\.env` exists and has all required `KAPLAN_*` values
- [ ] `python scripts\on_this_moodle\download_video.py --lesson-id 84748` succeeds
- [ ] The downloaded `.mp4` file is valid (SHA-256 matches expected)
- [ ] `docs/MOODLE_VIDEO_METHODOLOGY.md` is present and readable
- [ ] `docs/CHROME_MCP_SETUP.md` is present and readable
- [ ] `docs/REPRODUCE_KAPLAN_MOODLE.md` is present and readable
- [ ] `docs/AGENT_PROMPTS.md` is present and readable
- [ ] `README.md` links to the documentation files
- [ ] `.gitignore` prevents `.env`, `downloads/`, `__pycache__/` from being committed
- [ ] No secret values appear in any tracked Git files
