# Moodle / Panopto Video Downloader

**GitHub:** https://github.com/hermantcypolyu/ReverseEngineering-WebScraping  
**License:** See LICENSE (MIT or appropriate)  
**Status:** Production-quality — direct-MP4 downloader verified for Lesson 20

---

## Project Overview

This project discovers and downloads authorized Moodle/Panopto videos for offline study.
It consists of two main components:

1. **`scripts/on_this_moodle/api_client.py`** — Moodle/Panopto API client
   - Loads session from `.env` / environment variables
   - Resolves Moodle lesson → Panopto delivery ID
   - Performs normal Moodle↔Panopto SSO renewal
   - Fetches `DeliveryInfo.aspx` metadata
   - Extracts media sources (HLS + direct MP4)

2. **`scripts/on_this_moodle/download_video.py`** — Direct-MP4 downloader
   - Streams MP4 to disk in 256 KB chunks
   - Supports resume from `.part` file via HTTP `Range` requests
   - Validates `ftyp` header and video codec before writing
   - Retries timeouts, 5xx, and 429 with backoff
   - Sanitizes lesson titles into filenames
   - Atomically renames `.part → .mp4` after byte-count verification
   - **Never** calls Moodle `change_status.php` / `moodle_playback_status()`
   - **Never** falls back to HLS

**One video has been downloaded and verified:** Lesson 20 (`84748`), 194,942,071 bytes,
SHA-256 `5bb51dc8…2b92ce8`, H.264 video, 1432 px width, ≈2400 seconds.

---

## Documentation

The following documents are included in the repository:

| Document | Purpose |
|---|---|
| `docs/MOODLE_VIDEO_METHODOLOGY.md` | Comprehensive technical record of discoveries |
| `docs/CHROME_MCP_SETUP.md` | Chrome MCP, RAE, OpenCode configuration guide |
| `docs/REPRODUCE_KAPLAN_MOODLE.md` | Practical step-by-step reproduction guide |
| `docs/AGENT_PROMPTS.md` | Collection of actual successful AI agent prompts |
| `Moodle_Video_Downloader_Methodology.md` | High-level methodology (earlier version) |
| `WINDOWS_SETUP.md` | Windows-specific setup instructions |
| `PORTABLE_MANIFEST.md` | Portable bundle manifest |

---

## Quick Start (Windows)

```powershell
# 1. Clone the repository
git clone https://github.com/hermantcypolyu/ReverseEngineering-WebScraping.git
cd ReverseEngineering-WebScraping

# 2. Create and activate virtual environment
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
python -m pip install -r requirements.txt

# 4. Create fresh .env from placeholder
Copy-Item scripts\on_this_moodle\.env.example scripts\on_this_moodle\.env
notepad scripts\on_this_moodle\.env
# Fill KAPLAN_* values from your own authorized browser session

# 5. Run Lesson 20 download
python scripts\on_this_moodle\download_video.py --lesson-id 84748

# 5. Verify
Get-Item downloads\20. *.mp4 | Select-Object Name, Length
Get-FileHash downloads\20. *.mp4 -Algorithm SHA256
# Should be: 5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8
```

---

## Quick Start (macOS)

```bash
# 1. Clone the repository
git clone https://github.com/hermantcypolyu/ReverseEngineering-WebScraping.git
cd ReverseEngineering-WebScraping

# 2. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
python3 -m pip install -r requirements.txt

# 4. Create fresh .env from placeholder
cp scripts/on_this_moodle/.env.example scripts/on_this_moodle/.env
# Fill KAPLAN_* values from your own authorized browser session

# 5. Run Lesson 20 download
python scripts/on_this_moodle/download_video.py --lesson-id 84748

# 5. Verify
ls -la downloads/
# Should show the ~195 MB MP4 file
```

---

## Repository Structure

```
ReverseEngineering-WebScraping/
├── .gitignore              # Excludes .env, downloads/, caches, OS noise
├── .env.example            # Placeholder variable names only (may be shared)
├── requirements.txt        # Runtime dependency: requests>=2.31,<3
├── docs/
│   ├── MOODLE_VIDEO_METHODOLOGY.md    # Comprehensive methodology
│   ├── CHROME_MCP_SETUP.md            # Chrome MCP / RAE / OpenCode config
│   ├── REPRODUCE_KAPLAN_MOODLE.md     # Step-by-step reproduction guide
│   └── AGENT_PROMPTS.md               # Actual AI agent prompts used
├── Moodle_Video_Downloader_Methodology.md  # High-level methodology
├── WINDOWS_SETUP.md              # Windows-specific setup
├── PORTABLE_MANIFEST.md          # Portable bundle manifest
├── scripts/
│   └── on_this_moodle/
│       ├── api_client.py       # Moodle/Panopto API client
│       ├── download_video.py   # Direct-MP4 downloader
│       ├── README.md           # Usage notes
│       ├── .env.example        # Placeholder variables
│       └── .gitignore          # Ignores .env
├── .env                    # **SECRET** — never commit; filled from own browser
├── downloads/              # **EXCLUDED from Git** — user re-downloads here
│   └── 20. M11 KN 1 ...mp4   # Lesson 20 downloaded file (~195 MB)
│   └── download-lesson20.log # Lesson 20 download log
├── rae-run*.log / rae-run*.ndjson / rae-run.pid  # Capture artifacts (gitignored)
└── README.md               # This file
```

