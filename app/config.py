from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any


APP_NAME = "TranslateHelper"
APP_DISPLAY_NAME = "译境"
# Avoid Ctrl+Shift+T — browsers use it for "reopen closed tab".
DEFAULT_HOTKEY = "<ctrl>+<alt>+y"
LEGACY_HOTKEYS = {"<ctrl>+<shift>+t"}

DEFAULT_CONFIG: dict[str, Any] = {
    "hotkey": DEFAULT_HOTKEY,
    "api_base": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat",
    "timeout_seconds": 45,
    "max_chars": 8000,
    "restore_clipboard": True,
    "start_with_windows": False,
    "theme": "dark",
    "auto_speak": False,
    "tts_engine": "edge",
    "tts_voice": "zh-CN-XiaoxiaoNeural",
    "tts_rate": "+0%",
}


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return config_dir() / "config.json"


class ConfigStore:
    def __init__(self) -> None:
        self._data = deepcopy(DEFAULT_CONFIG)
        self.load()

    @property
    def data(self) -> dict[str, Any]:
        return self._data

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def update(self, values: dict[str, Any]) -> None:
        for key, value in values.items():
            if key in DEFAULT_CONFIG:
                self._data[key] = value

    def load(self) -> None:
        path = config_path()
        if not path.exists():
            self.save()
            return
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            merged = deepcopy(DEFAULT_CONFIG)
            if isinstance(raw, dict):
                for key, value in raw.items():
                    if key in merged:
                        merged[key] = value
            # Auto-migrate old conflicting default hotkey.
            current_hotkey = str(merged.get("hotkey", "")).strip().lower()
            if current_hotkey in LEGACY_HOTKEYS:
                merged["hotkey"] = DEFAULT_HOTKEY
            self._data = merged
            if current_hotkey in LEGACY_HOTKEYS:
                self.save()
        except (OSError, json.JSONDecodeError, TypeError):
            self._data = deepcopy(DEFAULT_CONFIG)
            self.save()

    def save(self) -> None:
        path = config_path()
        path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def has_api_key(self) -> bool:
        return bool(str(self.get("api_key", "")).strip())
