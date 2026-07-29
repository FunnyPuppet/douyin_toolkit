import csv
import datetime
import os
import random
import time

from PyQt5.QtCore import QThread, pyqtSignal

from .dc_req import DcReq


class BaseDownload(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool)

    def __init__(self, referer: str, cookie: str):
        super().__init__()
        self.dq = DcReq()
        self.dq.set_referer(referer)
        self.dq.set_cookies(cookie)
        self.dq.set_log_callback(lambda msg: self.log_signal.emit(msg))
        self._running = True
        self.c_fields = [
            "评论ID", "评论类型", "评论内容", "评论时间", "IP",
            "点赞数", "回复数", "评论用户ID", "昵称", "安全UID", "回复ID",
        ]

    def stop(self):
        self._running = False

    def download(self, ac: bool, cc: bool, user_id: str, awe_id: str,
                 video_url: str, desc: str, d_path: str):
        if not d_path:
            d_path = os.path.expanduser("~\\Downloads")
        d_path = os.path.join(d_path, user_id)
        if ac and cc:
            d_path = os.path.join(d_path, awe_id)
        os.makedirs(d_path, exist_ok=True)

        if ac:
            self.dq.download_video(video_url, f"{awe_id}_{desc}.mp4", d_path)
            time.sleep(random.uniform(1, 5))

        if cc:
            csv_path = os.path.join(d_path, f"{awe_id}.csv")
            write_header = not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0
            with open(csv_path, "a", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                if write_header:
                    writer.writerow(self.c_fields)
                    f.flush()
                c_cursor = 0
                while self._running:
                    comment_info = self.dq.get_comment(awe_id, c_cursor)
                    if comment_info.status_code != 200 or not comment_info.text:
                        break
                    comment_data = comment_info.json()
                    comment_list = comment_data.get("comments") or []
                    if comment_list:
                        for c in comment_list:
                            if not self._running:
                                break
                            text = c.get("text", "")
                            c_id = c.get("cid", "")
                            ts = datetime.datetime.fromtimestamp(c.get("create_time", 0)).strftime("%Y-%m-%d %H:%M:%S")
                            writer.writerow([
                                c_id, "一级评论", text, ts,
                                c.get("ip_label", ""), c.get("digg_count", 0),
                                c.get("reply_comment_total", 0),
                                c.get("user", {}).get("uid", ""),
                                c.get("user", {}).get("nickname", ""),
                                c.get("user", {}).get("sec_uid", ""),
                                c.get("reply_id", ""),
                            ])
                            f.flush()

                            rct = c.get("reply_comment_total", 0)
                            if rct == 0:
                                continue
                            r_cursor = 0
                            while self._running:
                                reply_info = self.dq.get_reply(awe_id, c_id, r_cursor)
                                time.sleep(random.uniform(1, 5))
                                if reply_info.status_code != 200 or not reply_info.text:
                                    break
                                reply_data = reply_info.json()
                                for r in (reply_data.get("comments") or []):
                                    rts = datetime.datetime.fromtimestamp(r.get("create_time", 0)).strftime("%Y-%m-%d %H:%M:%S")
                                    writer.writerow([
                                        r.get("cid", ""), "二级评论", r.get("text", ""), rts,
                                        r.get("ip_label", ""), r.get("digg_count", 0),
                                        r.get("reply_comment_total", 0),
                                        r.get("user", {}).get("uid", ""),
                                        r.get("user", {}).get("nickname", ""),
                                        r.get("user", {}).get("sec_uid", ""),
                                        r.get("reply_id", ""),
                                    ])
                                    f.flush()
                                if not reply_data.get("has_more", 0):
                                    break
                                r_cursor = reply_data.get("cursor", "0")

                    if not comment_data.get("has_more", 0):
                        break
                    time.sleep(random.uniform(1, 5))
                    c_cursor = comment_data.get("cursor", 0)
