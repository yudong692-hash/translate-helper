from __future__ import annotations

import time
from dataclasses import dataclass

import pyperclip
from pynput.keyboard import Controller, Key, KeyCode


@dataclass
class SelectionResult:
    text: str
    ok: bool
    message: str = ""


class SelectionCapture:
    """Capture the current selection by briefly simulating Ctrl+C.

    Critical: must run BEFORE any of our windows take focus.
    Also releases modifier keys left over from the global hotkey.
    """

    def __init__(self, restore_clipboard: bool = True) -> None:
        self.restore_clipboard = restore_clipboard
        self._keyboard = Controller()

    def capture(self) -> SelectionResult:
        # Let the hotkey keys finish releasing so we don't send Ctrl+Alt+C etc.
        time.sleep(0.12)
        self._release_modifiers()
        time.sleep(0.04)

        try:
            previous = pyperclip.paste()
        except Exception:
            previous = ""

        marker = f"__TH_EMPTY_{time.time_ns()}__"
        try:
            pyperclip.copy(marker)
        except Exception as exc:
            return SelectionResult("", False, f"无法访问剪贴板：{exc}")

        # Confirm marker is on clipboard before sending Ctrl+C.
        for _ in range(15):
            time.sleep(0.02)
            try:
                if pyperclip.paste() == marker:
                    break
            except Exception:
                pass

        try:
            self._send_copy()
        except Exception as exc:
            self._safe_restore(previous)
            return SelectionResult("", False, f"无法发送复制快捷键：{exc}")

        text = ""
        for _ in range(40):
            time.sleep(0.025)
            try:
                current = pyperclip.paste()
            except Exception:
                continue
            if current != marker:
                text = current
                break

        if self.restore_clipboard:
            self._safe_restore(previous)

        text = (text or "").strip()
        if not text or text == marker:
            return SelectionResult(
                "",
                False,
                "没有读到选中文字。请先用鼠标拖选文本，保持选中状态，再按翻译快捷键。",
            )
        return SelectionResult(text, True)

    def _send_copy(self) -> None:
        # Prefer Win32 keybd_event path via pynput, with a second attempt.
        self._release_modifiers()
        with self._keyboard.pressed(Key.ctrl):
            self._keyboard.tap("c")

    def _release_modifiers(self) -> None:
        for key in (Key.ctrl_l, Key.ctrl_r, Key.alt_l, Key.alt_r, Key.shift_l, Key.shift_r, Key.cmd):
            try:
                self._keyboard.release(key)
            except Exception:
                pass
        # Also release generic aliases used by some backends.
        for key in (Key.ctrl, Key.alt, Key.shift):
            try:
                self._keyboard.release(key)
            except Exception:
                pass
        # Clear any stuck letter keys from the hotkey chord.
        for char in ("t", "y", "q", "d"):
            try:
                self._keyboard.release(KeyCode.from_char(char))
            except Exception:
                pass

    @staticmethod
    def _safe_restore(previous: str) -> None:
        try:
            pyperclip.copy(previous if previous is not None else "")
        except Exception:
            pass
