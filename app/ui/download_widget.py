from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFrame, QTextEdit
from qfluentwidgets import (
    TitleLabel, SubtitleLabel, StrongBodyLabel,
    PushButton, ComboBox, CheckBox, RadioButton, LineEdit,
    MessageBox,
)

from ..db import get_conn
from ..settings import get
from ..downloader.single_download import SingleDownload
from ..downloader.user_download import UserDownload
from ..downloader.keyword_download import KeywordDownload


def _msg_info(parent, title, content):
    box = MessageBox(title, content, parent)
    box.yesButton.setText("确定")
    box.hideCancelButton()
    box.exec_()


class DownloadWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._task = None
        self._init_ui()

    def showEvent(self, event):
        super().showEvent(event)
        self._load_cookies()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        layout.addWidget(TitleLabel("作品下载"))

        cookie_bar = QHBoxLayout()
        cookie_bar.setSpacing(8)
        cookie_bar.addWidget(SubtitleLabel("Cookie"))
        self.combo_cookie = ComboBox()
        self.combo_cookie.setMinimumWidth(300)
        cookie_bar.addWidget(self.combo_cookie)
        cookie_bar.addStretch()
        layout.addLayout(cookie_bar)
        self._load_cookies()

        type_bar = QHBoxLayout()
        type_bar.setSpacing(16)
        type_bar.addWidget(StrongBodyLabel("下载类型"))
        self.chk_video = CheckBox("视频")
        self.chk_video.setChecked(True)
        type_bar.addWidget(self.chk_video)
        self.chk_comment = CheckBox("评论")
        self.chk_comment.setChecked(True)
        type_bar.addWidget(self.chk_comment)
        type_bar.addStretch()
        layout.addLayout(type_bar)

        mode_bar = QHBoxLayout()
        mode_bar.setSpacing(16)
        mode_bar.addWidget(StrongBodyLabel("下载模式"))
        self.radio_single = RadioButton("单个作品")
        self.radio_single.setChecked(True)
        self.radio_single.toggled.connect(self._on_mode_changed)
        mode_bar.addWidget(self.radio_single)
        self.radio_user = RadioButton("用户主页")
        self.radio_user.toggled.connect(self._on_mode_changed)
        mode_bar.addWidget(self.radio_user)
        self.radio_keyword = RadioButton("关键词搜索")
        self.radio_keyword.toggled.connect(self._on_mode_changed)
        mode_bar.addWidget(self.radio_keyword)
        mode_bar.addStretch()
        layout.addLayout(mode_bar)

        self.panel_single = self._make_panel("作品ID", "输入作品链接或ID（如 https://www.douyin.com/video/xxxxx）")
        self.panel_user = self._make_panel("用户ID", "输入用户sec_user_id（从用户主页URL获取）")
        self.panel_keyword = self._make_panel("关键词", "输入搜索关键词")
        layout.addWidget(self.panel_single)
        layout.addWidget(self.panel_user)
        layout.addWidget(self.panel_keyword)
        self.panel_user.hide()
        self.panel_keyword.hide()

        btn_bar = QHBoxLayout()
        btn_bar.addStretch()
        self.btn_start = PushButton("开始下载")
        self.btn_start.clicked.connect(self._on_start)
        btn_bar.addWidget(self.btn_start)
        self.btn_stop = PushButton("停止")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop)
        btn_bar.addWidget(self.btn_stop)
        layout.addLayout(btn_bar)

        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumHeight(200)
        self.log_area.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #333;
                border-radius: 4px;
                font-family: Consolas, monospace;
                padding: 8px;
            }
        """)
        layout.addWidget(self.log_area)

    def _make_panel(self, label: str, placeholder: str) -> QFrame:
        frame = QFrame()
        h = QHBoxLayout(frame)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        h.addWidget(StrongBodyLabel(label))
        edit = LineEdit()
        edit.setPlaceholderText(placeholder)
        edit.setMinimumWidth(400)
        h.addWidget(edit, 1)
        if not hasattr(self, "_param_edits"):
            self._param_edits = {}
        self._param_edits[label] = edit
        return frame

    def _load_cookies(self):
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT id, name FROM cookies WHERE is_active=1 ORDER BY id DESC"
            ).fetchall()
        finally:
            conn.close()
        self._cookie_map = {}
        labels = []
        for r in rows:
            labels.append(r["name"])
            self._cookie_map[r["name"]] = r["id"]
        self.combo_cookie.clear()
        if labels:
            self.combo_cookie.addItems(labels)

    def _on_mode_changed(self):
        self.panel_single.hide()
        self.panel_user.hide()
        self.panel_keyword.hide()
        if self.radio_single.isChecked():
            self.panel_single.show()
        elif self.radio_user.isChecked():
            self.panel_user.show()
        else:
            self.panel_keyword.show()

    def _get_cookie(self) -> str:
        label = self.combo_cookie.currentText()
        if not label or label not in self._cookie_map:
            return ""
        cookie_id = self._cookie_map[label]
        conn = get_conn()
        try:
            row = conn.execute("SELECT cookie FROM cookies WHERE id=?", (cookie_id,)).fetchone()
        finally:
            conn.close()
        return row["cookie"] if row else ""

    def _on_start(self):
        cookie = self._get_cookie()
        if not cookie:
            _msg_info(self, "提示", "请先选择有效的 Cookie")
            return

        ac = self.chk_video.isChecked()
        cc = self.chk_comment.isChecked()
        if not ac and not cc:
            _msg_info(self, "提示", "请至少选择一项下载类型")
            return

        save_dir = get("download_dir")
        if not save_dir:
            _msg_info(self, "提示", "请先在设置中配置下载目录")
            return

        if self.radio_single.isChecked():
            awe_id = self._param_edits["作品ID"].text().strip()
            if not awe_id:
                _msg_info(self, "提示", "请输入作品ID")
                return
            if "/" in awe_id:
                parts = awe_id.rstrip("/").split("/")
                awe_id = parts[-1]
            self._task = SingleDownload("", awe_id, cookie, ac, cc, save_dir)
        elif self.radio_user.isChecked():
            user_id = self._param_edits["用户ID"].text().strip()
            if not user_id:
                _msg_info(self, "提示", "请输入用户ID")
                return
            self._task = UserDownload(user_id, cookie, ac, cc, save_dir)
        else:
            keyword = self._param_edits["关键词"].text().strip()
            if not keyword:
                _msg_info(self, "提示", "请输入关键词")
                return
            self._task = KeywordDownload(keyword, cookie, ac, cc, save_dir)

        self._task.log_signal.connect(self._on_log)
        self._task.finished_signal.connect(self._on_finished)
        self._task.start()

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.log_area.clear()
        self._on_log("开始下载...")

    def _on_stop(self):
        if self._task:
            self._task.stop()
            self._on_log("正在停止...")

    def _on_log(self, msg: str):
        self.log_area.append(msg)
        self.log_area.verticalScrollBar().setValue(self.log_area.verticalScrollBar().maximum())

    def _on_finished(self, ok: bool):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._on_log("下载任务已结束")
        self._task = None

    def refresh(self):
        self._load_cookies()
