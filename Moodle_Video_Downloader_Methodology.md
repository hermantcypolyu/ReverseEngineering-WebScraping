# Moodle / Panopto Video Downloader — Methodology

**Last verified:** 2026-12-27/28 (macOS, Lesson 20 end-to-end test)
**Status:** Direct-MP4 downloader working for Lesson 20; bulk download NOT yet approved or built.
**Audience:** A future OpenCode session (macOS or Windows) continuing this project.

> **Scope and ethics.** This workflow covers only Moodle/Panopto videos that the
> signed-in account is legitimately authorized to access, for personal offline
> study. It never bypasses DRM, CAPTCHA, authentication, signed-URL checks,
> download restrictions, or access controls. If any of those appear, the
> workflow stops and reports the reason.

> **Secrets rule.** No password, OTP, cookie value, bearer token, session token,
> `sesskey`, `.env` content, or credential-bearing URL may appear in this
> document, in source code, in chat, in logs, or in commits. Secrets live only
> in `scripts/on_this_moodle/.env` (or process environment variables) and in
> the user's own browser session. Never ask the user to paste credentials into
> chat; the user completes login/OTP manually in their own browser.

---

## 1. Project objective

- Download **authorized** Moodle course videos for offline study.
- **Moodle is the access-control entry point.** The account's Moodle session,
  course subscription, and Moodle lesson access checks decide whether a lesson
  may be played at all.
- **Panopto is the actual video delivery platform.** Moodle embeds a Panopto
  player and hands the authorized session to Panopto through the normal
  Moodle-to-Panopto SSO flow; Panopto then serves the media metadata and the
  media URLs.
- One video was to be discovered and downloaded first, as a controlled test,
  before any bulk work. That test used **Lesson 20** and succeeded.
- Bulk downloading the whole course is a separate, later task that requires
  explicit user approval of the lesson list first (see §8 and §11).

---

## 2. Successful Lesson 20 discovery chain

Lesson 20 title:

> M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets)

| Step | What happened | Details |
|---|---|---|
| 1 | User opened the course in their own authenticated Chrome | Course page: `https://elearn.kaplan.com.hk/course/view.php?id=2511` |
| 2 | Moodle lesson video resource identified | **Moodle `kaplanvideo` lesson ID `84748`** (embedded in `mod/kaplanvideo/view.php?id=84748`) |
| 3 | Moodle AJAX endpoint resolves the lesson to a Panopto delivery | `POST https://elearn.kaplan.com.hk/lib/ajax/service.php?sesskey=<KAPLAN_MOODLE_SESSKEY>&info=local_kaplanaccesscontrol_emabed_info` with JSON body `[{"index":0,"methodname":"local_kaplanaccesscontrol_emabed_info","args":{"id":"84748"}}]`. Response includes `session` (delivery ID), `server`, `instance`, `canplay`, `watermark`. |
| 4 | Panopto delivery resolved | **Panopto delivery ID `03565fd8-91d2-46c6-938b-b4c3006ef9b8`**, Panopto host `kaplan.ap.panopto.com`, instance `ELEARN` |
| 5 | Moodle session authenticates to Panopto | Normal SSO flow: Moodle `GET /blocks/panopto/SSO.php?...` → Panopto `Login.aspx` → Panopto issues its own session cookies (`.ASPXAUTH`, `csrfToken`, `UserSettings`, `sandboxCookie`). No credentials are typed into the script; the existing Moodle session cookie is used. |
| 6 | Panopto delivery metadata requested | `POST https://kaplan.ap.panopto.com/Panopto/Pages/Viewer/DeliveryInfo.aspx` (form-encoded: `deliveryId`, `isEmbed=true`, `responseType=json`, etc.) with the Panopto session cookie and `x-csrf-token` header equal to the Panopto `csrfToken` cookie value (already URL-encoded). Requires `Referer`/`Origin` of the Panopto embed page. |
| 7 | `DeliveryInfo.aspx` returns media metadata and URLs | `Delivery.Streams` holds an **HLS** master URL plus 3 variant URLs (712×402 / 1008×570 / 1432×806, ~0.73 / 1.24 / 1.81 Mbps); `Delivery.PodcastStreams` holds a **direct MP4** URL. `SessionName` gives the clean lesson title; `Duration` = 2400.149 s. |
| 8 | Direct MP4 chosen | `PodcastStreams` entry with `ViewerMediaFileTypeName: "mp4"` (CDN path ends in `.panobf1`). Preferred whenever available. |
| 9 | HLS kept only as an optional future fallback | HLS is what the browser player uses (`hls.js`, fMP4 with `#EXT-X-MAP` + `#EXT-X-BYTERANGE`, ~9 s fragments fetched with HTTP `Range`). It is non-DRM (no `#EXT-X-KEY` / `#EXT-X-SESSION-KEY`), but it is **not implemented** and must only be used if the user explicitly approves it and it is confirmed non-DRM at that time. The current downloader never falls back automatically. |

