# Chrome MCP Setup Guide

**Repository:** https://github.com/hermantcypolyu/ReverseEngineering-WebScraping  
**Purpose:** Configure reverse-api-engineer (RAE) to use the user's existing Chrome browser for Moodle/Panopto video discovery.

> **Important.** The downloader itself does not use Chrome. Chrome MCP is only needed
> if you must re-capture a fresh session (e.g., when the Moodle session expires).
> Once a valid `.env` exists, the downloader works without Chrome.

---

## 1. Required Software and Dependencies

| Component | Minimum Version | Notes |
|---|---|---|
| `reverse-api-engineer` | 0.19.0 | Installed via `uv tool install reverse-api-engineer` |
| Node.js | 20.19+ | Required for RAE agent mode; `npx` must be on `PATH` |
| OpenCode SDK | big-pickle (free tier) | Configured in `~/.reverse-api/config.json` |
| Chrome | 146+ | With remote debugging enabled (`chrome://inspect/#remote-debugging`) |
| Python | 3.11+ | For the downloader (`scripts/on_this_moodle/download_video.py`) |

---

## 2. reverse-api-engineer Installation

```bash
# Install RAE globally
uv tool install reverse-api-engineer

# Verify installation
reverse-api-engineer --version
# reverse-api-engineer, version 0.19.0
```

---

## 3. OpenCode SDK Configuration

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

Output will show `would_run.agent_provider`. `chrome-mcp` means the user's own
Chrome with their logins carries over.

---

## 4. Chrome Remote Debugging Configuration

### 4.1 Enable Remote Debugging

1. Open Chrome 146+ (required for `chrome-mcp`)
2. Navigate to `chrome://inspect/#remote-debugging`
3. Click "Configure"
4. Check "Enable auto-connect"
5. Click "Close"

### 4.2 Verify the Connection Works

```bash
# Preflight with dry-run (no browser needed for this check)
reverse-api-engineer agent -p "Discover Moodle video delivery." -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --dry-run
```

Expected output checks:
- `ok` on `prompt`, `url`, `agent_provider`, `sdk:opencode`, `node`, `npx`
- `ok` on `chrome-mcp:auto-connect` (means Chrome remote debugging is reachable)
- If `error` on `chrome-mcp:auto-connect`: Chrome is not reachable; see §4.3

### 4.3 Connection Not Reachable

If the `--dry-run` reports `error` on `chrome-mcp:auto-connect`:

1. Open Chrome 146+
2. Go to `chrome://inspect/#remote-debugging`
3. Click "Configure"
4. Ensure "Enable auto-connect" is checked
5. Click "Close"
6. Re-run the preflight:

```bash
reverse-api-engineer agent -p "<goal>" -u "<start url>" --dry-run
```

If still `error`, try `--headless` for public data (no login required).

### 4.4 Headless Mode

```bash
# For public data that does NOT require login
reverse-api-engineer agent -p "<goal>" -u "<start url>" --headless --json-stream > rae-run.ndjson 2> rae-run.log
```

- RAE starts its own headless Chrome
- No existing sessions carry over
- Used when the site does not need the user's login
- Skips the `chrome-mcp:auto-connect` check

---

## 4. Launching the Capture

### 4.5 Normal (Headed) Mode — Recommended for Logged-In Sites

```bash
# Start the capture in the background
reverse-api-engineer agent -p "<goal>" -u "<start url>" --json-stream > rae-run.ndjson 2> rae-run.log &

# PID of the background process
echo $! > rae-run.pid

# The run is finished when:
#   • The final {"event":"result",...} line appears in rae-run.ndjson
#   • OR the background process has exited (kill -0 "$(cat rae-run.pid)" fails)

# Check progress
tail -f rae-run.log
```

**Never start a second capture of the same site while one is still running.**

### 4.6 The Connection Prompt

When the run starts, Chrome will show a connection prompt overlay. The user must:

1. Watch the Chrome window
2. Click "Allow" when the prompt appears
3. Complete Moodle login and OTP manually in the opened tab

If the prompt goes unanswered, the run times out without a client.

### 4.7 Moodle Login and OTP Manual Completion

- The agent opens a tab in the user's existing Chrome
- The user completes Moodle login and OTP manually in that tab
- **Never ask the user to paste credentials into chat**
- The agent proceeds once the page fully loads with the authenticated session
- Existing sessions, cookies, and auth carry over automatically

