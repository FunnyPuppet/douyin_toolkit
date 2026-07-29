from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget, QHeaderView, QFrame, QTableWidgetItem, QGridLayout

from qfluentwidgets import (
    PrimaryPushButton, PushButton, TableWidget, LineEdit, PlainTextEdit,
    CheckBox, BodyLabel, SubtitleLabel, CaptionLabel, MessageBoxBase,
    MessageBox, ComboBox, RadioButton,
)

from ..db import get_conn


def show_info(parent, title, content):
    box = MessageBox(title, content, parent)
    box.yesButton.setText("确定")
    box.hideCancelButton()
    box.exec_()


def show_warning(parent, title, content):
    box = MessageBox(title, content, parent)
    box.yesButton.setText("确定")
    box.hideCancelButton()
    box.exec_()


def confirm(parent, title, content) -> bool:
    box = MessageBox(title, content, parent)
    box.yesButton.setText("确定")
    box.cancelButton.setText("取消")
    return box.exec_() == MessageBox.Accepted


class CookieDialog(MessageBoxBase):
    def __init__(self, parent=None, cookie_data=None):
        super().__init__(parent)
        self.cookie_data = cookie_data

        self.titleLabel = SubtitleLabel("编辑 Cookie" if cookie_data else "添加新 Cookie")
        self.viewLayout.addWidget(self.titleLabel)

        self.name_edit = LineEdit()
        self.name_edit.setPlaceholderText("例如: 账号1、主账号")
        self.viewLayout.addWidget(self.name_edit)

        self.cookie_edit = PlainTextEdit()
        self.cookie_edit.setPlaceholderText(
            "完整的 Cookie 字符串\n"
            "例如: ttwid=1%2...; odin_tt=...; csrf_session_id=..."
        )
        self.cookie_edit.setMinimumHeight(120)
        self.viewLayout.addWidget(self.cookie_edit)

        self.remark_edit = LineEdit()
        self.remark_edit.setPlaceholderText("备注信息 (可选)")
        self.viewLayout.addWidget(self.remark_edit)

        self.active_cb = CheckBox("立即启用此 Cookie")
        self.viewLayout.addWidget(self.active_cb)

        self.yesButton.setText("确定")
        self.cancelButton.setText("取消")

        self.widget.setMinimumWidth(500)
        self.yesButton.clicked.disconnect()
        self.yesButton.clicked.connect(self.__onYesButtonClicked)

        if cookie_data:
            self._load_data(cookie_data)

    def _load_data(self, data):
        self.name_edit.setText(data["name"])
        self.cookie_edit.setPlainText(data["cookie"])
        self.remark_edit.setText(data["remark"])
        self.active_cb.setChecked(bool(data["is_active"]))

    def __onYesButtonClicked(self):
        if self.validate():
            self.accept()

    def get_data(self):
        return {
            "name": self.name_edit.text().strip(),
            "cookie": self.cookie_edit.toPlainText().strip(),
            "remark": self.remark_edit.text().strip(),
            "is_active": 1 if self.active_cb.isChecked() else 0,
        }


class AddTaskDialog(MessageBoxBase):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.titleLabel = SubtitleLabel("添加新任务")
        self.viewLayout.addWidget(self.titleLabel)

        self.hintLabel = BodyLabel("输入抖音直播间 URL 或 Room ID:")
        self.viewLayout.addWidget(self.hintLabel)

        self.input_edit = LineEdit()
        self.input_edit.setPlaceholderText("例如: https://live.douyin.com/123456789 或 123456789")
        self.viewLayout.addWidget(self.input_edit)

        cookie_label = BodyLabel("选择 Cookie:")
        self.viewLayout.addWidget(cookie_label)

        self.cookie_combo = ComboBox()
        self._load_cookies()
        self.viewLayout.addWidget(self.cookie_combo)

        action_label = BodyLabel("任务操作:")
        self.viewLayout.addWidget(action_label)

        action_layout = QHBoxLayout()
        self.radio_none = RadioButton("仅监控")
        self.radio_danmaku = RadioButton("采集弹幕")
        self.radio_record = RadioButton("录制视频")
        self.radio_both = RadioButton("弹幕+录制")
        self.radio_none.setChecked(True)
        action_layout.addWidget(self.radio_none)
        action_layout.addWidget(self.radio_danmaku)
        action_layout.addWidget(self.radio_record)
        action_layout.addWidget(self.radio_both)
        action_layout.addStretch()
        self.viewLayout.addLayout(action_layout)

        self.yesButton.setText("添加")
        self.cancelButton.setText("取消")

        self.widget.setMinimumWidth(480)
        self.yesButton.clicked.disconnect()
        self.yesButton.clicked.connect(self.__onYesButtonClicked)

    def _load_cookies(self):
        conn = get_conn()
        try:
            rows = conn.execute("SELECT id, name FROM cookies WHERE is_active=1 ORDER BY id DESC").fetchall()
        finally:
            conn.close()
        self.cookie_combo.addItem("随机 (使用启用的 Cookie)", userData=None)
        for r in rows:
            self.cookie_combo.addItem(f"{r['name']}", userData=r["id"])

    def __onYesButtonClicked(self):
        if self.validate():
            self.accept()

    def get_text(self) -> str:
        return self.input_edit.text().strip()

    def get_cookie_id(self) -> int | None:
        return self.cookie_combo.currentData()

    def get_action(self) -> tuple[bool, bool]:
        if self.radio_danmaku.isChecked():
            return True, False
        if self.radio_record.isChecked():
            return False, True
        if self.radio_both.isChecked():
            return True, True
        return False, False


class CookieWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        header = QHBoxLayout()
        title = SubtitleLabel("Cookie 管理")
        header.addWidget(title)

        hint = CaptionLabel("添加抖音 Cookie 以启用直播间监控功能")
        header.addWidget(hint)
        header.addStretch()
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.btn_add = PrimaryPushButton("＋ 添加 Cookie")
        self.btn_edit = PushButton("编辑")
        self.btn_delete = PushButton("删除")
        self.btn_active = PushButton("设为启用")
        self.btn_refresh = PushButton("刷新")

        for btn in (self.btn_edit, self.btn_delete, self.btn_active):
            btn.setEnabled(False)

        toolbar.addWidget(self.btn_add)
        toolbar.addWidget(self.btn_edit)
        toolbar.addWidget(self.btn_delete)
        toolbar.addWidget(self.btn_active)
        toolbar.addWidget(self.btn_refresh)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        container = QFrame()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(16, 16, 16, 16)

        self.table = TableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["名称", "Cookie", "状态", "备注", "创建时间", "ID"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.setColumnHidden(5, True)
        self.table.setSelectionBehavior(TableWidget.SelectRows)
        self.table.setSelectionMode(TableWidget.SingleSelection)
        self.table.setEditTriggers(TableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        container_layout.addWidget(self.table)
        layout.addWidget(container)

        footer = CaptionLabel("提示: Cookie 用于抖音 API 请求认证，请确保添加有效的 Cookie 并设为启用")
        layout.addWidget(footer)

        self.btn_add.clicked.connect(self._on_add)
        self.btn_edit.clicked.connect(self._on_edit)
        self.btn_delete.clicked.connect(self._on_delete)
        self.btn_active.clicked.connect(self._on_set_active)
        self.btn_refresh.clicked.connect(self._load_data)

    def _on_selection_changed(self):
        row = self.table.currentRow()
        has = row >= 0
        self.btn_edit.setEnabled(has)
        self.btn_delete.setEnabled(has)
        self.btn_active.setEnabled(has)
        if has:
            status_item = self.table.item(row, 2)
            if status_item and "已启用" in status_item.text():
                self.btn_active.setText("禁用")
            else:
                self.btn_active.setText("启用")
        else:
            self.btn_active.setText("启用")

    def _load_data(self):
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM cookies ORDER BY is_active DESC, id DESC"
            ).fetchall()
        finally:
            conn.close()

        self.table.setRowCount(0)
        for r in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(r["name"]))
            cookie_preview = r["cookie"][:60] + "..." if len(r["cookie"]) > 60 else r["cookie"]
            self.table.setItem(row, 1, QTableWidgetItem(cookie_preview))

            active = bool(r["is_active"])
            status_text = "● 已启用" if active else "○ 未启用"
            status_item = QTableWidgetItem(status_text)
            status_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, status_item)

            self.table.setItem(row, 3, QTableWidgetItem(r["remark"]))
            self.table.setItem(row, 4, QTableWidgetItem(r["created_at"]))
            self.table.setItem(row, 5, QTableWidgetItem(str(r["id"])))

    def _get_dependent_tasks(self, cid: int) -> list:
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT id, web_rid, title, status FROM tasks WHERE cookie_id=?",
                (cid,),
            ).fetchall()
        finally:
            conn.close()
        return rows

    def _delete_cookie_and_tasks(self, cid: int):
        conn = get_conn()
        try:
            conn.execute("DELETE FROM tasks WHERE cookie_id=?", (cid,))
            conn.execute("DELETE FROM cookies WHERE id=?", (cid,))
            conn.commit()
        finally:
            conn.close()

    def _get_selected_id(self) -> int:
        row = self.table.currentRow()
        if row < 0:
            return 0
        return int(self.table.item(row, 5).text())

    def _on_add(self):
        dlg = CookieDialog(self)
        if dlg.exec_() == MessageBoxBase.Accepted:
            data = dlg.get_data()
            if not data["cookie"]:
                show_warning(self, "警告", "Cookie 内容不能为空")
                return
            conn = get_conn()
            try:
                if data["is_active"]:
                    conn.execute("UPDATE cookies SET is_active=0")
                conn.execute(
                    "INSERT INTO cookies (name, cookie, is_active, remark) VALUES (?,?,?,?)",
                    (data["name"], data["cookie"], data["is_active"], data["remark"]),
                )
                conn.commit()
            finally:
                conn.close()
            self._load_data()

    def _on_edit(self):
        cid = self._get_selected_id()
        if not cid:
            return
        conn = get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM cookies WHERE id=?", (cid,)
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return
        dlg = CookieDialog(self, cookie_data=row)
        if dlg.exec_() == MessageBoxBase.Accepted:
            data = dlg.get_data()
            if not data["cookie"]:
                show_warning(self, "警告", "Cookie 内容不能为空")
                return
            conn = get_conn()
            try:
                conn.execute(
                    "UPDATE cookies SET name=?, cookie=?, is_active=?, remark=?, "
                    "updated_at=datetime('now','localtime') WHERE id=?",
                    (data["name"], data["cookie"], data["is_active"], data["remark"], cid),
                )
                conn.commit()
            finally:
                conn.close()
            selected_row = self.table.currentRow()
            self._load_data()
            if selected_row >= 0 and selected_row < self.table.rowCount():
                self.table.selectRow(selected_row)

    def _on_delete(self):
        cid = self._get_selected_id()
        if not cid:
            return
        tasks = self._get_dependent_tasks(cid)
        if tasks:
            lines = "\n".join(
                f"  · 任务 #{t['id']} ({t['web_rid']}) {t['title']}" for t in tasks
            )
            msg = f"该 Cookie 被以下 {len(tasks)} 个监控任务使用：\n\n{lines}\n\n删除 Cookie 将同时删除这些任务，确定继续？"
        else:
            msg = "确定要删除该 Cookie 吗？"
        if not confirm(self, "确认删除", msg):
            return
        self._delete_cookie_and_tasks(cid)
        self._load_data()

    def _on_set_active(self):
        cid = self._get_selected_id()
        if not cid:
            return
        conn = get_conn()
        try:
            row = conn.execute("SELECT is_active FROM cookies WHERE id=?", (cid,)).fetchone()
            if not row:
                return
            new_status = 0 if row["is_active"] else 1
        finally:
            conn.close()

        if new_status == 0:
            tasks = self._get_dependent_tasks(cid)
            if tasks:
                lines = "\n".join(
                    f"  · 任务 #{t['id']} ({t['web_rid']}) {t['title']}" for t in tasks
                )
                msg = f"禁用后该 Cookie 将无法继续使用。\n\n以下 {len(tasks)} 个监控任务依赖此 Cookie：\n\n{lines}\n\n禁用将同时删除这些任务，确定继续？"
                if not confirm(self, "确认禁用", msg):
                    return
                self._delete_cookie_and_tasks(cid)
            else:
                conn = get_conn()
                try:
                    conn.execute(
                        "UPDATE cookies SET is_active=0, updated_at=datetime('now','localtime') WHERE id=?",
                        (cid,),
                    )
                    conn.commit()
                finally:
                    conn.close()
        else:
            conn = get_conn()
            try:
                conn.execute(
                    "UPDATE cookies SET is_active=1, updated_at=datetime('now','localtime') WHERE id=?",
                    (cid,),
                )
                conn.commit()
            finally:
                conn.close()

        selected_row = self.table.currentRow()
        self._load_data()
        if selected_row >= 0 and selected_row < self.table.rowCount():
            self.table.selectRow(selected_row)