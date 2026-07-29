import math
import os
import subprocess

from PyQt5.QtCore import Qt, pyqtSignal, QDate
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFileDialog, QFrame, QTableWidgetItem,
)
from qfluentwidgets import (
    PushButton, ComboBox, TableWidget, CalendarPicker,
    MessageBox, TitleLabel, SubtitleLabel, StrongBodyLabel, BodyLabel,
)

from ..db import get_conn


class RecordingPaginationBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._page_size = 20
        self._current = 0
        self._total = 0
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.btn_first = PushButton("首页")
        self.btn_first.setFixedWidth(60)
        self.btn_first.clicked.connect(lambda: self._go(0))
        layout.addWidget(self.btn_first)

        self.btn_prev = PushButton("上一页")
        self.btn_prev.setFixedWidth(80)
        self.btn_prev.clicked.connect(lambda: self._go(self._current - 1))
        layout.addWidget(self.btn_prev)

        self.lbl_page = StrongBodyLabel()
        self.lbl_page.setMinimumWidth(120)
        self.lbl_page.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_page)

        self.btn_next = PushButton("下一页")
        self.btn_next.setFixedWidth(80)
        self.btn_next.clicked.connect(lambda: self._go(self._current + 1))
        layout.addWidget(self.btn_next)

        self.btn_last = PushButton("末页")
        self.btn_last.setFixedWidth(60)
        self.btn_last.clicked.connect(lambda: self._go(self._total_pages() - 1))
        layout.addWidget(self.btn_last)

        layout.addStretch()

    currentIndexChanged = pyqtSignal(int)

    def _total_pages(self):
        if self._page_size <= 0:
            return 1
        return max(1, math.ceil(self._total / self._page_size))

    def _go(self, page):
        pages = self._total_pages()
        page = max(0, min(page, pages - 1))
        if page == self._current:
            return
        self._current = page
        self._update()
        self.currentIndexChanged.emit(page)

    def _update(self):
        pages = self._total_pages()
        self.lbl_page.setText(f"第 {self._current + 1} / {pages} 页")
        self.btn_first.setEnabled(self._current > 0)
        self.btn_prev.setEnabled(self._current > 0)
        self.btn_next.setEnabled(self._current < pages - 1)
        self.btn_last.setEnabled(self._current < pages - 1)

    def setTotalNumber(self, total):
        self._total = total
        if self._current >= self._total_pages():
            self._current = max(0, self._total_pages() - 1)
        self._update()

    def setPageNumber(self, page):
        self._current = page
        self._update()

    def setPageSize(self, size):
        self._page_size = size
        self._update()


class RecordingWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._page_size = 20
        self._current_page = 0
        self._total = 0
        self._task_map = {}
        self._init_ui()
        self._load_tasks()
        self._query()

    def showEvent(self, event):
        super().showEvent(event)
        self._load_tasks()
        self._query()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        layout.addWidget(TitleLabel("录制列表"))

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(8)

        filter_bar.addWidget(SubtitleLabel("直播间"))
        self.combo_task = ComboBox()
        self.combo_task.setMinimumWidth(200)
        self.combo_task.currentIndexChanged.connect(self._on_filter_changed)
        filter_bar.addWidget(self.combo_task)

        filter_bar.addWidget(SubtitleLabel("状态"))
        self.combo_status = ComboBox()
        self.combo_status.addItems(["全部", "录制中", "已完成", "失败"])
        self.combo_status.setMinimumWidth(100)
        self.combo_status.currentIndexChanged.connect(self._on_filter_changed)
        filter_bar.addWidget(self.combo_status)

        filter_bar.addStretch()

        self.btn_refresh = PushButton("刷新")
        self.btn_refresh.clicked.connect(self._on_filter_changed)
        filter_bar.addWidget(self.btn_refresh)

        layout.addLayout(filter_bar)

        time_bar = QHBoxLayout()
        time_bar.setSpacing(8)

        time_bar.addWidget(BodyLabel("录制时间"))
        self.date_start = CalendarPicker()
        self.date_start.setFixedWidth(150)
        self.date_start.setDate(QDate.currentDate().addDays(-7))
        time_bar.addWidget(self.date_start)

        time_bar.addWidget(BodyLabel("至"))
        self.date_end = CalendarPicker()
        self.date_end.setFixedWidth(150)
        self.date_end.setDate(QDate.currentDate())
        time_bar.addWidget(self.date_end)

        time_bar.addStretch()
        layout.addLayout(time_bar)

        info_bar = QHBoxLayout()
        self.lbl_info = StrongBodyLabel("")
        info_bar.addWidget(self.lbl_info)
        info_bar.addStretch()
        layout.addLayout(info_bar)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        layout.addWidget(sep)

        self.table = TableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "直播间", "标题", "状态", "文件大小", "录制时间", "ID"
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 250)
        self.table.setColumnWidth(2, 80)
        self.table.setColumnWidth(3, 100)
        self.table.setColumnHidden(5, True)
        self.table.setSelectionBehavior(TableWidget.SelectRows)
        self.table.setEditTriggers(TableWidget.NoEditTriggers)
        self.table.doubleClicked.connect(self._on_open_file)
        layout.addWidget(self.table)

        btn_bar = QHBoxLayout()
        btn_bar.addStretch()

        self.btn_delete = PushButton("删除")
        self.btn_delete.clicked.connect(self._on_delete)
        btn_bar.addWidget(self.btn_delete)

        self.btn_open = PushButton("打开文件")
        self.btn_open.clicked.connect(self._on_open_file)
        btn_bar.addWidget(self.btn_open)

        self.btn_open_folder = PushButton("打开目录")
        self.btn_open_folder.clicked.connect(self._on_open_folder)
        btn_bar.addWidget(self.btn_open_folder)

        layout.addLayout(btn_bar)

        self.pagination = RecordingPaginationBar()
        self.pagination.setPageSize(self._page_size)
        self.pagination.setTotalNumber(self._total)
        self.pagination.currentIndexChanged.connect(self._on_page_changed)
        layout.addWidget(self.pagination)

    def _load_tasks(self):
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT id, owner_nickname, title FROM tasks ORDER BY id DESC"
            ).fetchall()
        finally:
            conn.close()
        self._task_map = {}
        labels = ["全部"]
        for r in rows:
            label = f"#{r['id']} {r['owner_nickname']} - {r['title']}"
            labels.append(label)
            self._task_map[label] = r["id"]
        self.combo_task.clear()
        self.combo_task.addItems(labels)
        self.combo_task.setCurrentIndex(0)

    def _on_filter_changed(self):
        self._current_page = 0
        self._query()

    def _on_page_changed(self, page: int):
        self._current_page = page
        self._query()

    def _build_where(self):
        conditions = []
        params = []
        task_label = self.combo_task.currentText()
        if task_label != "全部" and task_label in self._task_map:
            conditions.append("r.task_id = ?")
            params.append(self._task_map[task_label])
        status_text = self.combo_status.currentText()
        status_map = {"录制中": "recording", "已完成": "completed", "失败": "failed"}
        if status_text in status_map:
            conditions.append("r.status = ?")
            params.append(status_map[status_text])
        date_start = self.date_start.date.toString("yyyy-MM-dd")
        date_end = self.date_end.date.addDays(1).toString("yyyy-MM-dd")
        conditions.append("r.created_at >= ?")
        params.append(date_start)
        conditions.append("r.created_at < ?")
        params.append(date_end)
        where = " AND ".join(conditions)
        return ("WHERE " + where) if where else "", params

    def _query(self):
        where, params = self._build_where()
        conn = get_conn()
        try:
            cnt = conn.execute(
                f"SELECT COUNT(*) as c FROM recordings r {where}", params
            ).fetchone()["c"]
            self._total = cnt

            offset = self._current_page * self._page_size
            rows = conn.execute(
                f"""SELECT r.id, r.file_path, r.file_size, r.status,
                           r.created_at, t.web_rid, t.owner_nickname, t.title
                    FROM recordings r
                    LEFT JOIN tasks t ON t.id = r.task_id
                    {where}
                    ORDER BY r.id DESC
                    LIMIT ? OFFSET ?""",
                params + [self._page_size, offset],
            ).fetchall()
        finally:
            conn.close()

        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, self._cell(r["web_rid"]))
            self.table.setItem(i, 1, self._cell(r["title"]))
            status_map = {"recording": "录制中", "completed": "已完成", "failed": "失败"}
            self.table.setItem(i, 2, self._cell(status_map.get(r["status"], r["status"])))
            self.table.setItem(i, 3, self._cell(self._format_size(r["file_size"])))
            self.table.setItem(i, 4, self._cell(r["created_at"]))
            self.table.setItem(i, 5, self._cell(str(r["id"])))

        self.pagination.setTotalNumber(self._total)
        self.pagination.setPageNumber(self._current_page)
        self.lbl_info.setText(f"共 {self._total} 条录制记录")

    def _cell(self, text):
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item

    def _format_size(self, size):
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        elif size < 1024 * 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"
        else:
            return f"{size / (1024 * 1024 * 1024):.2f} GB"

    def _get_selected_file(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        id_item = self.table.item(row, 5)
        if not id_item:
            return None
        rec_id = int(id_item.text())
        conn = get_conn()
        try:
            r = conn.execute(
                "SELECT file_path FROM recordings WHERE id=?", (rec_id,)
            ).fetchone()
        finally:
            conn.close()
        if r and r["file_path"] and os.path.exists(r["file_path"]):
            return r["file_path"]
        return None

    def _on_open_file(self):
        path = self._get_selected_file()
        if not path:
            box = MessageBox("提示", "文件不存在或未选择", self)
            box.yesButton.setText("确定")
            box.hideCancelButton()
            box.exec()
            return
        os.startfile(path)

    def _on_open_folder(self):
        path = self._get_selected_file()
        if not path:
            box = MessageBox("提示", "文件不存在或未选择", self)
            box.yesButton.setText("确定")
            box.hideCancelButton()
            box.exec()
            return
        subprocess.run(["explorer", "/select,", path])

    def _on_delete(self):
        row = self.table.currentRow()
        if row < 0:
            return
        rec_id = int(self.table.item(row, 5).text())
        conn = get_conn()
        try:
            r = conn.execute(
                "SELECT file_path FROM recordings WHERE id=?", (rec_id,)
            ).fetchone()
        finally:
            conn.close()
        if not r:
            return
        file_path = r["file_path"]
        msg = "确定要删除这条录制记录吗？"
        if file_path and os.path.exists(file_path):
            msg += f"\n\n同时将删除文件：\n{file_path}"
        box = MessageBox("删除确认", msg, self)
        box.yesButton.setText("删除")
        box.cancelButton.setText("取消")
        if box.exec() != 1:
            return
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                box = MessageBox("错误", "文件删除失败", self)
                box.yesButton.setText("确定")
                box.hideCancelButton()
                box.exec()
                return
        conn = get_conn()
        try:
            conn.execute("DELETE FROM recordings WHERE id=?", (rec_id,))
            conn.commit()
        finally:
            conn.close()
        self._query()

    def refresh(self):
        self._load_tasks()
        self._query()
