import random
import time

from PyQt5.QtCore import QThread

from .base_download import BaseDownload


class KeywordDownload(BaseDownload):
    def __init__(self, keyword: str, cookie: str, ac: bool, cc: bool, path: str):
        super().__init__(f"https://www.douyin.com/jingxuan/search/{keyword}", cookie)
        self.keyword = keyword
        self.ac = ac
        self.cc = cc
        self.path = path

    def run(self):
        max_cursor = 0
        search_id = "202601271637"
        while self._running:
            resp = self.dq.search_keyword(self.keyword, search_id, max_cursor)
            if resp.status_code != 200 or not resp.text:
                self.log_signal.emit("搜索关键词失败")
                break

            data = resp.json().get("data", [])
            if not data:
                self.log_signal.emit("没有更多搜索结果")
                break

            for item in data:
                if not self._running:
                    break
                if item.get("card_unique_name") != "video":
                    continue
                aweme_info = item.get("aweme_info", {})
                video_url = aweme_info.get("video", {}).get("play_addr", {}).get("url_list", [""])[0]
                awe_id = aweme_info.get("aweme_id", "")
                desc = aweme_info.get("desc", "")
                if video_url:
                    self.download(self.ac, self.cc, self.keyword, awe_id, video_url, desc, self.path)
                    time.sleep(random.uniform(1, 5))

            has_more = resp.json().get("has_more", 0)
            if not has_more:
                break
            max_cursor = resp.json().get("cursor", max_cursor + 10)
            time.sleep(random.uniform(1, 5))

        self.log_signal.emit("关键词搜索下载完成")
        self.finished_signal.emit(True)
