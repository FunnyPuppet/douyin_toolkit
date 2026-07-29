import datetime
import json
import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QHBoxLayout, QVBoxLayout, QWidget, QSplitter, QFrame, QHeaderView,
    QTableWidgetItem,
)

from qfluentwidgets import (
    PushButton, PrimaryPushButton, TableWidget,
    BodyLabel, CaptionLabel, SubtitleLabel,
)

from ..db import get_conn
from ..douyin_api import extract_web_rid, resolve_room
from ..monitor import MonitorThread, STATUS_WAITING, STATUS_LIVE, STATUS_ENDED
from ..recorder import RecordingThread
from .cookie_widget import AddTaskDialog, show_info, show_warning, confirm

STATUS_MAP = {
    STATUS_WAITING: ("等待中", "#F59E0B"),
    STATUS_LIVE: ("直播中", "#22C55E"),
    STATUS_ENDED: ("已结束", "#64748B"),
}


def _get_recording_dir():
    from ..settings import get
    return get("recording_dir")


class MonitorWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.monitor = MonitorThread(self)
        self.monitor.danmaku_received.connect(self._on_danmaku)
        self.monitor.task_status_changed.connect(self._on_task_status_changed)
        self.monitor.log_message.connect(self._on_log)

        self.recorder = RecordingThread(self)
        self.recorder.recording_started.connect(self._on_recording_started)
        self.recorder.recording_finished.connect(self._on_recording_finished)
        self.recorder.recording_error.connect(self._on_recording_error)
        self.recorder.log_signal.connect(self._on_log)

        self._recording_tasks: set[int] = set()
        self._init_ui()
        self._load_tasks()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        header = QHBoxLayout()
        title = SubtitleLabel("直播间监控")
        header.addWidget(title)

        self.engine_status = BodyLabel("● 引擎未启动")
        header.addStretch()
        header.addWidget(self.engine_status)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.btn_add = PrimaryPushButton("＋ 添加任务")
        self.btn_stop = PushButton("■ 停止")
        self.btn_restart = PushButton("↻ 重试")
        self.btn_delete = PushButton("✕ 删除")
        self.btn_listen = PushButton("◉ 采集弹幕")
        self.btn_record = PushButton("● 录制")
        self.btn_start_monitor = PushButton("▶ 启动引擎")
        self.btn_stop_monitor = PushButton("⏹ 停止引擎")

        for btn in (self.btn_stop, self.btn_restart, self.btn_delete, self.btn_listen, self.btn_record):
            btn.setEnabled(False)
        self.btn_stop_monitor.setEnabled(False)

        toolbar.addWidget(self.btn_add)
        toolbar.addWidget(self.btn_stop)
        toolbar.addWidget(self.btn_restart)
        toolbar.addWidget(self.btn_delete)
        toolbar.addWidget(self.btn_listen)
        toolbar.addWidget(self.btn_record)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_start_monitor)
        toolbar.addWidget(self.btn_stop_monitor)
        layout.addLayout(toolbar)

        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(8)

        top_frame = QFrame()
        top_layout = QVBoxLayout(top_frame)
        top_layout.setContentsMargins(16, 16, 16, 16)
        top_layout.setSpacing(12)

        task_header = BodyLabel("监控任务列表")
        top_layout.addWidget(task_header)

        self.task_table = TableWidget()
        self.task_table.setColumnCount(8)
        self.task_table.setHorizontalHeaderLabels(
            ["直播间", "标题", "主播", "状态", "弹幕", "录制", "创建时间", "ID"]
        )
        self.task_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.task_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.task_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.task_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.task_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.task_table.setColumnHidden(7, True)
        self.task_table.setSelectionBehavior(TableWidget.SelectRows)
        self.task_table.setSelectionMode(TableWidget.SingleSelection)
        self.task_table.setEditTriggers(TableWidget.NoEditTriggers)
        self.task_table.setAlternatingRowColors(True)
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.itemSelectionChanged.connect(self._on_task_selected)
        top_layout.addWidget(self.task_table)
        splitter.addWidget(top_frame)

        bottom_frame = QFrame()
        bottom_layout = QVBoxLayout(bottom_frame)
        bottom_layout.setContentsMargins(16, 16, 16, 16)
        bottom_layout.setSpacing(12)

        danmaku_header = QHBoxLayout()
        self.danmaku_label = BodyLabel("弹幕列表 — 请选择一个任务")
        danmaku_header.addWidget(self.danmaku_label)

        self.danmaku_count = CaptionLabel("0 条")
        danmaku_header.addWidget(self.danmaku_count)
        danmaku_header.addStretch()
        bottom_layout.addLayout(danmaku_header)

        self.danmaku_table = TableWidget()
        self.danmaku_table.setColumnCount(3)
        self.danmaku_table.setHorizontalHeaderLabels(["时间", "用户", "内容"])
        self.danmaku_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.danmaku_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.danmaku_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.danmaku_table.setSelectionBehavior(TableWidget.SelectRows)
        self.danmaku_table.setEditTriggers(TableWidget.NoEditTriggers)
        self.danmaku_table.setAlternatingRowColors(True)
        self.danmaku_table.verticalHeader().setVisible(False)
        bottom_layout.addWidget(self.danmaku_table)
        splitter.addWidget(bottom_frame)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        self.log_label = CaptionLabel("")
        layout.addWidget(self.log_label)

        self.btn_add.clicked.connect(self._on_add_task)
        self.btn_stop.clicked.connect(self._on_stop_task)
        self.btn_restart.clicked.connect(self._on_restart_task)
        self.btn_delete.clicked.connect(self._on_delete_task)
        self.btn_listen.clicked.connect(self._on_toggle_listen)
        self.btn_record.clicked.connect(self._on_toggle_record)
        self.btn_start_monitor.clicked.connect(self._start_monitor)
        self.btn_stop_monitor.clicked.connect(self._stop_monitor)
        self.recorder.start()

    def _start_monitor(self):
        if self.monitor.isRunning():
            self._on_log("[Monitor] 引擎已在运行中")
            return
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE tasks SET status=? WHERE status IN (?, ?)",
                (STATUS_WAITING, STATUS_LIVE, STATUS_ENDED),
            )
            conn.commit()
        finally:
            conn.close()
        self.monitor.start()
        self.btn_start_monitor.setEnabled(False)
        self.btn_stop_monitor.setEnabled(True)
        self.engine_status.setText("● 引擎运行中")
        self._load_tasks()

    def _stop_monitor(self):
        self.monitor.stop()
        for task_id in list(self._recording_tasks):
            self._stop_recording(task_id)
        for task_id in list(self.monitor._listeners.keys()):
            self.monitor.stop_listening(task_id)
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE tasks SET status=?, updated_at=datetime('now','localtime') WHERE status IN (?, ?)",
                (STATUS_ENDED, STATUS_WAITING, STATUS_LIVE),
            )
            conn.commit()
        finally:
            conn.close()
        self.btn_start_monitor.setEnabled(True)
        self.btn_stop_monitor.setEnabled(False)
        self.engine_status.setText("● 引擎已停止")
        self._load_tasks()
        self._on_task_selected()

    def _on_task_selected(self):
        has = self.task_table.currentRow() >= 0
        if not has:
            self.btn_stop.setEnabled(False)
            self.btn_restart.setEnabled(False)
            self.btn_delete.setEnabled(False)
            self.btn_listen.setEnabled(False)
            self.btn_record.setEnabled(False)
            return
        task_id = self._get_selected_task_id()
        row = self.task_table.currentRow()
        status_text = self.task_table.item(row, 3).text()
        is_live = "直播中" in status_text
        is_ended = "已结束" in status_text
        is_waiting = "等待中" in status_text
        is_recording = task_id in self._recording_tasks
        is_listening = self.monitor.is_listening(task_id)
        self.btn_stop.setEnabled(is_live or is_waiting or is_recording or is_listening)
        self.btn_restart.setEnabled(is_ended)
        self.btn_delete.setEnabled(True)
        self.btn_listen.setEnabled(is_live and not is_listening)
        self.btn_record.setEnabled(is_live and not is_recording)
        self._load_danmaku()

    def _get_selected_task_id(self) -> int:
        row = self.task_table.currentRow()
        if row < 0:
            return 0
        return int(self.task_table.item(row, 7).text())

    def _on_toggle_record(self):
        task_id = self._get_selected_task_id()
        if not task_id:
            return
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE tasks SET record_video=1, updated_at=datetime('now','localtime') WHERE id=?",
                (task_id,),
            )
            conn.commit()
        finally:
            conn.close()
        row = self.task_table.currentRow()
        self._load_tasks()
        if row >= 0 and row < self.task_table.rowCount():
            self.task_table.selectRow(row)
        status_item = self.task_table.item(row, 3) if row >= 0 else None
        if status_item and "直播中" in status_item.text():
            self._start_recording(task_id)
        self._on_task_selected()

    def _on_toggle_listen(self):
        task_id = self._get_selected_task_id()
        if not task_id:
            return
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE tasks SET collect_danmaku=1, updated_at=datetime('now','localtime') WHERE id=?",
                (task_id,),
            )
            conn.commit()
        finally:
            conn.close()
        row = self.task_table.currentRow()
        self._load_tasks()
        if row >= 0 and row < self.task_table.rowCount():
            self.task_table.selectRow(row)
        status_item = self.task_table.item(row, 3) if row >= 0 else None
        if status_item and "直播中" in status_item.text():
            self.monitor.start_listening(task_id)
        self._on_task_selected()

    def _start_recording(self, task_id: int):
        if task_id in self._recording_tasks:
            return
        conn = get_conn()
        try:
            row = conn.execute(
                "SELECT web_rid, room_id, title FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return
        web_rid = row["web_rid"]
        room_id = row["room_id"]
        from ..monitor import _load_cookie
        cookie = _load_cookie(task_id)
        if not cookie:
            self._on_log(f"[录制] 任务 #{task_id} Cookie 为空，无法录制")
            return
        info = resolve_room(web_rid, cookie)
        if not info or info.get("error"):
            self._on_log(f"[录制] 任务 #{task_id} 获取直播流失败: {info.get('error', 'unknown')}")
            return
        stream_url = info.get("stream_url")
        if not stream_url:
            self._on_log(f"[录制] 任务 #{task_id} 直播流地址为空，可能未开播")
            return

        from ..appdir import get_headers_path
        headers = {}
        with open(get_headers_path(), encoding="utf-8") as f:
            headers = json.load(f)
        headers["Cookie"] = cookie
        headers["Referer"] = "https://live.douyin.com/"
        headers["Origin"] = "https://live.douyin.com"

        self._on_log(f"[录制] 任务 #{task_id} 开始录制, 目录: {_get_recording_dir()}")
        self.recorder.start_recording(task_id, stream_url, _get_recording_dir(), headers)

    def _stop_recording(self, task_id: int):
        self.recorder.stop_recording(task_id)

    def _on_recording_started(self, task_id: int):
        self._recording_tasks.add(task_id)
        self._on_log(f"[录制] 任务 #{task_id} 开始录制")
        self._update_recording_status(task_id, True)
        self._on_task_selected()

    def _on_recording_finished(self, task_id: int, file_path: str):
        self._recording_tasks.discard(task_id)
        size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        self._on_log(f"[录制] 任务 #{task_id} 录制完成: {os.path.basename(file_path)} ({size / 1024 / 1024:.1f} MB)")
        self._update_recording_status(task_id, False)
        self._on_task_selected()
        conn = get_conn()
        try:
            conn.execute(
                "INSERT INTO recordings (task_id, file_path, file_size, status, ended_at) "
                "VALUES (?,?,?,'completed',datetime('now','localtime'))",
                (task_id, file_path, size),
            )
            conn.commit()
        finally:
            conn.close()

    def _on_recording_error(self, task_id: int, error: str):
        self._recording_tasks.discard(task_id)
        self._on_log(f"[录制] 任务 #{task_id} 录制出错: {error}")
        self._update_recording_status(task_id, False)
        if task_id == self._get_selected_task_id():
            self.btn_record.setText("● 录制")

    def _update_recording_status(self, task_id: int, is_recording: bool):
        for r in range(self.task_table.rowCount()):
            item = self.task_table.item(r, 7)
            if item and int(item.text()) == task_id:
                status_item = QTableWidgetItem("● 录制中" if is_recording else "")
                status_item.setTextAlignment(Qt.AlignCenter)
                self.task_table.setItem(r, 5, status_item)
                break

    def _load_tasks(self):
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY id DESC"
            ).fetchall()
        finally:
            conn.close()

        self.task_table.setRowCount(0)
        for r in rows:
            row = self.task_table.rowCount()
            self.task_table.insertRow(row)

            self.task_table.setItem(row, 0, QTableWidgetItem(r["web_rid"]))
            self.task_table.setItem(row, 1, QTableWidgetItem(r["title"]))
            self.task_table.setItem(row, 2, QTableWidgetItem(r["owner_nickname"]))

            status_info = STATUS_MAP.get(r["status"], (r["status"], "#64748B"))
            status_item = QTableWidgetItem(f"● {status_info[0]}")
            status_item.setTextAlignment(Qt.AlignCenter)
            self.task_table.setItem(row, 3, status_item)

            is_listening = self.monitor.is_listening(r["id"])
            listen_item = QTableWidgetItem("● 采集中" if is_listening else "")
            listen_item.setTextAlignment(Qt.AlignCenter)
            self.task_table.setItem(row, 4, listen_item)

            is_rec = r["id"] in self._recording_tasks
            rec_item = QTableWidgetItem("● 录制中" if is_rec else "")
            rec_item.setTextAlignment(Qt.AlignCenter)
            self.task_table.setItem(row, 5, rec_item)

            self.task_table.setItem(row, 6, QTableWidgetItem(r["created_at"]))
            self.task_table.setItem(row, 7, QTableWidgetItem(str(r["id"])))

    def _load_danmaku(self):
        task_id = self._get_selected_task_id()
        if not task_id:
            return

        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM danmaku WHERE task_id=? ORDER BY id DESC LIMIT 200",
                (task_id,),
            ).fetchall()
            total = conn.execute(
                "SELECT COUNT(*) as cnt FROM danmaku WHERE task_id=?", (task_id,)
            ).fetchone()["cnt"]
        finally:
            conn.close()

        self.danmaku_label.setText(f"弹幕列表 — 任务 #{task_id}")
        self.danmaku_count.setText(f"{total} 条")
        self.danmaku_table.setRowCount(0)

        for r in reversed(rows):
            row = self.danmaku_table.rowCount()
            self.danmaku_table.insertRow(row)

            ts = r["timestamp"]
            time_str = self._format_time(ts)
            self.danmaku_table.setItem(row, 0, QTableWidgetItem(time_str))

            nick = r["nickname"]
            nick_item = QTableWidgetItem(nick)
            self.danmaku_table.setItem(row, 1, nick_item)

            self.danmaku_table.setItem(row, 2, QTableWidgetItem(r["content"]))

    def _format_time(self, ts: float) -> str:
        dt = datetime.datetime.fromtimestamp(ts)
        return dt.strftime("%H:%M:%S")

    def _on_add_task(self):
        conn = get_conn()
        try:
            row = conn.execute("SELECT id FROM cookies WHERE is_active=1 LIMIT 1").fetchone()
        finally:
            conn.close()
        if not row:
            show_warning(self, "提示", "没有可用的 Cookie，请先在 Cookie 管理中添加并启用至少一个 Cookie")
            return

        dlg = AddTaskDialog(self)
        if not dlg.exec_():
            return
        text = dlg.get_text()
        if not text:
            return
        web_rid = extract_web_rid(text)
        if not web_rid:
            show_warning(
                self, "错误",
                "无法识别的直播间地址。\n请提供正确的抖音直播间 URL 或 Room ID。",
            )
            return
        cookie_id = dlg.get_cookie_id()
        collect_danmaku, record_video = dlg.get_action()
        conn = get_conn()
        try:
            existing = conn.execute(
                "SELECT id FROM tasks WHERE web_rid=?", (web_rid,)
            ).fetchone()
            if existing:
                show_info(
                    self, "提示",
                    f"该直播间已在监控列表中 (任务 #{existing['id']})",
                )
                return
            conn.execute(
                "INSERT INTO tasks (web_rid, cookie_id, collect_danmaku, record_video) VALUES (?,?,?,?)",
                (web_rid, cookie_id, 1 if collect_danmaku else 0, 1 if record_video else 0),
            )
            conn.commit()
        finally:
            conn.close()
        self._load_tasks()

    def _on_stop_task(self):
        task_id = self._get_selected_task_id()
        if not task_id:
            return
        self.monitor.pause_task(task_id)
        if task_id in self._recording_tasks:
            self._stop_recording(task_id)
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE tasks SET status=?, updated_at=datetime('now','localtime') WHERE id=?",
                (STATUS_ENDED, task_id),
            )
            conn.commit()
        finally:
            conn.close()
        self._load_tasks()

    def _on_restart_task(self):
        task_id = self._get_selected_task_id()
        if not task_id:
            return
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE tasks SET status=?, room_id='', title='', "
                "owner_nickname='', updated_at=datetime('now','localtime') WHERE id=?",
                (STATUS_WAITING, task_id),
            )
            conn.commit()
        finally:
            conn.close()
        self._load_tasks()

    def _on_delete_task(self):
        task_id = self._get_selected_task_id()
        if not task_id:
            return

        conn = get_conn()
        try:
            row = conn.execute(
                "SELECT COUNT(*) as cnt FROM danmaku WHERE task_id=?", (task_id,)
            ).fetchone()
            dm_count = row["cnt"] if row else 0
            rec_rows = conn.execute(
                "SELECT file_path FROM recordings WHERE task_id=?", (task_id,)
            ).fetchall()
            rec_count = len(rec_rows)
        finally:
            conn.close()

        if not confirm(self, "确认删除",
                f"确定要删除任务 #{task_id} 吗？\n"
                f"同时将删除 {dm_count} 条弹幕和 {rec_count} 条录制记录。"):
            return

        if task_id in self._recording_tasks:
            self._stop_recording(task_id)
        self.monitor.pause_task(task_id)

        for r in rec_rows:
            fp = r["file_path"]
            if fp and os.path.exists(fp):
                try:
                    os.remove(fp)
                except OSError:
                    pass

        conn = get_conn()
        try:
            conn.execute("DELETE FROM danmaku WHERE task_id=?", (task_id,))
            conn.execute("DELETE FROM recordings WHERE task_id=?", (task_id,))
            conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
            conn.commit()
        finally:
            conn.close()
        self._load_tasks()
        self.danmaku_table.setRowCount(0)
        self.danmaku_label.setText("弹幕列表 — 请选择一个任务")
        self.danmaku_count.setText("0 条")

    def _on_danmaku(self, task_id: int, nickname: str, content: str, timestamp: float):
        if task_id != self._get_selected_task_id():
            return
        row = self.danmaku_table.rowCount()
        self.danmaku_table.insertRow(row)
        self.danmaku_table.setItem(row, 0, QTableWidgetItem(self._format_time(timestamp)))

        nick_item = QTableWidgetItem(nickname)
        self.danmaku_table.setItem(row, 1, nick_item)

        self.danmaku_table.setItem(row, 2, QTableWidgetItem(content))
        self.danmaku_table.scrollToBottom()

        text = self.danmaku_count.text()
        count = int(text.replace(" 条", "")) + 1
        self.danmaku_count.setText(f"{count} 条")

    def _on_task_status_changed(self, task_id: int, status: str):
        if status == STATUS_LIVE and self.monitor.isRunning():
            conn = get_conn()
            try:
                row = conn.execute(
                    "SELECT collect_danmaku, record_video FROM tasks WHERE id=?", (task_id,)
                ).fetchone()
            finally:
                conn.close()
            if row:
                if row["collect_danmaku"] and not self.monitor.is_listening(task_id):
                    self.monitor.start_listening(task_id)
                if row["record_video"] and task_id not in self._recording_tasks:
                    self._start_recording(task_id)
        elif status == STATUS_ENDED:
            if task_id in self._recording_tasks:
                self._stop_recording(task_id)
            if self.monitor.is_listening(task_id):
                self.monitor.stop_listening(task_id)
        elif status == STATUS_WAITING:
            if task_id in self._recording_tasks:
                self._stop_recording(task_id)
        self._load_tasks()
        self._on_task_selected()

    def _on_log(self, msg: str):
        self.log_label.setText(f">> {msg}")