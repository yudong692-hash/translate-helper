from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from app.config import APP_DISPLAY_NAME
from app.ui.theme import Theme, get_theme


class ResultPopup(ctk.CTkToplevel):
    """Floating result window near the cursor."""

    def __init__(
        self,
        master: tk.Misc,
        theme_name: str = "dark",
        on_open_settings: Callable[[], None] | None = None,
        on_retry: Callable[[], None] | None = None,
        on_speak: Callable[[], None] | None = None,
        on_stop_speak: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master)
        self.on_open_settings = on_open_settings
        self.on_retry = on_retry
        self.on_speak = on_speak
        self.on_stop_speak = on_stop_speak
        self.theme = get_theme(theme_name)
        self._drag_x = 0
        self._drag_y = 0
        self._source_text = ""
        self._result_text = ""
        self._closed = False
        self._speaking = False

        self.withdraw()
        self.title(APP_DISPLAY_NAME)
        self.geometry("520x420")
        self.minsize(420, 320)
        self.attributes("-topmost", True)
        self.configure(fg_color=self.theme.bg)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())

        self._build()

    def _build(self) -> None:
        t = self.theme
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color=t.panel, corner_radius=0, height=48)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        header.bind("<ButtonPress-1>", self._start_drag)
        header.bind("<B1-Motion>", self._on_drag)

        self.title_label = ctk.CTkLabel(
            header,
            text=APP_DISPLAY_NAME,
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=15, weight="bold"),
            text_color=t.text,
        )
        self.title_label.grid(row=0, column=0, padx=(16, 8), pady=12, sticky="w")
        self.title_label.bind("<ButtonPress-1>", self._start_drag)
        self.title_label.bind("<B1-Motion>", self._on_drag)

        self.status_label = ctk.CTkLabel(
            header,
            text="",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=12),
            text_color=t.muted,
        )
        self.status_label.grid(row=0, column=1, sticky="w")

        close_btn = ctk.CTkButton(
            header,
            text="✕",
            width=36,
            height=28,
            fg_color="transparent",
            hover_color=t.border,
            text_color=t.muted,
            command=self.close,
        )
        close_btn.grid(row=0, column=2, padx=10)

        meta = ctk.CTkFrame(self, fg_color="transparent")
        meta.grid(row=1, column=0, sticky="ew", padx=16, pady=(10, 0))
        meta.grid_columnconfigure(0, weight=1)

        self.source_preview = ctk.CTkLabel(
            meta,
            text="",
            anchor="w",
            justify="left",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color=t.muted,
            wraplength=460,
        )
        self.source_preview.grid(row=0, column=0, sticky="ew")

        body = ctk.CTkFrame(self, fg_color=t.panel, corner_radius=12, border_width=1, border_color=t.border)
        body.grid(row=2, column=0, sticky="nsew", padx=16, pady=12)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.result_box = ctk.CTkTextbox(
            body,
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=14),
            fg_color=t.panel,
            text_color=t.text,
            wrap="word",
            activate_scrollbars=True,
        )
        self.result_box.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.result_box.configure(state="disabled")

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 14))
        footer.grid_columnconfigure(0, weight=1)

        hint = ctk.CTkLabel(
            footer,
            text="Esc 关闭 · 不会保存翻译历史",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=11),
            text_color=t.muted,
        )
        hint.grid(row=0, column=0, sticky="w")

        self.speak_btn = ctk.CTkButton(
            footer,
            text="朗读",
            width=72,
            height=32,
            fg_color=t.accent,
            hover_color=t.accent_hover,
            text_color="#FFFFFF",
            command=self._toggle_speak,
        )
        self.speak_btn.grid(row=0, column=1, padx=(8, 0))

        self.copy_btn = ctk.CTkButton(
            footer,
            text="复制",
            width=72,
            height=32,
            fg_color=t.border,
            hover_color=t.accent,
            text_color=t.text,
            command=self.copy_result,
        )
        self.copy_btn.grid(row=0, column=2, padx=(8, 0))

        self.retry_btn = ctk.CTkButton(
            footer,
            text="重试",
            width=64,
            height=32,
            fg_color=t.border,
            hover_color=t.accent,
            text_color=t.text,
            command=self._retry,
        )
        self.retry_btn.grid(row=0, column=3, padx=(8, 0))

        self.settings_btn = ctk.CTkButton(
            footer,
            text="设置",
            width=64,
            height=32,
            fg_color="transparent",
            border_width=1,
            border_color=t.border,
            hover_color=t.panel,
            text_color=t.text,
            command=self._settings,
        )
        self.settings_btn.grid(row=0, column=4, padx=(8, 0))

    def apply_theme(self, theme_name: str) -> None:
        self.theme = get_theme(theme_name)
        # Recreate is heavy; for live switch, reopen is enough. Keep method for API symmetry.

    def show_loading(self, source: str) -> None:
        self._closed = False
        self._source_text = source
        self._result_text = ""
        self.set_speaking(False)
        self._set_source_preview(source)
        self.status_label.configure(text="正在理解…", text_color=self.theme.muted)
        self._set_result("正在分析选中内容，请稍候…")
        self._place_near_cursor()
        self.deiconify()
        self.lift()
        self.focus_force()

    def append_delta(self, delta: str) -> None:
        if self._closed:
            return
        if self._result_text == "" and self.result_box.get("1.0", "end").strip().startswith("正在分析"):
            self._set_result("")
        self._result_text += delta
        self.result_box.configure(state="normal")
        self.result_box.delete("1.0", "end")
        self.result_box.insert("1.0", self._result_text)
        self.result_box.see("end")
        self.result_box.configure(state="disabled")
        self.status_label.configure(text="生成中…", text_color=self.theme.accent)

    def show_success(self, text: str) -> None:
        if self._closed:
            return
        self._result_text = text
        self._set_result(text)
        self.status_label.configure(text="完成", text_color=self.theme.success)

    def show_error(self, message: str) -> None:
        if self._closed:
            return
        self._result_text = message
        self._set_result(message)
        self.status_label.configure(text="出错", text_color=self.theme.danger)

    def copy_result(self) -> None:
        content = self._result_text.strip()
        if not content:
            return
        self.clipboard_clear()
        self.clipboard_append(content)
        self.status_label.configure(text="已复制", text_color=self.theme.success)

    def close(self) -> None:
        self._closed = True
        self.set_speaking(False)
        if self.on_stop_speak:
            self.on_stop_speak()
        self.withdraw()

    @property
    def is_closed(self) -> bool:
        return self._closed

    @property
    def result_text(self) -> str:
        return self._result_text

    def set_speaking(self, speaking: bool) -> None:
        self._speaking = speaking
        if speaking:
            self.speak_btn.configure(text="停止")
            self.status_label.configure(text="朗读中…", text_color=self.theme.accent)
        else:
            self.speak_btn.configure(text="朗读")

    def _toggle_speak(self) -> None:
        if self._speaking:
            if self.on_stop_speak:
                self.on_stop_speak()
            self.set_speaking(False)
            return
        if self.on_speak:
            self.on_speak()

    def _retry(self) -> None:
        if self.on_retry:
            self.on_retry()

    def _settings(self) -> None:
        if self.on_open_settings:
            self.on_open_settings()

    def _set_result(self, text: str) -> None:
        self.result_box.configure(state="normal")
        self.result_box.delete("1.0", "end")
        self.result_box.insert("1.0", text)
        self.result_box.configure(state="disabled")

    def _set_source_preview(self, source: str) -> None:
        one_line = " ".join(source.split())
        if len(one_line) > 90:
            one_line = one_line[:89] + "…"
        self.source_preview.configure(text=f"原文：{one_line}" if one_line else "")

    def _place_near_cursor(self) -> None:
        try:
            x = self.winfo_pointerx() + 16
            y = self.winfo_pointery() + 16
        except tk.TclError:
            x, y = 120, 120

        self.update_idletasks()
        width = self.winfo_width() or 520
        height = self.winfo_height() or 420
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = min(max(8, x), max(8, screen_w - width - 8))
        y = min(max(8, y), max(8, screen_h - height - 8))
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _start_drag(self, event: Any) -> None:
        self._drag_x = event.x_root - self.winfo_x()
        self._drag_y = event.y_root - self.winfo_y()

    def _on_drag(self, event: Any) -> None:
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.geometry(f"+{x}+{y}")
