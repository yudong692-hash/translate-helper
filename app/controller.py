from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path

import customtkinter as ctk

from app.autostart import apply as apply_autostart
from app.config import APP_DISPLAY_NAME, DEFAULT_HOTKEY, ConfigStore
from app.hotkey_manager import HotkeyManager
from app.iconutil import ensure_icon
from app.privacy import looks_like_secret
from app.selection import SelectionCapture, SelectionResult
from app.speech import SpeechService
from app.translator import Translator, TranslatorError
from app.tray import TrayApp
from app.ui.popup import ResultPopup
from app.ui.settings import SettingsWindow


def hotkey_to_label(hotkey: str) -> str:
    mapping = {
        "<ctrl>": "Ctrl",
        "<control>": "Ctrl",
        "<shift>": "Shift",
        "<alt>": "Alt",
        "<cmd>": "Win",
        "<win>": "Win",
    }
    parts = [p.strip() for p in hotkey.lower().split("+") if p.strip()]
    pretty: list[str] = []
    for part in parts:
        if part in mapping:
            pretty.append(mapping[part])
        else:
            pretty.append(part.strip("<>").upper())
    return "+".join(pretty) if pretty else hotkey


class App:
    def __init__(self) -> None:
        self.config = ConfigStore()
        theme = str(self.config.get("theme", "dark"))
        ctk.set_appearance_mode("Dark" if theme == "dark" else "Light")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.withdraw()
        self.root.title(APP_DISPLAY_NAME)

        self.translator = Translator(self.config)
        self.speech = SpeechService(self.config)
        self.popup: ResultPopup | None = None
        self.settings_win: SettingsWindow | None = None
        self._job_id = 0
        self._cancel = False
        self._last_source = ""
        self._last_result = ""
        self._capture_lock = threading.Lock()

        icon_path = ensure_icon(Path(__file__).resolve().parent.parent / "assets" / "icon.png")
        hotkey = str(self.config.get("hotkey", DEFAULT_HOTKEY))

        self.hotkeys = HotkeyManager(on_trigger=self._on_hotkey)
        self.tray = TrayApp(
            icon_path=icon_path,
            hotkey_label=hotkey_to_label(hotkey),
            on_translate=lambda: self._start_capture_job(from_tray=True),
            on_settings=lambda: self.root.after(0, self.open_settings),
            on_quit=lambda: self.root.after(0, self.quit),
        )

    def run(self) -> None:
        self.tray.start()
        self._sync_autostart()
        self.hotkeys.start(str(self.config.get("hotkey", DEFAULT_HOTKEY)))
        if not self.config.has_api_key():
            self.root.after(400, self.open_settings)
            self.tray.notify(APP_DISPLAY_NAME, "首次使用请先配置 API Key")
        else:
            label = hotkey_to_label(str(self.config.get("hotkey")))
            self.tray.notify(APP_DISPLAY_NAME, f"已启动。选中文字后按 {label}")
        self.root.mainloop()

    def quit(self) -> None:
        self._cancel = True
        self.speech.stop()
        self.hotkeys.stop()
        self.tray.stop()
        try:
            self.root.quit()
            self.root.destroy()
        except tk.TclError:
            pass

    def open_settings(self) -> None:
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.lift()
            self.settings_win.focus_force()
            return
        self.settings_win = SettingsWindow(
            self.root,
            self.config,
            on_saved=self._on_settings_saved,
        )

    def _on_settings_saved(self) -> None:
        theme = str(self.config.get("theme", "dark"))
        ctk.set_appearance_mode("Dark" if theme == "dark" else "Light")
        hotkey = str(self.config.get("hotkey", DEFAULT_HOTKEY))
        self.hotkeys.restart(hotkey)
        self.tray.update_hotkey_label(hotkey_to_label(hotkey))
        self._sync_autostart()
        if self.popup is not None:
            try:
                self.popup.destroy()
            except tk.TclError:
                pass
            self.popup = None

    def _sync_autostart(self) -> None:
        try:
            apply_autostart(bool(self.config.get("start_with_windows", True)))
        except OSError:
            self.tray.notify(APP_DISPLAY_NAME, "开机自启设置失败，请用管理员以外的普通用户重试")

    def _on_hotkey(self) -> None:
        # Capture on the hotkey thread FIRST — never open UI before Ctrl+C.
        self._start_capture_job(from_tray=False)

    def trigger_translate(self) -> None:
        self._start_capture_job(from_tray=True)

    def _start_capture_job(self, from_tray: bool) -> None:
        if not self._capture_lock.acquire(blocking=False):
            return
        self._cancel = False
        self.speech.stop()
        self._job_id += 1
        job_id = self._job_id
        threading.Thread(
            target=self._capture_and_translate,
            args=(job_id, from_tray),
            name=f"capture-{job_id}",
            daemon=True,
        ).start()

    def _capture_and_translate(self, job_id: int, from_tray: bool) -> None:
        try:
            # Tray click usually steals focus; warn clearly if capture fails.
            capture = SelectionCapture(
                restore_clipboard=bool(self.config.get("restore_clipboard", True))
            )
            result = capture.capture()
            if job_id != self._job_id:
                return
            self.root.after(0, lambda: self._handle_capture_result(job_id, result, from_tray))
        finally:
            self._capture_lock.release()

    def _handle_capture_result(
        self,
        job_id: int,
        result: SelectionResult,
        from_tray: bool,
    ) -> None:
        if job_id != self._job_id:
            return

        popup = self._ensure_popup()

        if not result.ok:
            msg = result.message
            if from_tray:
                msg = (
                    "没有读到选中文字。托盘菜单会抢走焦点，请改用快捷键："
                    f"{hotkey_to_label(str(self.config.get('hotkey')))}。"
                )
            popup.show_loading("")
            popup.show_error(msg)
            return

        privacy = looks_like_secret(result.text)
        if not privacy.safe:
            popup.show_loading(result.text)
            popup.show_error(privacy.reason)
            return

        if not self.config.has_api_key():
            popup.show_loading(result.text)
            popup.show_error("尚未配置 API Key。请先打开设置完成配置。")
            self.open_settings()
            return

        self._last_source = result.text
        popup.show_loading(result.text)
        threading.Thread(
            target=self._run_translate_job,
            args=(job_id, result.text),
            name=f"translate-{job_id}",
            daemon=True,
        ).start()

    def _run_translate_job(self, job_id: int, text: str) -> None:
        def on_delta(delta: str) -> None:
            if job_id != self._job_id:
                return
            self.root.after(0, lambda d=delta: self._safe_append(job_id, d))

        try:
            output = self.translator.translate_stream(
                text,
                on_delta=on_delta,
                cancel_flag=lambda: self._cancel or job_id != self._job_id,
            )
            if job_id == self._job_id:
                self.root.after(0, lambda: self._safe_success(job_id, output))
        except TranslatorError as exc:
            if job_id == self._job_id:
                msg = str(exc)
                self.root.after(0, lambda m=msg: self._safe_error(job_id, m))
        except Exception as exc:  # noqa: BLE001
            if job_id == self._job_id:
                msg = f"未知错误：{exc}"
                self.root.after(0, lambda m=msg: self._safe_error(job_id, m))

    def _ensure_popup(self) -> ResultPopup:
        if self.popup is None or not self.popup.winfo_exists():
            self.popup = ResultPopup(
                self.root,
                theme_name=str(self.config.get("theme", "dark")),
                on_open_settings=self.open_settings,
                on_retry=self._retry_last,
                on_speak=self.speak_result,
                on_stop_speak=self.stop_speaking,
            )
        return self.popup

    def speak_result(self) -> None:
        text = self._last_result.strip()
        if not text and self.popup is not None:
            text = self.popup.result_text.strip()
        if not text or text.startswith("正在分析"):
            popup = self._ensure_popup()
            popup.show_error("还没有可朗读的译文。请先完成一次翻译。")
            return

        popup = self._ensure_popup()

        def on_start() -> None:
            self.root.after(0, lambda: popup.set_speaking(True))

        def on_done(error: str | None) -> None:
            def finish() -> None:
                if self.popup is None:
                    return
                self.popup.set_speaking(False)
                if error:
                    self.popup.status_label.configure(text=error, text_color=self.popup.theme.danger)
                elif not self.popup.is_closed:
                    self.popup.status_label.configure(text="朗读完成", text_color=self.popup.theme.success)

            self.root.after(0, finish)

        self.speech.speak(text, on_start=on_start, on_done=on_done)

    def stop_speaking(self) -> None:
        self.speech.stop()
        if self.popup is not None and self.popup.winfo_exists():
            self.popup.set_speaking(False)

    def _retry_last(self) -> None:
        if not self._last_source:
            popup = self._ensure_popup()
            popup.show_loading("")
            popup.show_error("没有可重试的内容。请重新选中文字后再按快捷键。")
            return
        self._cancel = False
        self._job_id += 1
        job_id = self._job_id
        popup = self._ensure_popup()
        popup.show_loading(self._last_source)
        threading.Thread(
            target=self._run_translate_job,
            args=(job_id, self._last_source),
            name=f"translate-retry-{job_id}",
            daemon=True,
        ).start()

    def _safe_append(self, job_id: int, delta: str) -> None:
        if job_id != self._job_id or self.popup is None:
            return
        self.popup.append_delta(delta)

    def _safe_success(self, job_id: int, text: str) -> None:
        if job_id != self._job_id or self.popup is None:
            return
        self._last_result = text
        self.popup.show_success(text)
        if bool(self.config.get("auto_speak", False)):
            self.speak_result()

    def _safe_error(self, job_id: int, message: str) -> None:
        if job_id != self._job_id:
            return
        popup = self._ensure_popup()
        if popup.is_closed or not popup.winfo_viewable():
            popup.show_loading(self._last_source)
        popup.show_error(message)
