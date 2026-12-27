#!/usr/bin/env python3
"""Download one Moodle/Panopto lesson as a direct MP4 (no HLS fallback).

Auth comes only from ``.env`` (or process environment) via ``api_client``:
Moodle/Panopto cookies are loaded there, and a stale Panopto session is renewed
through the normal Moodle <-> Panopto SSO redirect.  Nothing is hardcoded.

This module deliberately does NOT call Moodle's ``change_status.php``: it never
marks playback as started.  It only reads the existing lesson -> Panopto
delivery mapping and the Panopto DeliveryInfo metadata.

The download itself:
  * streams directly to ``<name>.mp4.part`` (never buffered in memory),
  * resumes with ``Range: bytes=<part size>-`` and validates ``Content-Range``,
  * validates the ISO-BMFF ``ftyp`` header + video codec before writing,
  * retries transient network failures (timeouts, 5xx, 429, short reads),
  * renames ``.part`` -> ``.mp4`` only once the byte count matches the server.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import requests

from api_client import (
    AuthenticationError,
    KaplanApiError,
    PANOPTO_BASE,
    build_session,
    delivery_info_with_reauth,
    extract_media_sources,
    load_config,
    moodle_embed_info,
)

DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent.parent / "downloads"
CHUNK_SIZE = 1024 * 256
PROBE_BYTES = 4096
CONNECT_TIMEOUT = 20
READ_TIMEOUT = 90
MAX_RETRIES = 5

# Video sample-entry fourccs that identify an MP4 as carrying video, not audio/book.
VIDEO_FOURCCS = (b"avc1", b"avc3", b"hvc1", b"hev1", b"vp09", b"av01", b"mp4v")
CDN_HEADERS = {
    "Origin": PANOPTO_BASE,
    "Referer": f"{PANOPTO_BASE}/",
    "Accept": "*/*",
}


class DownloadError(RuntimeError):
    """Fatal download problem; the caller must stop (no method switch)."""


class NotVideoError(DownloadError):
    """The server offered something that is not an MP4 video."""


# --------------------------------------------------------------------------- #
# filename
# --------------------------------------------------------------------------- #
def sanitize_filename(title: str, *, max_len: int = 160) -> str:
    """Turn a lesson/session title into a clean cross-platform .mp4 filename."""
    name = unicodedata.normalize("NFC", title or "").strip()
    name = re.sub(r"[\u2013\u2014\u2212]", "-", name)          # en/em dash -> hyphen
    name = re.sub(r"[\x00-\x1f\x7f]", " ", name)               # control chars
    name = re.sub(r'[<>:"/\\|?*]', "-", name)                  # forbidden on macOS/Windows
    name = re.sub(r"-\s*-+", "-", name)
    name = re.sub(r"\s+", " ", name)
    name = re.sub(r"\s+,", ",", name)
    name = re.sub(r",{2,}", ",", name)
    name = name.strip(" .")
    if len(name) > max_len:
        name = name[:max_len].rstrip(" .,-")
    return f"{name}.mp4"


# --------------------------------------------------------------------------- #
# content validation
# --------------------------------------------------------------------------- #
def looks_like_mp4_video(head: bytes) -> bool:
    """True when ``head`` begins with an ISO-BMFF ftyp box naming a video codec."""
    if len(head) < 12 or head[4:8] != b"ftyp":
        return False
    brand = head[8:12]
    if brand == b"qt  ":  # QuickTime movie, not the MP4 we expect
        return False
    return any(fourcc in head[:PROBE_BYTES] for fourcc in VIDEO_FOURCCS)


def _total_from_content_range(value: str | None) -> tuple[int, int, int] | None:
    """Parse ``bytes start-end/total`` -> (start, end, total)."""
    if not value:
        return None
    m = re.match(r"\s*bytes\s+(\d+)-(\d+)/(\d+|\*)\s*$", value)
    if not m:
        return None
    total = int(m.group(3)) if m.group(3) != "*" else -1
    return int(m.group(1)), int(m.group(2)), total


# --------------------------------------------------------------------------- #
# lesson resolution (read-only metadata, no playback status calls)
# --------------------------------------------------------------------------- #
def resolve_lesson_mp4(
    session: requests.Session, config: dict[str, str], lesson_id: str | None = None
) -> dict[str, Any]:
    """Resolve a Moodle lesson to its Panopto direct-MP4 URL.

    Returns ``{"lesson_id", "delivery_id", "title", "mp4_url", "sources"}``.
    Raises ``DownloadError`` when the lesson offers no direct MP4.
    """
    lesson_id = str(lesson_id or config.get("KAPLAN_LESSON_ID") or "")
    if not lesson_id:
        raise DownloadError("No lesson id: pass --lesson-id or set KAPLAN_LESSON_ID in .env")
    delivery_id = config.get("KAPLAN_DELIVERY_ID") or ""
    sesskey = config.get("KAPLAN_MOODLE_SESSKEY") or ""
    if sesskey:
        embed = moodle_embed_info(session, lesson_id, sesskey)
        if str(embed.get("canplay", "1")) in ("0", "False", "false"):
            raise DownloadError(
                f"Moodle reports canplay=0 for lesson {lesson_id}; refusing to bypass access control"
            )
        delivery_id = embed.get("session") or delivery_id
    if not delivery_id:
        raise DownloadError(f"Could not resolve a Panopto delivery id for lesson {lesson_id}")

    info = delivery_info_with_reauth(session, delivery_id, config)
    sources = extract_media_sources(info)
    mp4_urls = sources.get("mp4_podcast_urls") or []
    if not mp4_urls:
        raise DownloadError(
            f"Lesson {lesson_id} (delivery {delivery_id}) exposes no direct MP4 stream; "
            "stopping without switching to HLS"
        )
    title = sources.get("session_name") or f"lesson-{lesson_id}"
    return {
        "lesson_id": lesson_id,
        "delivery_id": delivery_id,
        "title": title,
        "mp4_url": mp4_urls[0],
        "sources": sources,
    }


# --------------------------------------------------------------------------- #
# download
# --------------------------------------------------------------------------- #
def _sleep_backoff(attempt: int) -> None:
    time.sleep(min(2 ** attempt, 20))


def download_file(
    session: requests.Session,
    url: str,
    part_path: Path,
    *,
    max_retries: int = MAX_RETRIES,
    log=print,
) -> tuple[int, int]:
    """Stream ``url`` into ``part_path`` with resume + retries.

    Returns ``(bytes_written_this_call, final_total_size)``.  ``part_path`` is
    left complete and validated; the caller renames it.
    """
    part_path.parent.mkdir(parents=True, exist_ok=True)
    expected_total: int | None = None
    bytes_this_call = 0
    attempt = 0

    while True:
        attempt += 1
        existing = part_path.stat().st_size if part_path.exists() else 0

        # Validate what is already on disk before appending to it.
        if existing > 0:
            with part_path.open("rb") as fh:
                if not looks_like_mp4_video(fh.read(PROBE_BYTES)):
                    part_path.unlink()
                    existing = 0
                    log("Existing .part is not an MP4 video; restarting from zero")

        headers = dict(CDN_HEADERS)
        if existing > 0:
            headers["Range"] = f"bytes={existing}-"

        try:
            response = session.get(
                url, headers=headers, stream=True, timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
            )
        except requests.RequestException as exc:
            if attempt > max_retries:
                raise DownloadError(f"Network error after {attempt} attempts: {exc}") from exc
            log(f"Network error ({exc}); retry {attempt}/{max_retries}")
            _sleep_backoff(attempt)
            continue

        with response:
            status = response.status_code
            if status in (401, 403, 404, 410):
                raise DownloadError(f"Media server refused the direct MP4: HTTP {status}")
            if status == 416:
                meta = _total_from_content_range(response.headers.get("Content-Range"))
                total = meta[2] if meta else -1
                if existing > 0 and total == existing:
                    return bytes_this_call, existing  # already complete
                log("HTTP 416 with mismatched .part; restarting from zero")
                part_path.unlink(missing_ok=True)
                attempt -= 1
                continue
            if status == 429 or status >= 500:
                if attempt > max_retries:
                    raise DownloadError(f"Media server returned HTTP {status} after {attempt} attempts")
                log(f"HTTP {status}; retry {attempt}/{max_retries}")
                _sleep_backoff(attempt)
                continue
            if status not in (200, 206):
                raise DownloadError(f"Unexpected HTTP {status} from media server")
            if "text/html" in (response.headers.get("Content-Type") or "").lower():
                raise NotVideoError("Media server returned HTML, not a video")

            mode = "wb"
            if status == 206:
                meta = _total_from_content_range(response.headers.get("Content-Range"))
                if not meta:
                    raise DownloadError("206 response without a parseable Content-Range")
                start, _end, total = meta
                if existing == 0 or start != existing:
                    raise DownloadError(
                        f"Content-Range starts at {start} but local .part has {existing} bytes"
                    )
                if expected_total is not None and total not in (-1, expected_total):
                    raise DownloadError("Remote file size changed between resume attempts")
                if total != -1:
                    expected_total = total
                mode = "ab"
            else:  # 200: server ignored Range or we asked from zero
                if existing > 0:
                    log("Server ignored Range and returned 200; restarting from zero")
                    existing = 0
                length = response.headers.get("Content-Length")
                if length and length.isdigit():
                    expected_total = int(length)

            try:
                # First chunk is always validated (for a fresh file it is the ftyp header).
                chunks = response.iter_content(CHUNK_SIZE)
                first = True
                with part_path.open(mode) as out:
                    for chunk in chunks:
                        if not chunk:
                            continue
                        if first:
                            first = False
                            if existing == 0:
                                if not looks_like_mp4_video(chunk):
                                    out.close()
                                    part_path.unlink(missing_ok=True)
                                    raise NotVideoError(
                                        "Response does not start with an MP4 video header "
                                        f"(ftyp): {chunk[:16]!r}"
                                    )
                            else:
                                # resumed: confirm the file head already on disk is MP4
                                with part_path.open("rb") as chk:
                                    if not looks_like_mp4_video(chk.read(PROBE_BYTES)):
                                        raise NotVideoError("Existing .part is not an MP4 video")
                        out.write(chunk)
                        bytes_this_call += len(chunk)
                        existing += len(chunk)
            except NotVideoError:
                raise
            except requests.RequestException as exc:
                if attempt > max_retries:
                    raise DownloadError(
                        f"Transfer interrupted after {attempt} attempts at {existing} bytes: {exc}"
                    ) from exc
                log(f"Transfer interrupted at {existing} bytes ({exc}); resuming")
                _sleep_backoff(attempt)
                continue

        # Stream ended. Check completeness.
        on_disk = part_path.stat().st_size if part_path.exists() else 0
        if expected_total is not None and on_disk < expected_total:
            if attempt > max_retries:
                raise DownloadError(
                    f"Short read: {on_disk} of {expected_total} bytes after {attempt} attempts"
                )
            log(f"Short read ({on_disk}/{expected_total} bytes); resuming")
            _sleep_backoff(attempt)
            continue
        if expected_total is not None and on_disk > expected_total:
            raise DownloadError(f"Local .part is larger than expected ({on_disk}>{expected_total})")
        return bytes_this_call, on_disk


def download_lesson(
    config: dict[str, str],
    *,
    lesson_id: str | None = None,
    output_dir: Path = DEFAULT_OUT_DIR,
    max_retries: int = MAX_RETRIES,
    log=print,
) -> dict[str, Any]:
    """Resolve and download one lesson's direct MP4. Returns a result dict."""
    session = build_session(config)
    lesson = resolve_lesson_mp4(session, config, lesson_id)
    filename = sanitize_filename(lesson["title"])
    final_path = output_dir / filename
    part_path = output_dir / f"{filename}.part"

    if final_path.exists() and final_path.stat().st_size > 0:
        log(f"Already downloaded, skipping: {final_path}")
        return {"status": "skipped", "path": str(final_path), **lesson}

    log(f"Downloading lesson {lesson['lesson_id']}: {filename}")
    bytes_written, total = download_file(
        session, lesson["mp4_url"], part_path, max_retries=max_retries, log=log
    )
    os.replace(part_path, final_path)
    log(f"Completed: {final_path} ({total} bytes)")
    return {
        "status": "ok",
        "path": str(final_path),
        "bytes": total,
        "bytes_this_call": bytes_written,
        **lesson,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download one Moodle/Panopto lesson as direct MP4")
    parser.add_argument("--lesson-id", help="Moodle kaplanvideo lesson id (default: KAPLAN_LESSON_ID)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--max-retries", type=int, default=MAX_RETRIES)
    args = parser.parse_args(argv)

    config = load_config()
    if not config.get("KAPLAN_MOODLE_SESSION") and not config.get("KAPLAN_PANOPTO_ASPXAUTH"):
        print("Missing Moodle/Panopto session in .env", file=sys.stderr)
        return 1
    try:
        result = download_lesson(
            config,
            lesson_id=args.lesson_id,
            output_dir=args.output_dir,
            max_retries=args.max_retries,
        )
    except (DownloadError, AuthenticationError, KaplanApiError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    summary = {k: v for k, v in result.items() if k != "sources"}
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
