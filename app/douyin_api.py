import json
import os
import re
import urllib.parse

import requests

from .sign import get_a_bogus
from .appdir import get_headers_path

with open(get_headers_path(), encoding="utf-8") as f:
    HEADERS_TEMPLATE = json.load(f)


def cookie_expired(resp: requests.Response) -> bool:
    return resp.status_code in (401, 403) or (resp.status_code == 200 and resp.text.startswith("<!"))


def resolve_room(web_rid: str, cookie: str) -> dict:
    if not cookie:
        return {"error": "no_cookie"}

    params = {
        "aid": "6383", "app_name": "douyin_web", "live_id": "1",
        "device_platform": "web", "language": "zh-CN",
        "enter_from": "link_share", "cookie_enabled": "true",
        "screen_width": "2560", "screen_height": "1600",
        "browser_language": "zh-CN", "browser_platform": "Windows",
        "browser_name": "Chrome", "browser_version": "149.0.0.0",
        "os_name": "Windows", "os_version": "10",
        "web_rid": web_rid, "room_id_str": web_rid,
        "enter_source": "", "is_need_double_stream": "false",
        "insert_task_id": "", "live_reason": "",
    }
    query = urllib.parse.urlencode(params, doseq=True)
    ua = HEADERS_TEMPLATE.get("User-Agent", "")
    a_bogus = get_a_bogus(query, ua)
    if not a_bogus:
        return {"error": "sign_failed"}

    url = f"https://live.douyin.com/webcast/room/web/enter/?{query}&a_bogus={urllib.parse.quote(a_bogus)}"
    headers = {**HEADERS_TEMPLATE, "Cookie": cookie}

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if len(resp.content) == 0:
            return {"error": "empty_response"}
        if cookie_expired(resp):
            return {"error": "cookie_expired"}
        data = resp.json()
        if data.get("status_code") != 0:
            return {"error": f"status_code={data.get('status_code')}"}
        rooms = data.get("data", {}).get("data", [])
        if not rooms:
            return {"error": "no_room_data"}
        r = rooms[0]
        owner = r.get("owner", {})

        stream_url = ""
        stream_data = r.get("stream_url", {}) or {}
        flv_map = stream_data.get("flv_pull_url", {}) or {}
        for quality in ("FULL_HD1", "HD1", "SD1", "SD2"):
            url = flv_map.get(quality)
            if url:
                stream_url = url
                break
        if not stream_url:
            hls_map = stream_data.get("hls_pull_url_map", {}) or {}
            for quality in ("FULL_HD1", "HD1", "SD1", "SD2"):
                url = hls_map.get(quality)
                if url:
                    stream_url = url
                    break

        return {
            "room_id": r.get("id_str"),
            "title": r.get("title"),
            "status": r.get("status"),
            "owner_nickname": owner.get("nickname", ""),
            "stream_url": stream_url,
        }
    except Exception as e:
        return {"error": str(e)}


def im_fetch(room_id: str, cursor: str, cookie: str) -> dict:
    if not cookie:
        return {"error": "no_cookie"}

    ua = HEADERS_TEMPLATE.get("User-Agent", "")
    params = {
        "resp_content_type": "protobuf", "did_rule": "3", "device_id": "",
        "app_name": "douyin_web", "endpoint": "live_pc", "support_wrds": "1",
        "user_unique_id": "7424065190311724069", "identity": "audience",
        "need_persist_msg_count": "15", "insert_task_id": "", "live_reason": "",
        "room_id": room_id, "version_code": "180800", "last_rtt": "0",
        "live_id": "1", "aid": "6383", "fetch_rule": "1", "cursor": cursor,
        "internal_ext": "", "device_platform": "web", "cookie_enabled": "true",
        "screen_width": "2560", "screen_height": "1600",
        "browser_language": "zh-CN", "browser_platform": "Windows",
        "browser_name": "Mozilla", "browser_version": ua.replace("Mozilla/", "", 1),
        "browser_online": "true", "tz_name": "Asia/Shanghai",
    }
    query = urllib.parse.urlencode(params, doseq=True)
    a_bogus = get_a_bogus(query, ua)
    if not a_bogus:
        return {"error": "sign_failed"}

    url = f"https://live.douyin.com/webcast/im/fetch/?{query}&a_bogus={urllib.parse.quote(a_bogus)}"
    headers = {**HEADERS_TEMPLATE, "Cookie": cookie}

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if cookie_expired(resp):
            return {"error": "cookie_expired"}
        return {"ok": True, "data": resp.content}
    except Exception as e:
        return {"error": str(e)}


def extract_web_rid(url_or_id: str) -> str:
    m = re.search(r"live\.douyin\.com/(\d+)", url_or_id)
    if m:
        return m.group(1)
    if re.match(r"^\d+$", url_or_id):
        return url_or_id
    return ""