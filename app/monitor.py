import random
import time
import threading
from datetime import datetime

from PyQt5.QtCore import QThread, pyqtSignal

from .db import get_conn
from .douyin_api import resolve_room, im_fetch
from .protobuf_parser import parse_response, parse_chat_message

STATUS_WAITING = "waiting"
STATUS_LIVE = "live"
STATUS_ENDED = "ended"


def _load_cookie(task_id: int = 0) -> str:
    conn = get_conn()
    try:
        if task_id:
            row = conn.execute("SELECT cookie_id FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row and row["cookie_id"]:
                c = conn.execute("SELECT cookie FROM cookies WHERE id=?", (row["cookie_id"],)).fetchone()
                if c:
                    return c["cookie"]
        rows = conn.execute("SELECT cookie FROM cookies WHERE is_active=1 ORDER BY RANDOM() LIMIT 1").fetchall()
        if rows:
            return rows[0]["cookie"]
    finally:
        conn.close()
    return ""


class MonitorThread(QThread):
    danmaku_received = pyqtSignal(int, str, str, float)
    task_status_changed = pyqtSignal(int, str)
    log_message = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._listeners: dict[int, bool] = {}

    def stop(self):
        self._running = False

    def run(self):
        self._running = True
        self.log_message.emit("[Monitor] 监控引擎已启动")

        conn = get_conn()
        try:
            conn.execute("UPDATE tasks SET status=? WHERE status IN (?,?)", (STATUS_WAITING, STATUS_LIVE, STATUS_ENDED))
            conn.commit()
        finally:
            conn.close()

        while self._running:
            self._check_waiting_tasks()
            for _ in range(5):
                if not self._running:
                    return
                time.sleep(1)

    def _check_waiting_tasks(self):
        conn = get_conn()
        try:
            rows = conn.execute("SELECT id, web_rid, cookie_id FROM tasks WHERE status=?", (STATUS_WAITING,)).fetchall()
        finally:
            conn.close()

        for row in rows:
            if not self._running:
                return
            task_id = row["id"]
            web_rid = row["web_rid"]
            cookie = _load_cookie(task_id)

            info = resolve_room(web_rid, cookie)
            if info is None:
                continue
            if info.get("error") == "cookie_expired":
                self._update_task(task_id, status=STATUS_ENDED)
                if self._running:
                    self.task_status_changed.emit(task_id, STATUS_ENDED)
                    self.log_message.emit(f"[任务 {task_id}] Cookie 过期, 已停止")
                continue
            if info.get("error"):
                continue

            conn = get_conn()
            try:
                conn.execute(
                    "UPDATE tasks SET room_id=?, title=?, owner_nickname=? WHERE id=?",
                    (info.get("room_id", ""), info.get("title", ""), info.get("owner_nickname", ""), task_id),
                )
                conn.commit()
            finally:
                conn.close()

            if info.get("status") == 2:
                self._update_task(task_id, status=STATUS_LIVE)
                if self._running:
                    self.task_status_changed.emit(task_id, STATUS_LIVE)
                    self.log_message.emit(f"[任务 {task_id}] {web_rid} 直播中")

    def _watch_room(self, task_id: int):
        cookie = _load_cookie(task_id)
        if not cookie:
            if self._running:
                self.log_message.emit(f"[任务 {task_id}] Cookie 为空")
            return

        conn = get_conn()
        try:
            row = conn.execute("SELECT room_id, web_rid FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not row:
                return
            room_id = row["room_id"]
            web_rid = row["web_rid"]
        finally:
            conn.close()

        if not room_id:
            return

        self._listeners[task_id] = True
        cursor = "0"
        retry = 0
        max_retry = 5
        heartbeat = 0

        while self._running and self._listeners.get(task_id, False):
            conn = get_conn()
            try:
                row = conn.execute("SELECT status FROM tasks WHERE id=?", (task_id,)).fetchone()
                if not row or row["status"] != STATUS_LIVE:
                    break
            finally:
                conn.close()

            result = im_fetch(room_id, cursor, cookie)
            if result is None:
                retry += 1
                if retry >= max_retry:
                    break
                time.sleep(5)
                continue

            if result.get("error") == "cookie_expired":
                self._update_task(task_id, status=STATUS_ENDED)
                if self._running:
                    self.task_status_changed.emit(task_id, STATUS_ENDED)
                    self.log_message.emit(f"[任务 {task_id}] Cookie 过期")
                break

            retry = 0
            data = result.get("data")
            if not data:
                time.sleep(2)
                continue

            resp = parse_response(data)
            cursor = resp.get("cursor", "")
            now_ms = resp.get("now", 0)

            dm_count = 0
            for msg in resp.get("messages", []):
                if msg.get("method") != "WebcastChatMessage":
                    continue
                payload = msg.get("payload", b"")
                if not payload:
                    continue
                fallback = now_ms // 1000 if now_ms else int(time.time())
                chat = parse_chat_message(payload, fallback_time=fallback)
                if not chat or not chat.get("content"):
                    continue
                ts = chat.get("event_time", fallback)
                nickname = chat.get("nickname", "")
                content = chat.get("content", "")

                conn = get_conn()
                try:
                    conn.execute(
                        "INSERT INTO danmaku (task_id, nickname, content, timestamp) VALUES (?,?,?,?)",
                        (task_id, nickname, content, ts),
                    )
                    conn.commit()
                finally:
                    conn.close()

                if self._running:
                    self.danmaku_received.emit(task_id, nickname, content, ts)
                dm_count += 1

            heartbeat += 1
            if heartbeat % 30 == 0:
                info = resolve_room(web_rid, cookie)
                if info and info.get("status") != 2:
                    self._update_task(task_id, status=STATUS_ENDED)
                    if self._running:
                        self.task_status_changed.emit(task_id, STATUS_ENDED)
                    break

            interval = 1.0
            fetch_int = resp.get("fetch_interval", 0)
            hb = resp.get("heartbeat_duration", 0)
            if fetch_int:
                interval = fetch_int / 1000.0
            elif hb:
                interval = hb / 1000.0
            jitter = random.uniform(0.8, 1.5)
            time.sleep(interval * jitter)

        self._listeners.pop(task_id, None)
        self._update_task(task_id, status=STATUS_ENDED)
        if self._running:
            self.task_status_changed.emit(task_id, STATUS_ENDED)

    def pause_task(self, task_id: int):
        self._listeners[task_id] = False

    def start_listening(self, task_id: int):
        if task_id in self._listeners and self._listeners[task_id]:
            return
        self._listeners[task_id] = True
        self.log_message.emit(f"[Monitor] 任务 #{task_id} 开始采集弹幕")
        threading.Thread(target=self._watch_room, args=(task_id,), daemon=True).start()

    def stop_listening(self, task_id: int):
        if task_id in self._listeners:
            self._listeners[task_id] = False
            self.log_message.emit(f"[Monitor] 任务 #{task_id} 停止采集弹幕")

    def is_listening(self, task_id: int) -> bool:
        return self._listeners.get(task_id, False)

    def _update_task(self, task_id: int, status: str = None, **kwargs):
        conn = get_conn()
        try:
            sets = []
            vals = []
            if status:
                sets.append("status=?")
                vals.append(status)
            for k, v in kwargs.items():
                sets.append(f"{k}=?")
                vals.append(v)
            if sets:
                sets.append("updated_at=datetime('now','localtime')")
                vals.append(task_id)
                conn.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id=?", vals)
                conn.commit()
        finally:
            conn.close()