Notes observed during capture:

- The CDN media URLs carry **no query-string signature or expiry token** and
  need **no cookies**; the player's `Origin`/`Referer` headers are sent and the
  CDN answers with CORS restricted to the Panopto player origin. Access is
  gated upstream by the Panopto session established through normal SSO.
- No Widevine / FairPlay / PlayReady / EME license requests were observed.
- The course's "personal tracing code" is a **visible overlay watermark**
  embedded in the video picture, not DRM. It remains in the downloaded file.
- The browser player calls Moodle `change_status.php` as part of normal
  playback. **The downloader does not** (see §5).

---

## 3. Why direct MP4 was selected

The `PodcastStreams` direct MP4 was chosen as the primary method for
Lesson 20 because:

1. **It is non-DRM.** No encryption tags, no key/license requests, no EME.
2. **It supports HTTP Range requests.** `Range: bytes=0-4095` returns
   `206 Partial Content` with `Content-Range` and `Accept-Ranges: bytes`.
3. **It has a known server `Content-Length`.** The total byte size is exposed
   (`194,942,071` bytes; via `Content-Range`/`Content-Length`), which makes
   resume and completeness verification exact.
4. **It downloaded successfully** in a single streaming pass.
5. **The downloaded file size exactly matched the server total**
   (194,942,071 bytes), so completeness was proven byte-for-byte.
6. **It produced a valid MP4 container** (`ftypisom … avc1mp41`; top-level
   boxes `ftyp → free → mdat → moov`, file ends exactly at EOF) with an
   **AVC/H.264 video track** (1432 px wide).
7. **The duration matched Panopto metadata:** 2400.15 s parsed from `mvhd`
   versus 2400.149 s reported by `DeliveryInfo.aspx`.
8. **It retained the visible personal tracing watermark**, preserving the
   course's traceability exactly as delivered.

Additional practical reasons: one file instead of hundreds of HLS fragments,
native seeking, and no playlist/segment reassembly logic.

---

## 4. Working downloader

**File:** `scripts/on_this_moodle/download_video.py`

**Example command (from the repository root):**

```bash
python3 scripts/on_this_moodle/download_video.py --lesson-id 84748
```

**Example command (from `scripts/on_this_moodle/`):**

```bash
python3 download_video.py --lesson-id 84748
```

Optional flags:

```bash
python3 download_video.py --lesson-id 84748 --output-dir <path>   # default: <project>/downloads
python3 download_video.py --lesson-id 84748 --max-retries 5
```

- Authentication is read from `.env` through the existing API client
  (`api_client.load_config()` / `api_client.build_session()`); process
  environment variables can supply the same names. The downloader is a thin
  layer on top of `scripts/on_this_moodle/api_client.py`.
- **It must never hardcode authentication data.** No cookie, token, `sesskey`,
  password, or OTP belongs in code.
- **Stale Panopto cookies are renewed only through the normal Moodle/Panopto
  SSO flow** (`delivery_info_with_reauth` → `panopto_sso_reauthenticate`):
  the client follows `Embed.aspx → Login.aspx → Moodle blocks/panopto/SSO.php
  → Panopto Login.aspx → CookieCheck.aspx` using the existing Moodle session,
  then writes renewed Panopto cookies back to `.env`.
