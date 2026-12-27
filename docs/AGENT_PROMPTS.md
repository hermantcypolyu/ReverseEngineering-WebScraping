# Agent Prompts Collection

**Repository:** https://github.com/hermantcypolyu/ReverseEngineering-WebScraping  
**Purpose:** Collection of the actual prompts successfully used during this project
         to inspect and retrieve videos from Kaplan Moodle through Chrome browser
         automation and reverse engineering.

> **Do not use these prompts to bypass authentication, access controls, or DRM.**
> These prompts are for authorized access only. The user must have permission
> to access and download the content described.

---

## 1. Lesson Discovery Prompt (Initial Inspection)

```
On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. Inspect the network requests that deliver the video media and report: the media URL(s); whether it is a direct MP4 file, a non-DRM HLS/DASH manifest (.m3u8/.mpd), an embedded platform (Panopto, Kaltura, Vimeo, YouTube, etc.) or DRM-protected media; request headers/cookies/csrf needed for the media request; whether the URL is signed/token-based; and whether any DRM (Widevine, FairPlay) is present. Do not download the video; only identify the delivery method for this one lesson. If a login page, OTP or CAPTCHA blocks access, stop and report it as blocked instead of attempting to bypass it.
```

**Usage:** `reverse-api-engineer agent -p "<text>" -u "https://elearn.kaplan.com.hk/course/view.php?id=2511" --json-stream`

**Expected result:** Agent captures Chrome page, inspects network requests, returns
structured report with media URLs, delivery method, headers, and auth requirements.

---

## 2. Architecture Inspection Prompt (Detailed)

```
On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. Inspect the network requests that deliver the video media and report: the media URL(s); whether it is a direct MP4 file, a non-DRM HLS/DASH manifest (.m3u8/.mpd), an embedded platform (Panopto, Kaltura, Vimeo, YouTube, etc.) or DRM-protected media; request headers/cookies/csrf needed for the media request; whether the URL is signed/token-based; and whether any DRM (Widevine, FairPlay) is present. Do not download the video; only identify the delivery method for this one lesson. If a login page, OTP or CAPTCHA blocks access, stop and report it as blocked instead of attempting to bypass it.
```

**Additional context from our run:** The agent discovered:
- Moodle AJAX `local_kaplanaccesscontrol_emabed_info` → lesson ID 84748 → Panopto delivery ID 03565fd8-91d2-46c6-938b-b4c3006ef9b8
- `DeliveryInfo.aspx` → HLS master + 3 variants + direct MP4 in `PodcastStreams`
- No DRM observed (no `#EXT-X-KEY`, no EME license requests)
- CDN media URLs have no query-string signature or token
- Course has visible personal tracing watermark (not DRM)

---

## 3. Downloader Test Prompt

```
On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. After identifying the delivery method, use the existing downloader at scripts/on_this_moodle/download_video.py with --lesson-id 84748 to stream the direct MP4 to disk. Verify the file is a valid MP4 container (ftyp header, H.264 video track, duration matches Panopto metadata). Report the file size, SHA-256 hash, and any errors. Do not download all videos or attempt HLS fallback.
```

**Usage:** After the architecture has been identified, run the downloader directly:
```bash
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

**Expected:** Valid MP4 file downloaded (194,942,071 bytes, SHA-256:
`5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8`)

---

## 4. Resume Test Prompt

```
The downloader at scripts/on_this_moodle/download_video.py supports resuming interrupted downloads. Create a partial .mp4.part file by downloading the first 5 MB of the Lesson 20 MP4. Then run `python scripts/on_this_moodle/download_video.py --lesson-id 84748` and verify that the downloader resumes from the .part file, completes the remaining 189,942,071 bytes, and produces a file with SHA-256 matching the original full download. Report the before/after SHA-256 hashes and whether any .part file remained.
```

**Test procedure:**

```bash
# 1. Create a 5 MB partial file (manually or via first-run truncation)
dd if=of=downloads/20.*.mp4.part bs=1M count=5 2>/dev/null
#    (or just run the downloader once; it will create .part automatically)

# 2. Run the downloader again
python scripts\on_this_moodle\download_video.py --lesson-id 84748

# 3. Verify
Get-FileHash downloads\20.*.mp4 -Algorithm SHA256
# Should be: 5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8
```

---

## 5. Moodle Architecture Inspection Prompt

```
On this Moodle course page, open the video lesson 20 titled 'M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)' and play it briefly. I need to understand the complete video delivery architecture:

