from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

import pystray
from PIL import Image

from app.config import APP_DISPLAY_NAME


class TrayApp:
    def __init__(
        self,
        icon_path: Path,
        hotkey_label: str,
        on_translate: Callable[[], None],
        on_settings: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self.icon_path = icon_path
        self.hotkey_label = hotkey_label
        self.on_translate = on_translate
        self.on_settings = on_settings
        self.on_quit = on_quit
        self._icon: pystray.Icon | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        image = Image.open(self.icon_path)
        menu = pystray.Menu(
            pystray.MenuItem(f"翻译选中内容（{self.hotkey_label}）", self._translate),
            pystray.MenuItem("设置", self._settings),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", self._quit),
        )
        self._icon = pystray.Icon("translate_helper", image, APP_DISPLAY_NAME, menu)
        self._thread = threading.Thread(target=self._icon.run, name="tray", daemon=True)
        self._thread.start()

    def update_hotkey_label(self, label: str) -> None:
        self.hotkey_label = label
        if self._icon is None:
            return
        self._icon.menu = pystray.Menu(
            pystray.MenuItem(f"翻译选中内容（{label}）", self._translate),
            pystray.MenuItem("设置", self._settings),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", self._quit),
        )
        self._icon.update_menu()

    def stop(self) -> None:
        if self._icon is not None:
            self._icon.stop()
            self._icon = None

    def notify(self, title: str, message: str) -> None:
        if self._icon is not None:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass

    def _translate(self, _icon: pystray.Icon | None = None, _item: pystray.MenuItem | None = None) -> None:
        self.on_translate()

    def _settings(self, _icon: pystray.Icon | None = None, _item: pystray.MenuItem | None = None) -> None:
        self.on_settings()

    def _quit(self, _icon: pystray.Icon | None = None, _item: pystray.MenuItem | None = None) -> None:
        self.on_quit()
