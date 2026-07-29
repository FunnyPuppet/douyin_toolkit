import random
import time

from PyQt5.QtCore import QThread

from .base_download import BaseDownload
from .dc_req import DcReq


class SingleDownload(BaseDownload):
    def __init__(self, user_id: str, awe_id: str, cookie: str, ac: bool, cc: bool, path: str):
        super().__init__(f"https://www.douyin.com/video/{awe_id}", cookie)
        self.user_id = user_id
        self.awe_id = awe_id
        self.ac = ac
        self.cc = cc
        self.path = path

    def run(self):
        detail_info = self.dq.get_detail(self.awe_id)
        if detail_info.status_code != 200 or not detail_info.text:
            self.log_signal.emit(f"未获取到[{self.awe_id}]详细信息")
            self.finished_signal.emit(True)
            return

        detail = detail_info.json()
        aweme_detail = detail.get("aweme_detail", {})
        if not aweme_detail:
            self.log_signal.emit(f"作品[{self.awe_id}]数据为空")
            self.finished_signal.emit(True)
            return

        video_url = aweme_detail.get("video", {}).get("play_addr", {}).get("url_list", [""])[0]
        desc = aweme_detail.get("desc", "")

        self.download(self.ac, self.cc, self.user_id, self.awe_id, video_url, desc, self.path)
        time.sleep(random.uniform(1, 5))

        self.log_signal.emit(f"作品[{self.awe_id}]下载完成")
        self.finished_signal.emit(True)