---

## 5. Troubleshooting Chrome MCP

| Symptom | Cause | Fix |
|---|---|---|
| `chrome-mcp:auto-connect: error` in `--dry-run` | Chrome not running or remote debugging not enabled | Open Chrome 146+, go to `chrome://inspect/#remote-debugging`, enable "Enable auto-connect" |
| Run times out within a minute without a client | Connection prompt went unanswered | Watch Chrome window and click "Allow" when prompt appears |
| `status: failed` with `browser never worked` | Agent could not control Chrome | Re-run with `--headless` if no login needed, or re-authenticate Chrome |
| `error_kind: config_invalid` | Bad value in `~/.reverse-api/config.json` | Check `sdk` and `agent_provider` values; valid: `opencode`, `claude`, `chrome-mcp`, `auto`, `agent-browser` |
| `error: Not logged in · Please run /login` | Model auth failed (Claude Code not logged in) | Log in to Claude Code: `claude` then complete `/login`; or switch `sdk: opencode` in config |
| Download fails after capture | Captured cookies/tokens expired | Re-capture a fresh session with RAE; or manually update `.env` from your browser |

---

## 6. When Chrome MCP Is NOT Needed

The downloader (`scripts/on_this_moodle/download_video.py`) **does not use Chrome** after the `.env` file is created. Once a valid `.env` exists:

```bash
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

Works on any platform (macOS, Windows, Linux) with Python 3.11+ and `requests`.

Chrome/RAE is only required to create a fresh `.env` when the existing one becomes
stale or expired.

---

## 7. Complete Workflow Summary

### 6.1 Full Pipeline (First-Time Setup)

```bash
# 1. Install dependencies
uv tool install reverse-api-engineer
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 2. Configure RAE
# Edit ~/.reverse-api/config.json:
{
  "sdk": "opencode",
  "agent_provider": "chrome-mcp",
  "output_language": "python"
}

# 3. Verify Chrome remote debugging
chrome://inspect/#remote-debugging  → Enable "Enable auto-connect"

# 4. Preflight check
reverse-api-engineer agent -p "<goal>" -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --dry-run
# All checks should be ok

# 5. Start the capture
reverse-api-engineer agent -p "<goal>" -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --json-stream > rae-run.ndjson 2> rae-run.log &

# 6. Complete Moodle login and OTP manually in the Chrome tab that opens

# 7. Wait for completion
#    - Check: tail -f rae-run.log
#    - Or: when {"event":"result",...} appears in rae-run.ndjson

# 8. The capture generated:
#    • scripts/on_this_moodle/api_client.py
#    • scripts/on_this_moodle/download_video.py
#    • scripts/on_this_moodle/.env (NEW — filled from this capture)
#    • scripts/on_this_moodle/README.md

# 9. Run the downloader
python scripts\on_this_moodle\download_video.py --lesson-id 84748

# 10. Verify
#    - File: downloads\20. M11 KN 1 ...mp4 (~194,942,071 bytes)
#    - SHA-256: 5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8
```

### 6.2 Subsequent Runs (After `.env` Exists)

```bash
# No Chrome needed. Just:
python scripts\on_this_moodle\download_video.py --lesson-id 84748

# If .env is stale (Panopto cookies expired):
# Re-capture with RAE (steps 1-8 above) or manually update .env from your browser
```

---

## 7. File Reference

| File | Purpose |
|---|---|
| `~/.reverse-api/config.json` | RAE SDK and provider configuration |
| `chrome://inspect/#remote-debugging` | Chrome remote debugging control |
| `scripts/on_this_moodle/.env` | **SECRET** — Moodle/Panopto session cookies/tokens |
| `scripts/on_this_moodle/.env.example` | Placeholder variable names only |
| `scripts/on_this_moodle/download_video.py` | Direct-MP4 downloader (no Chrome needed) |
| `docs/CHROME_MCP_SETUP.md` | This guide |

---

## 8. Security Notes

- **Never commit `.env`** to any repository. It contains live cookies and session tokens.
- **`.env.example`** contains placeholder values only and may be safely shared.
- **Chrome remote debugging** carries over the user's existing sessions; do not use on shared/public machines.
- **If the Moodle session expires**, re-authenticate in Chrome and re-capture with RAE, or manually update `.env` from your browser.
- **Do not paste cookies, tokens, or passwords into chat** at any point.
