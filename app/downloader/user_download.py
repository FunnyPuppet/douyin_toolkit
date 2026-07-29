import random
import time

from PyQt5.QtCore import QThread

from .base_download import BaseDownload


class UserDownload(BaseDownload):
    def __init__(self, user_id: str, cookie: str, ac: bool, cc: bool, path: str):
        super().__init__(f"https://www.douyin.com/user/{user_id}", cookie)
        self.user_id = user_id
        self.ac = ac
        self.cc = cc
        self.path = path

    def run(self):
        max_cursor = 0
        while self._running:
            resp = self.dq.get_post(self.user_id, max_cursor)
            if resp.status_code != 200 or not resp.text:
                self.log_signal.emit("获取用户作品列表失败")
                break

            data = resp.json()
            aweme_list = data.get("aweme_list", [])
            if not aweme_list:
                self.log_signal.emit("没有更多作品")
                break

            for item in aweme_list:
                if not self._running:
                    break
                awe_id = item.get("aweme_id", "")
                video_url = item.get("video", {}).get("play_addr", {}).get("url_list", [""])[0]
                desc = item.get("desc", "")
                if video_url:
                    self.download(self.ac, self.cc, self.user_id, awe_id, video_url, desc, self.path)
                    time.sleep(random.uniform(1, 5))

            if not data.get("has_more", 0):
                break
            max_cursor = data.get("max_cursor", 0)
            time.sleep(random.uniform(1, 5))

        self.log_signal.emit("用户作品下载完成")
        self.finished_signal.emit(True)
