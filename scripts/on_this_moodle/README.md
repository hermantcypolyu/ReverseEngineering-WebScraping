# Kaplan e-Learning -> Panopto Media Discovery Client

Production Python (`requests`) client for the API calls behind a Kaplan Moodle
`kaplanvideo` lesson. It discovers the Panopto delivery metadata and media URLs
for one lesson (default: lesson 20, `id=84748`), with automatic SSO renewal.
**It does not download any video.**

## Setup

Zero configuration: credentials are in `.env` beside `api_client.py`. See
`.env.example` for variable names and placeholders. No extra dependencies beyond
`requests`:

```bash
python api_client.py
```

## Discovered API surface

| Call | Method / URL | Purpose |
| --- | --- | --- |
| Moodle embed info | `POST https://elearn.kaplan.com.hk/lib/ajax/service.php?sesskey=<sesskey>&info=local_kaplanaccesscontrol_emabed_info` | Resolves Moodle lesson ID to Panopto delivery UUID and access flags |
| Moodle access control | `POST https://elearn.kaplan.com.hk/local/kaplanaccesscontrol/change_status.php` | Playback start/heartbeat (`id`, `start`) |
| Moodle -> Panopto SSO | `GET https://elearn.kaplan.com.hk/blocks/panopto/SSO.php?...` | Exchanges Moodle session for a Panopto `authCode` |
| Panopto SSO login | `GET https://kaplan.ap.panopto.com/Panopto/Pages/Auth/Login.aspx?...` | Issues `.ASPXAUTH`, `csrfToken`, `UserSettings`, `sandboxCookie` |
| Panopto delivery info | `POST https://kaplan.ap.panopto.com/Panopto/Pages/Viewer/DeliveryInfo.aspx` | Returns HLS master/variant and MP4 podcast URLs |
| Panopto invocation | `POST https://kaplan.ap.panopto.com/Panopto/Services/Data.svc/CreateInvocation` | Logs a playback invocation |

## Authentication & automatic renewal

- Moodle: `MoodleSession` (and `MOODLEID1_`) cookies, plus `sesskey` for AJAX calls.
- Panopto: `.ASPXAUTH`, `csrfToken`, `UserSettings`, `sandboxCookie` cookies;
  `x-csrf-token` header equals the (already URL-encoded) `csrfToken` cookie value.
- On 401/403 from Panopto, `delivery_info_with_reauth` replays the browser's
  `Embed.aspx -> Login.aspx -> Moodle SSO.php -> Login.aspx -> CookieCheck.aspx`
  redirect chain with the Moodle session cookie, then writes renewed Panopto
  cookies back to `.env`.

All secret values live only in `.env` (which is gitignored); `.env.example` shows
placeholders.

## Delivery findings for lesson 20

- Embedded **Panopto** player (`kaplan.ap.panopto.com`, instance `ELEARN`,
  delivery `03565fd8-91d2-46c6-938b-b4c3006ef9b8`).
- **Non-DRM HLS**: `master.panobf2` -> three `index.panobf2` variants ->
  `fragmented.panobf1` fetched with HTTP `Range` (`206`) requests by `hls.js`;
  codecs `avc1.4d002a` + `mp4a.40.2`, no `#EXT-X-KEY` / `#EXT-X-SESSION-KEY`.
- Also exposes a direct **MP4** podcast stream (`*.panobf1`).
- Media URLs have **no query-string signature or token**; CloudFront CORS allows
  `https://kaplan.ap.panopto.com` only, and no cookies are sent to the CDN.
- No Widevine / FairPlay / EME license requests observed.

## Direct-MP4 downloader (`download_video.py`)

Downloads one lesson's direct MP4 podcast stream (no HLS fallback) into
`<project>/downloads/` with a sanitized lesson-title filename.

```bash
python download_video.py --lesson-id 84748            # or omit --lesson-id to use KAPLAN_LESSON_ID
python download_video.py --lesson-id 84748 --output-dir /path/to/dir
```

Behaviour:

- Auth only from `.env` / process environment (via `api_client.load_config`); a
  stale Panopto session is renewed through the normal Moodle SSO redirect and
  written back to `.env`. No cookies or tokens live in the code.
- Never calls Moodle `change_status.php` and never marks playback as started.
- Resolves lesson -> Panopto delivery -> `DeliveryInfo.aspx` -> `PodcastStreams` MP4
  URL; stops with `FAILED: ...` if no MP4 is offered (does not switch to HLS).
- Streams to `<name>.mp4.part`, resumes with `Range: bytes=<size>-`, validates
  `Content-Range`, retries transient failures (timeouts, 5xx, 429, short reads),
  and renames to `.mp4` only after the byte count matches the server total.
- Verifies the response is video (`ftyp` header with a video codec) before
  writing; rejects HTML/JSON error pages and non-MP4 content.
- Skips lessons whose final `.mp4` already exists.

## Programmatic usage

```python
from api_client import (
    build_session, delivery_info_with_reauth, extract_media_sources, load_config,
    moodle_embed_info, moodle_playback_status,
)

cfg = load_config()
session = build_session(cfg)
embed = moodle_embed_info(session, cfg["KAPLAN_LESSON_ID"], cfg["KAPLAN_MOODLE_SESSKEY"])
moodle_playback_status(session, cfg["KAPLAN_LESSON_ID"])
info = delivery_info_with_reauth(session, embed["session"], cfg)
print(extract_media_sources(info))
```