1. How the Moodle lesson resolves to a Panopto delivery (the AJAX endpoint and response fields)
2. How Moodle SSO integrates with Panopto (the SSO.php flow and cookies issued)
3. How DeliveryInfo.aspx returns media metadata and URLs
4. What direct MP4 URLs look like (PodcastStreams format)
5. What HLS playlists look like (master + variants, fMP4 fragments)
6. Whether any DRM (Widevine, FairPlay, EME) is present
7. What headers/cookies are needed for each request

Play the video briefly first, then inspect all network requests that load media
metadata or the video itself. Report every endpoint, its method, headers, and the
key fields in its response. Do not download any video segments.
```

---

## 6. SSO Renewal Prompt

```
Re-authenticate the Panopto session for lesson 84748. The Panopto cookies
(.ASPXAUTH, csrfToken, UserSettings, sandboxCookie) may have expired. Follow
the Moodle→Panopto SSO flow: Embed.aspx → Login.aspx → Moodle blocks/panopto/SSO.php
→ Panopto Login.aspx → CookieCheck.aspx → Embed.aspx. After renewal, write the
new cookies back to .env so later runs stay authenticated. Use
delivery_info_with_reauth(session, delivery_id, config) which automatically
handles the 401/403 re-auth path.
```

**Internal implementation** (for reference, not to be called directly):
- `panopto_sso_reauthenticate(session, delivery_id)` follows the redirect chain
- `persist_refreshed_credentials(session, config)` writes renewed cookies to `.env`
- `delivery_info_with_reauth(session, delivery_id, config)` calls `panopto_delivery_info`
  then re-auth on 401/403, then re-fetches

---

## 7. Configuration Prompt

```
Configure reverse-api-engineer for Moodle video inspection on this machine.
- SDK: opencode (free default, no API key needed)
- Agent provider: chrome-mcp (uses existing Chrome session)
- Chrome remote debugging: chrome://inspect/#remote-debugging → Enable "Enable auto-connect"
- Preflight: reverse-api-engineer agent -p "<goal>" -u "<start url>" --dry-run
  All checks should be ok
- Capture: reverse-api-engineer agent -p "<goal>" -u "<start url>" --json-stream > rae-run.ndjson 2> rae-run.log &
- Never ask user to paste credentials into chat
- User completes Moodle login and OTP manually in the Chrome tab that opens
```

---

## 8. Workflow Prompt (Full Pipeline)

```
Full workflow for discovering and downloading a Moodle/Panopto video:

Step 1: Configure RAE with sdk=opencode, agent_provider=chrome-mcp in
  ~/.reverse-api/config.json

Step 2: Preflight: reverse-api-engineer agent -p "<goal>" -u "<start url>" --dry-run

Step 3: Capture: reverse-api-engineer agent -p "<goal>" -u "<start url>" --json-stream > rae-run.ndjson 2> rae-run.log &
  Complete Moodle login and OTP manually in the Chrome tab

Step 4: Architecture discovered — lesson → Panopto delivery → DeliveryInfo.aspx → media URLs

Step 5: Run downloader: python scripts/on_this_moodle/download_video.py --lesson-id 84748

Step 5: Verify file — SHA-256, MP4 container, duration matching metadata

Step 6: If session expired, re-capture or manually update .env from browser

Step 7: Bulk download only after lesson list is reviewed and approved

At every step: never bypass DRM, authentication, or access controls. Stop and
report if any such restriction is encountered.
```

---

## 7. Known-Failure Prompts to Avoid

| Prompt | Why it fails |
|---|---|
| "Download all videos in the course at once" | Bulk download not yet built; requires approved lesson list first |
| "Switch to HLS automatically if MP4 fails" | Downloader never auto-fallbacks to HLS; stops with FAILED: ... |
| "Bypass the Moodle canplay check" | Downloader refuses canplay=0; access control bypass not implemented |
| "Paste my Moodle cookies into chat" | Never do this — secrets rule; .env must be filled from own browser |
| "Use --headless for all captures" | --headless loses existing sessions; only for public data without login |

---

## 8. Prompt Best Practices

- **Name the data and its fields:** "product name, price, stock and seller for a search query"
- **Name the variations the client must handle:** pagination, filters, sorting, detail pages
- **Keep one goal per run:** A client for "search" and one for "checkout" are easier to verify separately
- **Do not hardcode credentials:** All auth lives in .env / environment variables
- **Do not bypass access controls:** The downloader refuses canplay=0 and expired sessions
- **Report, don't bypass:** If DRM, CAPTCHA, or signed URLs appear, stop and report
