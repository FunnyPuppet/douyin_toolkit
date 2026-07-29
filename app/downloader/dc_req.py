import json
import os
import urllib.parse
from urllib.parse import urlencode

import requests

from ..sign import get_a_bogus
from ..appdir import get_headers_path

with open(get_headers_path(), encoding="utf-8") as f:
    _HEADERS_TEMPLATE = json.load(f)


class DcReq:
    def __init__(self):
        self.base_url = "https://www.douyin.com"
        self.headers = {
            "accept": "application/json, text/plain, */*",
            "accept-language": "zh",
            "cache-control": "no-cache",
            "pragma": "no-cache",
            "priority": "u=1, i",
            "sec-ch-ua": "\"Not(A:Brand\";v=\"8\", \"Chromium\";v=\"144\", \"Google Chrome\";v=\"144\"",
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "\"Windows\"",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": _HEADERS_TEMPLATE.get("User-Agent", ""),
        }
        self.common_params = {
            "update_version_code": "170400",
            "pc_client_type": "1",
            "pc_libra_divert": "Windows",
            "support_h265": "1",
            "support_dash": "1",
            "cpu_core_num": "28",
            "version_code": "170400",
            "version_name": "17.4.0",
            "cookie_enabled": "true",
            "screen_width": "2560",
            "screen_height": "1440",
            "browser_language": "zh",
            "browser_platform": "Win32",
            "browser_name": "Chrome",
            "browser_version": "144.0.0.0",
            "browser_online": "true",
            "engine_name": "Blink",
            "engine_version": "144.0.0.0",
            "os_name": "Windows",
            "os_version": "10",
            "device_memory": "8",
            "platform": "PC",
            "downlink": "10",
            "effective_type": "4g",
            "round_trip_time": "0",
        }
        self.log_callback = None

    def set_log_callback(self, callback):
        self.log_callback = callback

    def _log(self, msg: str):
        if self.log_callback:
            self.log_callback(msg)

    def set_cookies(self, cookie: str):
        self.headers["cookie"] = cookie

    def set_referer(self, referer: str):
        self.headers["referer"] = referer

    def req_get(self, path: str, params: dict):
        try:
            req_params = {}
            req_params.update(params)
            req_params.update(self.common_params)
            query = urlencode(req_params)
            ua = self.headers["user-agent"]
            a_bogus = get_a_bogus(query, ua)
            if a_bogus:
                req_params["a_bogus"] = a_bogus
            return requests.get(
                f"{self.base_url}{path}",
                headers=self.headers,
                params=req_params,
                timeout=15,
            )
        except Exception as e:
            self._log(f"请求错误: {str(e)}")
            resp = requests.Response()
            resp.status_code = 500
            return resp

    def get_detail(self, awe_id: str):
        self._log(f"获取作品[{awe_id}]详细信息")
        params = {
            "device_platform": "webapp",
            "aid": "6383",
            "channel": "channel_pc_web",
            "aweme_id": awe_id,
            "request_source": "600",
            "origin_type": "video_page",
        }
        return self.req_get("/aweme/v1/web/aweme/detail/", params)

    def get_post(self, user_id: str, max_cursor: int):
        self._log(f"获取用户[{user_id}]作品列表, max_cursor={max_cursor}")
        params = {
            "device_platform": "webapp",
            "aid": "6383",
            "channel": "channel_pc_web",
            "sec_user_id": user_id,
            "max_cursor": str(max_cursor),
            "locate_query": "false",
            "show_live_replay_strategy": "1",
            "need_time_list": "1",
            "time_list_query": "0",
            "whale_cut_token": "",
            "cut_version": "1",
            "count": "18",
            "publish_video_strategy_type": "2",
            "from_user_page": "1",
        }
        return self.req_get("/aweme/v1/web/aweme/post/", params)

    def get_comment(self, awe_id: str, cursor: int):
        self._log(f"获取作品[{awe_id}]一级评论, cursor={cursor}")
        params = {
            "device_platform": "webapp",
            "aid": "6383",
            "channel": "channel_pc_web",
            "aweme_id": awe_id,
            "cursor": str(cursor),
            "count": "10",
            "item_type": "0",
            "insert_ids": "",
            "whale_cut_token": "",
            "cut_version": "1",
            "rcFT": "",
        }
        return self.req_get("/aweme/v1/web/comment/list/", params)

    def get_reply(self, awe_id: str, c_id: str, cursor: int):
        self._log(f"获取作品[{awe_id}]评论[{c_id}]二级回复, cursor={cursor}")
        params = {
            "device_platform": "webapp",
            "aid": "6383",
            "channel": "channel_pc_web",
            "item_id": awe_id,
            "comment_id": c_id,
            "cut_version": "1",
            "cursor": str(cursor),
            "count": "10",
            "item_type": "0",
        }
        return self.req_get("/aweme/v1/web/comment/list/reply/", params)

    def search_keyword(self, keyword: str, search_id: str, max_cursor: int):
        self._log(f"搜索关键词[{keyword}], max_cursor={max_cursor}")
        params = {
            "device_platform": "webapp",
            "aid": "6383",
            "channel": "channel_pc_web",
            "search_channel": "aweme_general",
            "enable_history": "1",
            "keyword": keyword,
            "search_source": "search_history",
            "query_correct_type": "1",
            "is_filter_search": "0",
            "from_group_id": "",
            "disable_rs": "0",
            "offset": max_cursor,
            "count": "10",
            "need_filter_settings": "0",
            "list_type": "single",
            "pc_search_top_1_params": "{\"enable_ai_search_top_1\":1}",
            "search_id": search_id,
        }
        return self.req_get("/aweme/v1/web/general/search/single/", params)

    def download_video(self, video_url: str, video_name: str, save_path: str):
        self._log(f"开始下载视频【{video_name}】")
        try:
            resp = requests.get(video_url, stream=True, headers=self.headers, timeout=60)
            total = int(resp.headers.get("Content-Length", 0))

            filepath = os.path.join(save_path, self._sanitize_filename(video_name))
            downloaded = 0
            with open(filepath, "wb") as fb:
                for chunk in resp.iter_content(chunk_size=2048):
                    if not chunk:
                        continue
                    fb.write(chunk)
                    downloaded += len(chunk)
                    if total and downloaded % (total // 20) < 2048:
                        percent = downloaded / total * 100
                        self._log(f"下载进度：{percent:.1f}%")
            self._log(f"文件【{video_name}】下载成功")
            return True
        except Exception as e:
            self._log(f"文件【{video_name}】下载失败: {e}")
            return False

    @staticmethod
    def _sanitize_filename(name: str) -> str:
        illegal = "\\/:*?\"<>|\r\n"
        for ch in illegal:
            name = name.replace(ch, "_")
        if name.startswith("."):
            name = "_" + name
        if len(name) > 200:
            name = name[:200]
        return name