---

## Technology Stack

| Component | Details |
|---|---|
| **Programming language** | Python 3.11+ |
| **Runtime** | CPython 3.11, 3.12, or 3.13 |
| **Dependencies** | `requests>=2.31,<3>` (standard library otherwise) |
| **Browser automation** | `reverse-api-engineer` 0.19.0 with `chrome-mcp` |
| **Video containers** | ISO Base Media MP4; HLS (`#EXT-X-MAP`, `#EXT-X-BYTERANGE`) |
| **Video codecs** | H.264 (`avc1`) — verified in Lesson 20 |
| **External services** | Moodle `elearn.kaplan.com.hk`, Panopto `kaplan.ap.panopto.com` |
| **Operating systems** | macOS, Windows, Linux (Python 3.11+) |
| **Package manager** | `pip` (with `requirements.txt`) |
| **Git** | Git LFS not required (all files under 100 MB limit) |

---

## Legal and Ethical Notice

**Users are responsible for:**

- Having permission to access, download, store, process, and redistribute the videos
- Respecting copyright and the target website's terms of service
- Not bypassing authentication or access controls
- Not scraping private or restricted content
- Not publishing content without permission
- Not uploading credentials, cookies, or private data
- Using this project only for authorized personal offline study

The project is designed exclusively for videos the user's account is legitimately
authorized to access. It does not bypass DRM, CAPTCHA, login controls, signed-access
restrictions, or download restrictions. If any of those appear, the workflow stops
and reports the reason.

---

## Maintenance

### Updating Dependencies

```powershell
# Windows PowerShell
python -m pip install --upgrade pip
python -m pip install --upgrade requests
# Or: python -m pip install -r requirements.txt --upgrade
```

### 1. Install RAE
uv tool install reverse-api-engineer

### 2. Clone the methodology repository
git clone https://github.com/hermantcypolyu/ReverseEngineering-WebScraping.git

### 3. Enter the project
cd ReverseEngineering-WebScraping

### 4. Follow the complete setup guide
# docs/CHROME_MCP_SETUP.md


### Verifying the Repository After Updates

```powershell
# Run the downloader to confirm it still works
python scripts\on_this_moodle\download_video.py --lesson-id 84748

# Check that no unexpected files were committed
git status

# Run a final secret scan (manual): ensure .env is not tracked
git status --short | Select-String "\.env"
# Should return nothing
```

---

## Known Limitations

- **Direct MP4 only:** If a lesson offers no direct MP4 URL, the downloader stops
  with `FAILED: ...` and does **not** fall back to HLS
- **Authorized access only:** Respects Moodle's `canplay` check; refuses
  `canplay=0`; does not bypass access controls
- **Session expiry:** If Moodle/Panopto session expires, re-authenticate in Chrome
  and regenerate `.env` from your own browser session
- **One lesson at a time:** Bulk downloads require an approved lesson list first
- **HLS not implemented:** HLS is the browser player's method; not auto-fallbacked;
  only to be used with explicit user approval and non-DRM confirmation
- **Course-specific:** Architecture may vary between different Moodle/Panopto
  installations; this methodology applies to the Kaplan `elearn.kaplan.com.hk`
  instance

---

## GitHub Workflow

### Creating a Branch

```powershell
git checkout -b feature/lesson-enumeration
```

### Making a Change

```powershell
# Edit the relevant file
# Example: edit scripts/on_this_moodle/download_video.py

# Stage the change
git add scripts/on_this_moodle/download_video.py

# Commit
git commit -m "feat: add new downloader parameter --max-retries"

# Push
git push origin feature/lesson-enumeration
```

### Opening a Pull Request

1. Go to https://github.com/hermantcypolyu/ReverseEngineering-WebScraping/pulls
2. Click "New pull request"
3. Select the branch and base branch (main)
4. Add a descriptive title and summary
5. Click "Create pull request"

### Updating the Project Later

```powershell
# Pull latest changes
git pull origin main

# Run the downloader to confirm it still works
python scripts\on_this_moodle\download_video.py --lesson-id 84748

# If dependencies changed, update:
python -m pip install -r requirements.txt --upgrade
```

---

## Contact and Support

- **GitHub Issues:** Use the Issues tab on the GitHub repository
- **Documentation:** See the `docs/` folder and the files listed above
- **Security:** Never report secrets, cookies, or tokens in issues
- **Questions:** Ensure you've read the documentation before asking

---

## Version History

| Version | Date | Changes |
|---|---|---|
| 1.0.0 | 2026-12-28 | Initial public release — Lesson 20 downloader verified |
| 1.1.0 | (future) | Bulk download enumerator (after lesson list approved) |
| 1.2.0 | (future) | HLS fallback option (with explicit user approval) |