- If the **Moodle** session itself expires, the automatic renewal cannot
  succeed; the user must re-authenticate in Chrome and regenerate `.env` from
  their own browser session. Never ask for credentials in chat.
- Flow of `download_video.py`:
  1. `build_session(config)` from `.env`.
  2. `moodle_embed_info(lesson_id)` → read-only Moodle AJAX lookup of the
     Panopto delivery ID (refuses if `canplay` is falsy).
  3. `delivery_info_with_reauth(delivery_id)` → `DeliveryInfo.aspx` metadata.
  4. `extract_media_sources(info)` → must yield an MP4 URL, otherwise fail.
  5. `download_file()` streams the MP4 to `<name>.mp4.part`, then
     `os.replace()` renames it to `<name>.mp4`.

Dependency: `requests` only (plus the Python standard library).

---

## 5. Downloader guarantees

Implemented and verified in `scripts/on_this_moodle/download_video.py`:

- **Streams in 256 KB chunks** (`CHUNK_SIZE = 1024 * 256`).
- **Does not load the whole video into memory** — `requests.get(..., stream=True)`
  with `iter_content(CHUNK_SIZE)` writes each chunk directly to disk.
- **Resumes from an existing `.part` file** — if `<name>.mp4.part` exists and
  is non-empty, the request carries `Range: bytes=<part size>-` and the
  response is appended.
- **Validates `Content-Range`** — a `206` response must start at the exact
  local `.part` size; mismatches, a changed remote total, or a server that
  ignores `Range` and returns `200` are detected and handled safely
  (restart from zero rather than corrupting the file). `416` is handled:
  complete `.part` is finalized; mismatched `.part` is discarded.
- **Retries timeouts, HTTP 5xx and HTTP 429 with backoff**
  (`min(2**attempt, 20)` s, default `MAX_RETRIES = 5`). Short reads are also
  resumed. `401`, `403`, `404`, `410` are **not** retried — they are fatal.
- **Rejects HTML, text, audio-only and invalid responses** — an HTML
  `Content-Type` is rejected; an audio-only `ftypM4A` file fails the video
  codec check; non-MP4 payloads without `ftyp` are rejected before the file is
  accepted. On rejection nothing is saved as `.mp4`.
- **Checks the MP4 `ftyp` header and video codec** — bytes must begin with an
  ISO-BMFF `ftyp` box (offset 4 = `ftyp`, brand not `qt  `) and the header must
  name a video sample entry (`avc1`, `avc3`, `hvc1`, `hev1`, `vp09`, `av01`,
  or `mp4v`). This is necessary because the CDN serves
  `Content-Type: application/octet-stream`, not `video/*`.
- **Uses sanitized lesson titles as filenames** — `sanitize_filename()` takes
  the Panopto `SessionName`, normalizes Unicode (NFC), converts en/em dashes to
  `-`, removes control characters and filesystem-forbidden characters
  (`<>:"/\|?*`), collapses whitespace, trims to 160 characters, and appends
  `.mp4`.
- **Uses atomic `.part` → final `.mp4` replacement** — data is only ever
  written to `<name>.mp4.part`; `os.replace()` renames it to `.mp4` after the
  transfer is complete and validated.
- **Verifies the final byte count against the server total** — the completed
  `.part` size must equal the expected total from `Content-Range` /
  `Content-Length`; short or oversized files are retried or rejected.
- **Leaves no `.part` file after success.**
- **Never calls Moodle `change_status.php`, `start=1`, or
  `moodle_playback_status()`.** The downloader only performs read-only
  metadata lookups (`emabed_info`, `DeliveryInfo.aspx`). It does not mark
  playback as started.
- **Refuses to continue if Moodle reports `canplay=0`** — raises a fatal
  error instead of attempting to work around the access decision.
- **Does not automatically fall back to HLS.** If no direct MP4 URL is
  offered, or the media server refuses it, the script prints
  `FAILED: <reason>`, exits with code 1, and stops. No other delivery method
  is tried unless the user explicitly approves it later.
- **Skips lessons already downloaded** — if the final `.mp4` exists and is
  non-empty, the lesson is reported as `skipped`.

