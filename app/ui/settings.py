from __future__ import annotations

from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from app.config import APP_DISPLAY_NAME, ConfigStore
from app.speech import VOICE_CHOICES
from app.ui.theme import get_theme


class SettingsWindow(ctk.CTkToplevel):
    def __init__(
        self,
        master: Any,
        config: ConfigStore,
        on_saved: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master)
        self.config = config
        self.on_saved = on_saved
        self.theme = get_theme(str(config.get("theme", "dark")))

        self.title(f"{APP_DISPLAY_NAME} · 设置")
        self.geometry("560x720")
        self.minsize(520, 640)
        self.configure(fg_color=self.theme.bg)
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        self._build()
        self.after(50, self._center)
        self.after(80, self.lift)

    def _build(self) -> None:
        t = self.theme
        pad = {"padx": 20, "pady": (8, 0)}

        title = ctk.CTkLabel(
            self,
            text="设置",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=22, weight="bold"),
            text_color=t.text,
        )
        title.pack(anchor="w", padx=20, pady=(18, 4))

        subtitle = ctk.CTkLabel(
            self,
            text="先拖选文字，再按快捷键。默认 Ctrl+Alt+Y（避开浏览器的 Ctrl+Shift+T）。",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=12),
            text_color=t.muted,
            wraplength=500,
            justify="left",
        )
        subtitle.pack(anchor="w", padx=20, pady=(0, 10))

        form = ctk.CTkScrollableFrame(
            self,
            fg_color=t.panel,
            corner_radius=12,
            border_width=1,
            border_color=t.border,
        )
        form.pack(fill="both", expand=True, padx=20, pady=8)

        self.api_base_var = ctk.StringVar(value=str(self.config.get("api_base", "")))
        self.api_key_var = ctk.StringVar(value=str(self.config.get("api_key", "")))
        self.model_var = ctk.StringVar(value=str(self.config.get("model", "")))
        self.hotkey_var = ctk.StringVar(value=str(self.config.get("hotkey", "")))
        self.theme_var = ctk.StringVar(value=str(self.config.get("theme", "dark")))
        self.restore_var = ctk.BooleanVar(value=bool(self.config.get("restore_clipboard", True)))
        self.timeout_var = ctk.StringVar(value=str(self.config.get("timeout_seconds", 45)))
        self.auto_speak_var = ctk.BooleanVar(value=bool(self.config.get("auto_speak", False)))
        self.start_with_windows_var = ctk.BooleanVar(
            value=bool(self.config.get("start_with_windows", True))
        )
        self.tts_engine_var = ctk.StringVar(value=str(self.config.get("tts_engine", "edge")))
        current_voice = str(self.config.get("tts_voice", "zh-CN-XiaoxiaoNeural"))
        voice_label = next((label for label, value in VOICE_CHOICES if value == current_voice), VOICE_CHOICES[0][0])
        self.tts_voice_label_var = ctk.StringVar(value=voice_label)

        self._field(form, "API Base", self.api_base_var, "例如 https://api.deepseek.com/v1")
        self._field(form, "API Key", self.api_key_var, "只保存在本机配置文件中", show="•")
        self._field(form, "模型名", self.model_var, "例如 deepseek-chat / gpt-4o-mini")
        self._field(form, "全局快捷键", self.hotkey_var, "推荐 <ctrl>+<alt>+y ；勿用浏览器常用键")
        self._field(form, "超时（秒）", self.timeout_var, "建议 30–60")

        theme_row = ctk.CTkFrame(form, fg_color="transparent")
        theme_row.pack(fill="x", **pad)
        ctk.CTkLabel(
            theme_row,
            text="主题",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=13),
            text_color=t.text,
        ).pack(anchor="w")
        ctk.CTkOptionMenu(
            theme_row,
            values=["dark", "light"],
            variable=self.theme_var,
            fg_color=t.border,
            button_color=t.accent,
            button_hover_color=t.accent_hover,
        ).pack(fill="x", pady=(6, 0))

        engine_row = ctk.CTkFrame(form, fg_color="transparent")
        engine_row.pack(fill="x", **pad)
        ctk.CTkLabel(
            engine_row,
            text="语音引擎",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=13),
            text_color=t.text,
        ).pack(anchor="w")
        ctk.CTkOptionMenu(
            engine_row,
            values=["edge", "local"],
            variable=self.tts_engine_var,
            fg_color=t.border,
            button_color=t.accent,
            button_hover_color=t.accent_hover,
        ).pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(
            engine_row,
            text="edge = 神经网络中文（更自然，需联网）· local = 系统本地语音（离线）",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=11),
            text_color=t.muted,
            wraplength=480,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        voice_row = ctk.CTkFrame(form, fg_color="transparent")
        voice_row.pack(fill="x", **pad)
        ctk.CTkLabel(
            voice_row,
            text="朗读音色（edge）",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=13),
            text_color=t.text,
        ).pack(anchor="w")
        ctk.CTkOptionMenu(
            voice_row,
            values=[label for label, _ in VOICE_CHOICES],
            variable=self.tts_voice_label_var,
            fg_color=t.border,
            button_color=t.accent,
            button_hover_color=t.accent_hover,
        ).pack(fill="x", pady=(6, 0))

        ctk.CTkCheckBox(
            form,
            text="开机自动启动（登录 Windows 后挂到托盘）",
            variable=self.start_with_windows_var,
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=13),
            text_color=t.text,
            fg_color=t.accent,
            hover_color=t.accent_hover,
        ).pack(anchor="w", padx=20, pady=(14, 8))

        ctk.CTkCheckBox(
            form,
            text="翻译完成后自动朗读",
            variable=self.auto_speak_var,
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=13),
            text_color=t.text,
            fg_color=t.accent,
            hover_color=t.accent_hover,
        ).pack(anchor="w", padx=20, pady=(4, 8))

        ctk.CTkCheckBox(
            form,
            text="翻译后恢复原剪贴板内容（推荐开启，更安全）",
            variable=self.restore_var,
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=13),
            text_color=t.text,
            fg_color=t.accent,
            hover_color=t.accent_hover,
        ).pack(anchor="w", padx=20, pady=(4, 8))

        tips = ctk.CTkLabel(
            form,
            text=(
                "隐私提示：\n"
                "· 只有你按下快捷键时才会读取当前选中文字\n"
                "· 疑似密码 / Token / 私钥会本地拦截，不会上传\n"
                "· 默认不保存翻译历史\n"
                "· 若使用云端模型，选中文本会发送到你配置的 API 服务商"
            ),
            justify="left",
            anchor="w",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=12),
            text_color=t.muted,
        )
        tips.pack(fill="x", padx=20, pady=(8, 16))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(8, 18))

        self.message = ctk.CTkLabel(
            actions,
            text="",
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=12),
            text_color=t.success,
        )
        self.message.pack(side="left")

        ctk.CTkButton(
            actions,
            text="保存",
            width=110,
            height=36,
            fg_color=t.accent,
            hover_color=t.accent_hover,
            command=self.save,
        ).pack(side="right")

        ctk.CTkButton(
            actions,
            text="取消",
            width=90,
            height=36,
            fg_color="transparent",
            border_width=1,
            border_color=t.border,
            text_color=t.text,
            hover_color=t.panel,
            command=self.destroy,
        ).pack(side="right", padx=(0, 8))

    def _field(
        self,
        parent: Any,
        label: str,
        variable: ctk.StringVar,
        placeholder: str,
        show: str | None = None,
    ) -> None:
        t = self.theme
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="x", padx=20, pady=(10, 0))
        ctk.CTkLabel(
            wrap,
            text=label,
            font=ctk.CTkFont(family="Microsoft YaHei UI", size=13),
            text_color=t.text,
        ).pack(anchor="w")
        entry = ctk.CTkEntry(
            wrap,
            textvariable=variable,
            placeholder_text=placeholder,
            height=36,
            fg_color=t.bg,
            border_color=t.border,
            text_color=t.text,
            show=show or "",
        )
        entry.pack(fill="x", pady=(6, 0))

    def save(self) -> None:
        timeout_raw = self.timeout_var.get().strip()
        try:
            timeout = int(timeout_raw)
            if timeout < 5 or timeout > 180:
                raise ValueError
        except ValueError:
            self.message.configure(text="超时秒数需为 5–180 的整数", text_color=self.theme.danger)
            return

        hotkey = self.hotkey_var.get().strip().lower()
        if "+" not in hotkey or "<" not in hotkey:
            self.message.configure(
                text="快捷键格式示例：<ctrl>+<alt>+y",
                text_color=self.theme.danger,
            )
            return

        voice_label = self.tts_voice_label_var.get().strip()
        voice_id = next((value for label, value in VOICE_CHOICES if label == voice_label), VOICE_CHOICES[0][1])
        engine = self.tts_engine_var.get().strip().lower() or "edge"
        if engine not in {"edge", "local"}:
            engine = "edge"

        self.config.update(
            {
                "api_base": self.api_base_var.get().strip(),
                "api_key": self.api_key_var.get().strip(),
                "model": self.model_var.get().strip(),
                "hotkey": hotkey,
                "theme": self.theme_var.get().strip() or "dark",
                "restore_clipboard": bool(self.restore_var.get()),
                "timeout_seconds": timeout,
                "auto_speak": bool(self.auto_speak_var.get()),
                "start_with_windows": bool(self.start_with_windows_var.get()),
                "tts_engine": engine,
                "tts_voice": voice_id,
            }
        )
        self.config.save()
        self.message.configure(text="已保存", text_color=self.theme.success)
        if self.on_saved:
            self.on_saved()
        self.after(350, self.destroy)

    def _center(self) -> None:
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"+{x}+{y}")
