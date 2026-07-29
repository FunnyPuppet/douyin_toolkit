import threading

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel

from qfluentwidgets import FluentWindow, NavigationItemPosition, FluentIcon, IndeterminateProgressRing

from .cookie_widget import CookieWidget
from .danmaku_widget import DanmakuWidget
from .download_widget import DownloadWidget
from .monitor_widget import MonitorWidget
from .recording_widget import RecordingWidget
from .settings_widget import SettingsWidget
from ..settings import get


class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Douyin Toolkit")
        self.resize(1200, 820)
        self.setMinimumSize(900, 600)
        self._closing = False

        self.monitor_widget = MonitorWidget()
        self.monitor_widget.setObjectName("monitorInterface")
        self.cookie_widget = CookieWidget()
        self.cookie_widget.setObjectName("cookieInterface")
        self.danmaku_widget = DanmakuWidget()
        self.danmaku_widget.setObjectName("danmakuInterface")
        self.recording_widget = RecordingWidget()
        self.recording_widget.setObjectName("recordingInterface")
        self.download_widget = DownloadWidget()
        self.download_widget.setObjectName("downloadInterface")
        self.settings_widget = SettingsWidget()
        self.settings_widget.setObjectName("settingsInterface")

        self.initNavigation()

        if get("auto_start_engine"):
            QTimer.singleShot(500, self.monitor_widget._start_monitor)

    def initNavigation(self):
        self.addSubInterface(
            self.monitor_widget,
            FluentIcon.VIDEO,
            "直播间监控",
            NavigationItemPosition.TOP,
        )
        self.addSubInterface(
            self.cookie_widget,
            FluentIcon.PEOPLE,
            "Cookie 管理",
            NavigationItemPosition.TOP,
        )
        self.addSubInterface(
            self.danmaku_widget,
            FluentIcon.MESSAGE,
            "弹幕列表",
            NavigationItemPosition.TOP,
        )
        self.addSubInterface(
            self.recording_widget,
            FluentIcon.VIDEO,
            "录制列表",
            NavigationItemPosition.TOP,
        )
        self.addSubInterface(
            self.download_widget,
            FluentIcon.DOWNLOAD,
            "作品下载",
            NavigationItemPosition.TOP,
        )
        self.addSubInterface(
            self.settings_widget,
            FluentIcon.SETTING,
            "设置",
            NavigationItemPosition.BOTTOM,
        )

    def closeEvent(self, event):
        if self._closing:
            event.accept()
            return

        recorder = self.monitor_widget.recorder
        has_recording = recorder.is_recording_any()

        if not has_recording:
            self.monitor_widget.monitor.stop()
            event.accept()
            return

        self._closing = True
        event.ignore()

        overlay = QWidget(self)
        overlay.setStyleSheet("background-color: rgba(0, 0, 0, 180);")
        overlay.setGeometry(self.rect())
        overlay.show()

        v = QVBoxLayout(overlay)
        v.setAlignment(Qt.AlignCenter)

        ring = IndeterminateProgressRing(overlay)
        ring.setFixedSize(48, 48)
        v.addWidget(ring, alignment=Qt.AlignCenter)

        lbl = QLabel("正在保存录制视频，请稍候...", overlay)
        lbl.setStyleSheet("color: white; font-size: 14px; background: transparent;")
        v.addWidget(lbl, alignment=Qt.AlignCenter)

        def _do_cleanup():
            self.monitor_widget.monitor.stop()
            self.monitor_widget.monitor.wait(3000)
            recorder.stop()
            recorder.wait(30000)
            QTimer.singleShot(0, self.close)

        threading.Thread(target=_do_cleanup, daemon=True).start()