---

## 6. Verified Lesson 20 result

| Property | Value |
|---|---|
| Lesson | 20 — M11 KN 1 HKAS 36 Impairment – Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026) |
| Moodle lesson ID | `84748` |
| Panopto delivery ID | `03565fd8-91d2-46c6-938b-b4c3006ef9b8` |
| Saved filename (in `downloads/`) | `20. M11 KN 1 HKAS 36 Impairment - Introduction, Scope, Impairment Test, Timing, Impairment Indicators, Recognition & Reversal (Individual Assets) (Dec 2026).mp4` |
| File size | **194,942,071 bytes** (exact match with server total) |
| Duration | **≈ 2400.15 seconds** (40 min 0.15 s; matches Panopto `Duration` 2400.149 s) |
| Video width | **1432 pixels** (H.264 / AVC, `avc1`) |
| Container | **Valid ISO Base Media MP4**: `ftypisom … avc1mp41`; boxes `ftyp → free → mdat → moov`; ends exactly at EOF |
| SHA-256 | `5bb51dc8a0e4ea89ecdf6fa9a203d2311e30d006d7430ab0fb6b7af8a2b92ce8` (short form `5bb51dc8…2b92ce8`) |
| Watermark | Visible personal tracing watermark retained in the picture |
| Resume test | **Succeeded** from a seeded 5 MB `.part` file: the downloader requested only the remaining 189,942,071 bytes; the resumed file's SHA-256 matched the original exactly; no `.part` remained |

Log of the run: `downloads/download-lesson20.log`.

---

## 7. Current project structure

```text
moodle-video-project/
├── Moodle_Video_Downloader_Methodology.md   ← this document
├── downloads/                               ← output directory (default)
│   ├── 20. M11 KN 1 … (Individual Assets) (Dec 2026).mp4
│   └── download-lesson20.log
├── scripts/
│   └── on_this_moodle/
│       ├── api_client.py                    ← Moodle/Panopto API client (auth + metadata)
│       ├── download_video.py                ← direct-MP4 streaming downloader
│       ├── README.md                        ← usage notes for the client and downloader
│       ├── .env                             ← SECRET FILE — never commit or share
│       ├── .env.example                     ← placeholder variable names only
│       └── .gitignore                       ← ignores .env
├── rae-run*.log / rae-run*.ndjson / rae-run.pid   ← capture-session artifacts from discovery
```

| Path | Purpose |
|---|---|
| `scripts/on_this_moodle/api_client.py` | Pure-`requests` client for the Moodle→Panopto chain: `load_config`, `build_session`, `moodle_embed_info`, `moodle_panopto_sso`, `panopto_delivery_info`, `panopto_create_invocation`, `panopto_sso_reauthenticate`, `persist_refreshed_credentials`, `delivery_info_with_reauth`, `extract_media_sources`, `inspect_manifest_encryption`. Loads credentials from `.env` / environment only. Contains `moodle_playback_status()` (the `change_status.php` call) for completeness of the discovered API surface, but **the downloader never calls it**. |
| `scripts/on_this_moodle/download_video.py` | The working direct-MP4 downloader. Resolves one lesson to its Panopto delivery, fetches `DeliveryInfo.aspx` metadata, selects the direct MP4, streams it to `.part` with resume/retries/validation, and atomically renames it to `.mp4`. No HLS fallback. |
| `scripts/on_this_moodle/README.md` | Human-readable usage notes: discovered API surface, auth/renewal behavior, delivery findings, downloader behavior. |
| `scripts/on_this_moodle/.env` | **SECRET FILE.** Holds the user's captured Moodle and Panopto session cookies/tokens (`KAPLAN_MOODLE_SESSION`, `KAPLAN_MOODLE_ID1`, `KAPLAN_MOODLE_SESSKEY`, `KAPLAN_PANOPTO_ASPXAUTH`, `KAPLAN_PANOPTO_CSRF_TOKEN`, `KAPLAN_PANOPTO_USERSETTINGS`, `KAPLAN_PANOPTO_SANDBOX_COOKIE`) plus non-secret IDs (`KAPLAN_LESSON_ID`, `KAPLAN_DELIVERY_ID`). File mode `600`. **Must never be committed, copied into a shared archive, pasted into chat, or transferred publicly.** Regenerate from a fresh authorized browser session when expired. |
| `scripts/on_this_moodle/.gitignore` | Contains `.env`, so lane-level `git init` cannot stage the secret file. |
| `downloads/` | Default output directory (`DEFAULT_OUT_DIR`, resolved via `pathlib`) for finished `.mp4` files and the lesson 20 log. Override with `--output-dir`. |

