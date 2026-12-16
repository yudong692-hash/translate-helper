from __future__ import annotations

import threading
from collections.abc import Callable

from pynput import keyboard


class HotkeyManager:
    def __init__(self, on_trigger: Callable[[], None]) -> None:
        self.on_trigger = on_trigger
        self._hotkey = "<ctrl>+<shift>+t"
        self._listener: keyboard.GlobalHotKeys | None = None
        self._lock = threading.Lock()
        self._busy = False

    @property
    def hotkey(self) -> str:
        return self._hotkey

    def start(self, hotkey: str) -> None:
        self.stop()
        self._hotkey = hotkey.strip().lower() or "<ctrl>+<shift>+t"

        def _wrapped() -> None:
            with self._lock:
                if self._busy:
                    return
                self._busy = True
            try:
                self.on_trigger()
            finally:
                with self._lock:
                    self._busy = False

        mapping = {self._hotkey: _wrapped}
        self._listener = keyboard.GlobalHotKeys(mapping)
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

    def restart(self, hotkey: str) -> None:
        self.start(hotkey)
