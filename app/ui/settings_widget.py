from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel
from qfluentwidgets import (
    TitleLabel, StrongBodyLabel, BodyLabel, SwitchButton,
    PushButton, MessageBox,
)

from ..settings import load_settings, save_settings
from ..utils.autostart import set_autostart, is_autostart


class SettingsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._settings = load_settings()
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        layout.addWidget(TitleLabel("设置"))

        card1 = self._make_card(
            "开机自启",
            "开机时自动启动 Douyin Toolkit",
            "auto_start_boot",
        )
        layout.addWidget(card1)

        card2 = self._make_card(
            "启动自动开启引擎",
            "打开程序后自动启动监控引擎",
            "auto_start_engine",
        )
        layout.addWidget(card2)

        card3 = self._make_dir_card("录制视频目录", "recording_dir", "录制的视频将保存到此目录")
        layout.addWidget(card3)

        card4 = self._make_dir_card("下载视频目录", "download_dir", "下载的视频和评论将保存到此目录")
        layout.addWidget(card4)

        layout.addStretch()

    def _make_card(self, title: str, desc: str, key: str) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet("QFrame { border: 1px solid #333; border-radius: 8px; padding: 12px; }")
        h = QVBoxLayout(frame)
        h.setSpacing(6)

        row = QHBoxLayout()
        row.addWidget(StrongBodyLabel(title))
        row.addStretch()
        sw = SwitchButton()
        sw.setOffText("")
        sw.setOnText("")
        sw.setChecked(self._settings.get(key, False))
        sw.checkedChanged.connect(lambda checked, k=key: self._on_switch(k, checked))
        sw.setFixedSize(50, 30)
        row.addWidget(sw)
        h.addLayout(row)

        h.addWidget(self._make_desc(desc))
        return frame

    def _make_dir_card(self, title: str, key: str, desc: str) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet("QFrame { border: 1px solid #333; border-radius: 8px; padding: 12px; }")
        h = QVBoxLayout(frame)
        h.setSpacing(6)

        h.addWidget(StrongBodyLabel(title))

        row = QHBoxLayout()
        lbl = QLabel(self._settings.get(key, ""))
        lbl.setWordWrap(True)
        lbl.setStyleSheet("QLabel { font-size: 13px; color: #ccc; }")
        row.addWidget(lbl, 1)

        btn = PushButton("选择目录")
        btn.clicked.connect(lambda: self._on_select_dir(key, lbl))
        row.addWidget(btn)
        h.addLayout(row)

        h.addWidget(self._make_desc(desc))
        return frame

    def _make_desc(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setStyleSheet("QLabel { font-size: 12px; color: #888; }")
        return lbl

    def _on_switch(self, key: str, checked: bool):
        self._settings[key] = checked
        save_settings(self._settings)
        if key == "auto_start_boot":
            try:
                set_autostart(checked)
            except Exception as e:
                box = MessageBox("错误", f"设置开机自启失败：{e}", self)
                box.yesButton.setText("确定")
                box.hideCancelButton()
                box.exec()

    def _on_select_dir(self, key: str, lbl):
        from PyQt5.QtWidgets import QFileDialog
        d = QFileDialog.getExistingDirectory(self, "选择目录", self._settings.get(key, ""))
        if d:
            self._settings[key] = d
            save_settings(self._settings)
            lbl.setText(d)

    def get_recording_dir(self) -> str:
        return self._settings.get("recording_dir", "")

    def get_auto_start_engine(self) -> bool:
        return self._settings.get("auto_start_engine", False)
