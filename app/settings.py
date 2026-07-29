import json
import os

from .appdir import get_settings_path, get_app_dir

SETTINGS_PATH = get_settings_path()

_DEFAULTS = {
    "auto_start_boot": False,
    "auto_start_engine": False,
    "recording_dir": os.path.join(get_app_dir(), "recordings"),
    "download_dir": os.path.join(get_app_dir(), "downloads"),
}


def load_settings() -> dict:
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in _DEFAULTS.items():
                if k not in data:
                    data[k] = v
            return data
        except Exception:
            pass
    return dict(_DEFAULTS)


def save_settings(data: dict):
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get(key: str):
    return load_settings().get(key, _DEFAULTS.get(key))


def set(key: str, value):
    data = load_settings()
    data[key] = value
    save_settings(data)