> `.env` is the only place secret session values should ever live.
> `.env.example` lists variable names with placeholder text and may be shared.

---

## 8. Future bulk-download methodology

Not yet built. Only Lesson 20 has been downloaded. When approved, the bulk flow
should be:

1. **Obtain the course lesson list** with lesson IDs and titles from the
   authorized Moodle course page or an officially available Moodle course API
   (e.g. the course's `mod/kaplanvideo` instances, or `core_course_get_contents`
   through the normal Moodle web service/session). Save it to a reviewable
   file (e.g. `lesson_manifest.json`/`.csv`) before downloading anything.
2. **Review and approve the list** — the user checks lesson IDs, titles, and
   order before any bulk download starts.
3. **Resolve every lesson ID to its Panopto delivery ID** through the normal
   Moodle endpoint (`local_kaplanaccesscontrol_emabed_info`). Respect
   `canplay`; skip and report any lesson where it is not permitted.
4. **Retrieve `DeliveryInfo.aspx`** for each authorized lesson (renewing the
   Panopto session through normal Moodle SSO as needed). If renewal fails with
   401/403, stop and tell the user to refresh their own session.
5. **Prefer direct MP4 only** (`PodcastStreams` mp4 URL). Never auto-switch to
   HLS.
6. **Skip duplicates / already-done lessons** using a combination of:
   lesson ID, Panopto delivery ID, media URL, server file size, and/or SHA-256
   of the finished file. Existing non-empty `.mp4` for the same lesson is
   skipped.
7. **Preserve lesson number and title in filenames** using the existing
   `sanitize_filename()` so ordering is stable and names stay clean.
8. **Resume interrupted downloads** via the existing `.part` + `Range` logic.
9. **Produce a success/failure report** (e.g. `downloads/report.json` and/or
   `.csv` with lesson ID, title, status, path, bytes, SHA-256, error reason,
   timestamp) so partial runs are auditable.
10. **Stop on 401, 403, 404, `canplay=0`, DRM, signed access, or any other
    access restriction** — record it in the report and do not work around it.
11. **Never bypass restrictions.** No DRM handling, no CAPTCHA solving, no
    forging of tokens, no signed-URL manipulation, no access-control overrides.
12. Test on one lesson first after any change, then ask for confirmation before
    a full-course run.

---

## 9. Mac-to-Windows portability plan

The current code was written and tested on macOS; the steps below make the
move to Windows safe and keep secret material out of transit.

### Code portability requirements

- Use `pathlib.Path` for all paths (already done in `download_video.py`:
  `ENV_PATH = Path(__file__).resolve().with_name(".env")`,
  `DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent.parent / "downloads"`).
- No reliance on `/Users/...`, `/tmp/...`, macOS-only commands (`open`,
  `stat -f`, `shasum`), or shell-specific syntax. Python code only.
- Require **Python 3.11+** (the code uses `from __future__ import annotations`,
  built-in generics, and `X | None` types).
- Dependencies: only `requests`. Record it in a `requirements.txt` at the
  project root containing:

  ```text
  requests
  ```

### Windows setup (PowerShell or cmd)

