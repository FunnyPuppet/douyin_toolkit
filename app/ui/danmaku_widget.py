import csv
import math

from PyQt5.QtCore import Qt, pyqtSignal, QDate
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFileDialog, QFrame, QTableWidgetItem,
)
from qfluentwidgets import (
    PushButton, ComboBox, LineEdit, TableWidget, CalendarPicker,
    MessageBox, TitleLabel, SubtitleLabel, StrongBodyLabel, BodyLabel,
)

from ..db import get_conn


class PaginationBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._page_size = 50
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

    currentIndexChanged = pyqtSignal(int)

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

    def reset(self):
        self._current = 0
        self._update()


class DanmakuWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._page_size = 50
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

        layout.addWidget(TitleLabel("弹幕列表"))

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(8)

        filter_bar.addWidget(SubtitleLabel("直播间"))
        self.combo_task = ComboBox()
        self.combo_task.setMinimumWidth(200)
        self.combo_task.currentIndexChanged.connect(self._on_filter_changed)
        filter_bar.addWidget(self.combo_task)

        self.edit_keyword = LineEdit()
        self.edit_keyword.setPlaceholderText("搜索弹幕内容...")
        self.edit_keyword.setMinimumWidth(200)
        self.edit_keyword.returnPressed.connect(self._on_filter_changed)
        filter_bar.addWidget(self.edit_keyword)

        self.btn_search = PushButton("搜索")
        self.btn_search.clicked.connect(self._on_filter_changed)
        filter_bar.addWidget(self.btn_search)

        filter_bar.addStretch()

        self.btn_export = PushButton("导出 CSV")
        self.btn_export.clicked.connect(self._on_export)
        filter_bar.addWidget(self.btn_export)

        layout.addLayout(filter_bar)

        time_bar = QHBoxLayout()
        time_bar.setSpacing(8)

        time_bar.addWidget(BodyLabel("采集时间"))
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
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["用户", "弹幕内容", "时间戳", "采集时间"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 400)
        self.table.setColumnWidth(2, 120)
        self.table.setSelectionBehavior(TableWidget.SelectRows)
        self.table.setEditTriggers(TableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        self.pagination = PaginationBar()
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
            conditions.append("d.task_id = ?")
            params.append(self._task_map[task_label])
        keyword = self.edit_keyword.text().strip()
        if keyword:
            conditions.append("d.content LIKE ?")
            params.append(f"%{keyword}%")
        date_start = self.date_start.date.toString("yyyy-MM-dd")
        date_end = self.date_end.date.addDays(1).toString("yyyy-MM-dd")
        conditions.append("d.created_at >= ?")
        params.append(date_start)
        conditions.append("d.created_at < ?")
        params.append(date_end)
        where = " AND ".join(conditions)
        return ("WHERE " + where) if where else "", params

    def _query(self):
        where, params = self._build_where()
        conn = get_conn()
        try:
            cnt = conn.execute(
                f"SELECT COUNT(*) as c FROM danmaku d {where}", params
            ).fetchone()["c"]
            self._total = cnt

            offset = self._current_page * self._page_size
            rows = conn.execute(
                f"""SELECT d.id, d.nickname, d.content, d.timestamp, d.created_at,
                           t.owner_nickname, t.title
                    FROM danmaku d
                    LEFT JOIN tasks t ON t.id = d.task_id
                    {where}
                    ORDER BY d.id DESC
                    LIMIT ? OFFSET ?""",
                params + [self._page_size, offset],
            ).fetchall()
        finally:
            conn.close()

        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, self._cell(r["nickname"]))
            self.table.setItem(i, 1, self._cell(r["content"]))
            self.table.setItem(i, 2, self._cell(str(r["timestamp"])))
            self.table.setItem(i, 3, self._cell(r["created_at"]))

        self.pagination.setTotalNumber(self._total)
        self.pagination.setPageNumber(self._current_page)
        self.lbl_info.setText(f"共 {self._total} 条弹幕")

    def _cell(self, text):
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item

    def _on_export(self):
        where, params = self._build_where()
        conn = get_conn()
        try:
            rows = conn.execute(
                f"""SELECT d.id, t.owner_nickname, t.title, d.nickname, d.content,
                           d.timestamp, d.created_at
                    FROM danmaku d
                    LEFT JOIN tasks t ON t.id = d.task_id
                    {where}
                    ORDER BY d.id DESC""",
                params,
            ).fetchall()
        finally:
            conn.close()

        if not rows:
            box = MessageBox("导出", "没有可导出的弹幕数据", self)
            box.yesButton.setText("确定")
            box.hideCancelButton()
            box.exec()
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "导出弹幕", "弹幕数据.csv", "CSV Files (*.csv)"
        )
        if not path:
            return

        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "直播间", "标题", "用户", "弹幕内容", "时间戳", "采集时间"])
            for r in rows:
                writer.writerow([
                    r["id"],
                    r["owner_nickname"],
                    r["title"],
                    r["nickname"],
                    r["content"],
                    r["timestamp"],
                    r["created_at"],
                ])

        box = MessageBox("导出成功", f"已导出 {len(rows)} 条弹幕到：\n{path}", self)
        box.yesButton.setText("确定")
        box.hideCancelButton()
        box.exec()

    def refresh(self):
        self._load_tasks()
        self._query()
