import os
import sys


def _is_packaged() -> bool:
    return getattr(sys, "frozen", False)


def get_app_dir() -> str:
    if _is_packaged():
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "DouyinToolkit")
        os.makedirs(base, exist_ok=True)
        return base
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_data_file(filename: str) -> str:
    return os.path.join(get_app_dir(), filename)


def get_db_path() -> str:
    return get_data_file("douyin_toolkit.db")


def get_settings_path() -> str:
    return get_data_file("settings.json")


def get_headers_path() -> str:
    if _is_packaged():
        return os.path.join(sys._MEIPASS, "app", "headers.json")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "headers.json")


def get_recording_dir() -> str:
    from .settings import get
    d = get("recording_dir")
    if d:
        return d
    return os.path.join(get_app_dir(), "recordings")


def get_download_dir() -> str:
    from .settings import get
    d = get("download_dir")
    if d:
        return d
    return os.path.join(get_app_dir(), "downloads")