```bat
cd path\to\moodle-video-project
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

### Copying the project without exposing `.env`

- Copy the project **excluding `.env`** — for example `git archive` (if not
  tracked), `robocopy` with `/XF .env`, or a zip that omits `.env`, `.git`,
  `__pycache__`, and any `downloads/`.
- Never put `.env` in OneDrive/Dropbox/email/chat/git for transfer.
- `.env.example` (placeholders only) may be copied.
- On Windows, create a **new `.env`** beside `scripts\on_this_moodle\api_client.py`
  from the user's **own fresh, authorized Moodle session**: sign in to Moodle
  manually in the browser on the Windows machine, complete any login/OTP
  there, and populate the variable names listed in `.env.example` from that
  own browser session (or set them as user environment variables). Do not
  blindly copy old cookies from the Mac: they are machine-independent bearer
  secrets, may be expired, and should not be moved around.
- Keep the Windows `.env` out of version control and restrict its file
  permissions to the user.
- Never ask the user to paste cookies, tokens, passwords, or OTPs into chat;
  the user writes them directly into `.env`.

### Running on Windows

```bat
python scripts\on_this_moodle\download_video.py --lesson-id 84748
```

- **Use a configurable download directory rather than hardcoded paths**:
  `--output-dir D:\Videos\Course 2511` (default is `<project>\downloads`).
- Sanitized filenames are already cross-platform (no `<>:"/\|?*`); en-dashes
  become `-`, whitespace collapses.
- `os.replace()` is atomic on the same NTFS volume; keep `.part` and final
  `.mp4` in the same `--output-dir` (the script does this automatically).

---

## 10. OpenCode / DeepSeek continuation plan

A future OpenCode session (especially on Windows) must:

1. **Read this Markdown document first** (`Moodle_Video_Downloader_Methodology.md`)
   and the `scripts/on_this_moodle/README.md` before doing anything.
2. **Inspect the existing scripts** (`api_client.py`, `download_video.py`,
   `.env.example`, `.gitignore`) **before changing anything**; do not assume
   their contents.
3. **Preserve the direct-MP4-first design.** MP4 from `PodcastStreams` is the
   primary and only implemented method. HLS only if the user explicitly
   approves it and it is confirmed non-DRM.
4. **Do not rewrite working authentication logic unnecessarily** — reuse
   `load_config`, `build_session`, `moodle_embed_info`,
   `delivery_info_with_reauth`, `extract_media_sources`, `download_file`,
   `sanitize_filename`.
5. **Test one lesson before any bulk downloading** (e.g. Lesson 20, or verify
   against the already-downloaded file with a skip/checksum check).
6. **Ask for confirmation before starting a full-course download** — the
   reviewed lesson list must be approved first.
7. **Do not use subagents unless necessary**; keep operations in the main
   session and in read-only checks where possible.
8. **Never request that the user paste passwords, OTPs, cookies, or tokens
   into chat.** Ask the user to complete login/OTP in their browser and write
   session values into their own local `.env`.
9. **Stop and report** on `401`, `403`, `404`, `canplay=0`, DRM indicators
   (`#EXT-X-KEY`, EME/Widevine/FairPlay license requests), signed/tokenized
   access restrictions, or any blocked download. Do not attempt workarounds.
10. **Keep secrets out of output**: no `.env` contents, cookies, tokens, or
    full signed/private URLs in logs, reports, docs, or commits.
11. **Record results** (paths, byte sizes, SHA-256, statuses) in a report file
    under `downloads/` when doing multi-lesson runs.

---

## Next Approved Task

Build a **safe course-lesson enumerator** that first discovers the authorized
`kaplanvideo` lesson IDs and titles from the authorized Moodle course page
(course `2511`, `https://elearn.kaplan.com.hk/course/view.php?id=2511`) or an
officially available Moodle course API, and writes them to a reviewable list.

- The enumerator must be **read-only**: it must not download any video, must
  not call `change_status.php` / `start=1`, and must not mark playback as
  started.
- It must reuse the existing `.env` session through `api_client` and respect
  Moodle's access decisions (`canplay`).
- It must **not** download the full course until the enumerated lesson list
  (lesson IDs, titles, order) is reviewed and **explicitly approved** by the
  user.
- Only after approval: extend the downloader to iterate the approved list,
  prefer direct MP4 only, skip duplicates via lesson ID / delivery ID / URL /
  size / SHA-256, preserve lesson number and title in filenames, resume
  interrupted downloads, produce a success/failure report, and stop on any
  access restriction or DRM/signed-access indicator.
