#!/usr/bin/env python3
"""Client for Kaplan e-Learning (Moodle) -> Panopto media delivery metadata.

This client reproduces the API calls used to discover and authorise a Panopto
video embedded in a Kaplan Moodle lesson. It is intentionally metadata-only:
it never downloads video segments.

Credentials are read from ``.env`` beside this file (see ``.env.example``).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import requests

MOODLE_BASE = "https://elearn.kaplan.com.hk"
PANOPTO_BASE = "https://kaplan.ap.panopto.com"
PANOPTO_HOST = "kaplan.ap.panopto.com"
MOODLE_HOST = "elearn.kaplan.com.hk"

ENV_PATH = Path(__file__).resolve().with_name(".env")
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"
)


class KaplanApiError(RuntimeError):
    """Base error for Kaplan/Panopto API failures."""


class AuthenticationError(KaplanApiError):
    """Raised when Moodle or Panopto session credentials are no longer valid."""


def load_config(path: Path = ENV_PATH) -> dict[str, str]:
    """Load NAME=value pairs from ``.env``; process env fills only missing names."""
    config: dict[str, str] = {}
    if path.exists():
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            config[name.strip()] = value.strip()
    for name in (
        "KAPLAN_MOODLE_SESSION",
        "KAPLAN_MOODLE_ID1",
        "KAPLAN_MOODLE_SESSKEY",
        "KAPLAN_PANOPTO_ASPXAUTH",
        "KAPLAN_PANOPTO_CSRF_TOKEN",
        "KAPLAN_PANOPTO_USERSETTINGS",
        "KAPLAN_PANOPTO_SANDBOX_COOKIE",
        "KAPLAN_LESSON_ID",
        "KAPLAN_DELIVERY_ID",
    ):
        if name not in config and os.environ.get(name) is not None:
            config[name] = os.environ[name]
    return config


def build_session(config: dict[str, str]) -> requests.Session:
    """Create a requests Session preloaded with the captured Moodle/Panopto cookies."""
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept-Language": "zh-HK,zh;q=0.9,en-HK;q=0.8,en;q=0.7",
        }
    )
    if config.get("KAPLAN_MOODLE_SESSION"):
        session.cookies.set(
            "MoodleSession", config["KAPLAN_MOODLE_SESSION"], domain=MOODLE_HOST, path="/"
        )
    if config.get("KAPLAN_MOODLE_ID1"):
        session.cookies.set(
            "MOODLEID1_", config["KAPLAN_MOODLE_ID1"], domain=MOODLE_HOST, path="/"
        )
    for env_name, cookie_name in (
        ("KAPLAN_PANOPTO_ASPXAUTH", ".ASPXAUTH"),
        ("KAPLAN_PANOPTO_CSRF_TOKEN", "csrfToken"),
        ("KAPLAN_PANOPTO_USERSETTINGS", "UserSettings"),
        ("KAPLAN_PANOPTO_SANDBOX_COOKIE", "sandboxCookie"),
    ):
        if config.get(env_name):
            session.cookies.set(cookie_name, config[env_name], domain=PANOPTO_HOST, path="/")
    csrf = config.get("KAPLAN_PANOPTO_CSRF_TOKEN")
    if csrf:
        session.headers["x-csrf-token"] = csrf
    return session


def _check(response: requests.Response, *, allow_auth_error: bool = False) -> None:
    if response.status_code in (401, 403) and allow_auth_error:
        raise AuthenticationError(f"{response.url} returned {response.status_code}")
    if not response.ok:
        raise KaplanApiError(f"{response.url} returned {response.status_code}: {response.text[:300]}")


def moodle_embed_info(
    session: requests.Session, lesson_id: str, sesskey: str
) -> dict[str, Any]:
    """POST Moodle's AJAX service to resolve a kaplanvideo lesson to its Panopto delivery.

    Endpoint: ``/lib/ajax/service.php?sesskey=<sesskey>&info=local_kaplanaccesscontrol_emabed_info``
    """
    url = f"{MOODLE_BASE}/lib/ajax/service.php"
    payload = [
        {
            "index": 0,
            "methodname": "local_kaplanaccesscontrol_emabed_info",
            "args": {"id": str(lesson_id)},
        }
    ]
    headers = {
        "x-requested-with": "XMLHttpRequest",
        "content-type": "application/json",
        "referer": f"{MOODLE_BASE}/mod/kaplanvideo/view.php?id={lesson_id}",
        "origin": MOODLE_BASE,
    }
    response = session.post(
        url,
        params={"sesskey": sesskey, "info": "local_kaplanaccesscontrol_emabed_info"},
        json=payload,
        headers=headers,
    )
    _check(response, allow_auth_error=True)
    try:
        result = json.loads(response.text)[0]
    except (ValueError, IndexError, KeyError) as exc:
        raise KaplanApiError(f"Unexpected Moodle embed info response: {response.text[:300]}") from exc
    if result.get("error") or not result.get("data"):
        raise AuthenticationError(f"Moodle denied embed info for lesson {lesson_id}: {result}")
    return result["data"]


def moodle_playback_status(
    session: requests.Session, lesson_id: str, start: bool = True
) -> dict[str, Any]:
    """POST ``/local/kaplanaccesscontrol/change_status.php`` (playback access control)."""
    url = f"{MOODLE_BASE}/local/kaplanaccesscontrol/change_status.php"
    headers = {
        "x-requested-with": "XMLHttpRequest",
        "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
        "referer": f"{MOODLE_BASE}/mod/kaplanvideo/view.php?id={lesson_id}",
        "origin": MOODLE_BASE,
    }
    response = session.post(
        url, data={"id": str(lesson_id), "start": "1" if start else "0"}, headers=headers
    )
    _check(response, allow_auth_error=True)
    try:
        return json.loads(response.text)
    except ValueError as exc:
        raise KaplanApiError(f"Unexpected change_status response: {response.text[:300]}") from exc


def moodle_panopto_sso(
    session: requests.Session,
    auth_code: str,
    server_name: str = PANOPTO_HOST,
    expiration: str = "",
    callback_url: str = "",
) -> str:
    """GET Moodle's ``/blocks/panopto/SSO.php``; returns the Panopto login Location URL.

    This is the Moodle -> Panopto SSO hop that exchanges the Moodle session for a
    Panopto authCode (and ultimately the ``.ASPXAUTH`` / ``csrfToken`` cookies).
    """
    url = f"{MOODLE_BASE}/blocks/panopto/SSO.php"
    response = session.get(
        url,
        params={
            "action": "",
            "authCode": auth_code,
            "serverName": server_name,
            "expiration": expiration,
            "callbackURL": callback_url,
        },
        headers={"referer": f"{PANOPTO_BASE}/"},
        allow_redirects=False,
    )
    _check(response, allow_auth_error=True)
    location = response.headers.get("location", "")
    if not location:
        raise AuthenticationError("Moodle Panopto SSO returned no redirect location")
    return location


def panopto_delivery_info(session: requests.Session, delivery_id: str) -> dict[str, Any]:
    """POST ``/Panopto/Pages/Viewer/DeliveryInfo.aspx`` to obtain stream manifests.

    Requires Panopto's ``.ASPXAUTH`` and ``csrfToken`` cookies plus the matching
    ``x-csrf-token`` header (the cookie value is already URL-encoded).
    """
    url = f"{PANOPTO_BASE}/Panopto/Pages/Viewer/DeliveryInfo.aspx"
    headers = {
        "x-csrf-token": session.cookies.get("csrfToken", "") or session.headers.get("x-csrf-token", ""),
        "content-type": "application/x-www-form-urlencoded;charset=UTF-8",
        "origin": PANOPTO_BASE,
        "referer": (
            f"{PANOPTO_BASE}/Panopto/Pages/Embed.aspx?id={delivery_id}"
            "&remoteEmbed=true&remoteHost=https%3A%2F%2Felearn.kaplan.com.hk"
            "&embedApiId=player&interactivity=none&showtitle=false"
            "&offerviewer=false&instance=ELEARN"
        ),
        "accept": "*/*",
    }
    data = {
        "deliveryId": delivery_id,
        "isLiveNotes": "false",
        "refreshAuthCookie": "false",
        "isActiveBroadcast": "false",
        "isEditing": "false",
        "isKollectiveAgentInstalled": "false",
        "isEmbed": "true",
        "responseType": "json",
    }
    response = session.post(url, data=data, headers=headers)
    _check(response, allow_auth_error=True)
    try:
        info = json.loads(response.text)
    except ValueError as exc:
        raise KaplanApiError(f"DeliveryInfo returned non-JSON: {response.text[:300]}") from exc
    if not info.get("Delivery", {}).get("Streams"):
        raise AuthenticationError(f"DeliveryInfo has no playable streams for {delivery_id}")
    return info


def panopto_create_invocation(session: requests.Session, delivery_id: str) -> dict[str, Any]:
    """POST ``/Panopto/Services/Data.svc/CreateInvocation`` to log a playback start."""
    url = f"{PANOPTO_BASE}/Panopto/Services/Data.svc/CreateInvocation"
    response = session.post(
        url,
        json={"deliveryId": delivery_id, "invocationType": 128},
        headers={
            "x-csrf-token": session.cookies.get("csrfToken", "") or session.headers.get("x-csrf-token", ""),
            "content-type": "application/json",
            "origin": PANOPTO_BASE,
            "referer": f"{PANOPTO_BASE}/Panopto/Pages/Embed.aspx?id={delivery_id}",
        },
    )
    _check(response, allow_auth_error=True)
    return json.loads(response.text)


def panopto_sso_reauthenticate(session: requests.Session, delivery_id: str) -> None:
    """Re-run the automatic Moodle <-> Panopto SSO bounce to renew Panopto cookies.

    Requests follows: Embed.aspx -> Login.aspx -> Moodle SSO.php ->
    Panopto Login.aspx (sets .ASPXAUTH / csrfToken / UserSettings) ->
    CookieCheck.aspx (sets sandboxCookie) -> Embed.aspx.
    """
    embed_url = (
        f"{PANOPTO_BASE}/Panopto/Pages/Embed.aspx"
        f"?id={delivery_id}&remoteEmbed=true&remoteHost=https%3A%2F%2Felearn.kaplan.com.hk"
        "&embedApiId=player&interactivity=none&showtitle=false&offerviewer=false&instance=ELEARN"
    )
    response = session.get(embed_url)
    _check(response, allow_auth_error=True)
    if not session.cookies.get(".ASPXAUTH", domain=PANOPTO_HOST):
        raise AuthenticationError("Panopto SSO did not issue a .ASPXAUTH cookie")
    csrf = session.cookies.get("csrfToken", domain=PANOPTO_HOST)
    if csrf:
        session.headers["x-csrf-token"] = csrf


def persist_refreshed_credentials(
    session: requests.Session, config: dict[str, str], path: Path = ENV_PATH
) -> dict[str, str]:
    """Write renewed Panopto cookies back to ``.env`` so later runs stay authenticated."""
    mapping = {
        "KAPLAN_PANOPTO_ASPXAUTH": ".ASPXAUTH",
        "KAPLAN_PANOPTO_CSRF_TOKEN": "csrfToken",
        "KAPLAN_PANOPTO_USERSETTINGS": "UserSettings",
        "KAPLAN_PANOPTO_SANDBOX_COOKIE": "sandboxCookie",
    }
    changed = False
    for env_name, cookie_name in mapping.items():
        value = session.cookies.get(cookie_name, domain=PANOPTO_HOST)
        if value and value != config.get(env_name):
            config[env_name] = value
            changed = True
    if changed and path.exists():
        lines = []
        seen: set[str] = set()
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            if "=" in raw_line and not raw_line.strip().startswith("#"):
                name = raw_line.split("=", 1)[0].strip()
                if name in config:
                    lines.append(f"{name}={config[name]}")
                    seen.add(name)
                    continue
            lines.append(raw_line)
        for name, value in config.items():
            if name not in seen and name.startswith("KAPLAN_"):
                lines.append(f"{name}={value}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return config


def delivery_info_with_reauth(
    session: requests.Session, delivery_id: str, config: dict[str, str]
) -> dict[str, Any]:
    """Fetch DeliveryInfo, automatically renewing Panopto SSO on 401/403."""
    try:
        return panopto_delivery_info(session, delivery_id)
    except AuthenticationError:
        panopto_sso_reauthenticate(session, delivery_id)
        persist_refreshed_credentials(session, config)
        return panopto_delivery_info(session, delivery_id)


def extract_media_sources(info: dict[str, Any]) -> dict[str, Any]:
    """Summarise HLS/MP4 delivery URLs and DRM indicators from DeliveryInfo JSON."""
    delivery = info.get("Delivery", {})
    streams = delivery.get("Streams", [])
    podcasts = delivery.get("PodcastStreams", [])
    hls_master = [
        s["StreamUrl"] for s in streams if s.get("ViewerMediaFileTypeName", "").lower() == "hls"
    ]
    variants = []
    for stream in streams:
        for variant in stream.get("Variants") or []:
            variants.append({"bandwidth": variant.get("Bandwidth"), "url": variant.get("Url")})
    mp4_urls = [
        s["StreamUrl"]
        for s in (podcasts + streams)
        if s.get("ViewerMediaFileTypeName", "").lower() == "mp4"
    ]
    return {
        "session_name": delivery.get("SessionName"),
        "duration_seconds": delivery.get("Duration"),
        "hls_master_urls": hls_master,
        "hls_variants": variants,
        "mp4_podcast_urls": mp4_urls,
        "drm_fields_present": any("drm" in str(k).lower() or "license" in str(k).lower() for k in delivery),
    }


def inspect_manifest_encryption(session: requests.Session, manifest_url: str) -> dict[str, Any]:
    """Fetch ONLY playlist text (no media segments) and check for HLS encryption tags."""
    response = session.get(
        manifest_url,
        headers={
            "origin": PANOPTO_BASE,
            "referer": f"{PANOPTO_BASE}/",
            "accept": "*/*",
        },
    )
    _check(response)
    text = response.text
    return {
        "url": manifest_url,
        "is_hls_playlist": text.lstrip().startswith("#EXTM3U"),
        "has_ext_x_key": "#EXT-X-KEY" in text,
        "has_ext_x_session_key": "#EXT-X-SESSION-KEY" in text,
        "ext_x_map": bool(re.search(r"#EXT-X-MAP:", text)),
        "content_type": response.headers.get("content-type"),
        "cache_control": response.headers.get("cache-control"),
        "access_control_allow_origin": response.headers.get("access-control-allow-origin"),
    }


def main() -> None:
    config = load_config()
    missing = [k for k in ("KAPLAN_MOODLE_SESSION", "KAPLAN_LESSON_ID") if not config.get(k)]
    if missing:
        raise SystemExit(f"Missing required credentials in {ENV_PATH}: {', '.join(missing)}")

    lesson_id = config.get("KAPLAN_LESSON_ID", "84748")
    delivery_id = config.get("KAPLAN_DELIVERY_ID") or ""
    session = build_session(config)

    # 1. Resolve the lesson to its Panopto delivery (requires Moodle session + sesskey).
    if config.get("KAPLAN_MOODLE_SESSKEY"):
        embed = moodle_embed_info(session, lesson_id, config["KAPLAN_MOODLE_SESSKEY"])
        print("Moodle embed info:", json.dumps(embed, ensure_ascii=False, indent=2))
        delivery_id = embed.get("session") or delivery_id

    # 2. Moodle playback access-control check (does not download media).
    status = moodle_playback_status(session, lesson_id)
    print("Moodle playback status:", json.dumps(status))

    if not delivery_id:
        raise SystemExit("No Panopto delivery ID found in .env or Moodle embed info")

    # 3. Discover Panopto HLS/MP4 URLs; re-authenticate via SSO if needed.
    info = delivery_info_with_reauth(session, delivery_id, config)
    sources = extract_media_sources(info)
    print("Panopto media sources:", json.dumps(sources, ensure_ascii=False, indent=2))

    for master_url in sources["hls_master_urls"]:
        print("Master playlist inspection:", json.dumps(inspect_manifest_encryption(session, master_url)))


if __name__ == "__main__":
    main()
