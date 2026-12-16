from __future__ import annotations

import asyncio
import re
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

from app.config import ConfigStore


VOICE_CHOICES = [
    ("晓晓（女声）", "zh-CN-XiaoxiaoNeural"),
    ("云希（男声）", "zh-CN-YunxiNeural"),
    ("云扬（男声）", "zh-CN-YunyangNeural"),
    ("晓伊（女声）", "zh-CN-XiaoyiNeural"),
]


def prepare_speech_text(text: str, max_chars: int = 1200) -> str:
    """Make translation output more natural for TTS."""
    cleaned = text.strip()
    if not cleaned:
        return ""

    # Drop fenced code blocks — keep a short cue instead of reading raw code.
    cleaned = re.sub(
        r"```[\s\S]*?```",
        "。以下代码已省略。",
        cleaned,
    )
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"[#>*_\-]{1,}", " ", cleaned)
    cleaned = re.sub(r"https?://\S+", "链接", cleaned)
    cleaned = re.sub(r"\s+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = cleaned.strip()

    if len(cleaned) > max_chars:
        cleaned = cleaned[: max_chars - 1].rstrip() + "。后文已省略。"
    return cleaned


class SpeechService:
    """Read translation results aloud. Prefer Edge neural voices, fallback to local SAPI."""

    def __init__(self, config: ConfigStore) -> None:
        self.config = config
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._temp_files: list[Path] = []
        self._local_engine: object | None = None

    def speak(
        self,
        text: str,
        on_start: Callable[[], None] | None = None,
        on_done: Callable[[str | None], None] | None = None,
    ) -> None:
        payload = prepare_speech_text(text)
        if not payload:
            if on_done:
                on_done("没有可朗读的内容")
            return

        self.stop()
        self._stop.clear()

        def worker() -> None:
            error: str | None = None
            try:
                if on_start:
                    on_start()
                engine = str(self.config.get("tts_engine", "edge")).strip().lower()
                if engine == "local":
                    self._speak_local(payload)
                else:
                    try:
                        self._speak_edge(payload)
                    except Exception:
                        # Network / edge failure → local fallback.
                        if not self._stop.is_set():
                            self._speak_local(payload)
            except Exception as exc:  # noqa: BLE001
                error = f"朗读失败：{exc}"
            finally:
                self._cleanup_temps()
                if on_done and not self._stop.is_set():
                    on_done(error)
                elif on_done and error:
                    on_done(error)

        self._thread = threading.Thread(target=worker, name="tts", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        try:
            import pygame

            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass
        engine = self._local_engine
        if engine is not None:
            try:
                engine.stop()  # type: ignore[attr-defined]
            except Exception:
                pass
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=0.8)
        self._thread = None
        self._local_engine = None
        self._cleanup_temps()

    def _speak_edge(self, text: str) -> None:
        import edge_tts
        import pygame

        voice = str(self.config.get("tts_voice", "zh-CN-XiaoxiaoNeural")).strip()
        rate = str(self.config.get("tts_rate", "+0%")).strip() or "+0%"
        tmp = Path(tempfile.gettempdir()) / f"translate_helper_tts_{time.time_ns()}.mp3"
        self._temp_files.append(tmp)

        async def _save() -> None:
            communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
            await communicate.save(str(tmp))

        asyncio.run(_save())
        if self._stop.is_set():
            return

        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(str(tmp))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            if self._stop.is_set():
                pygame.mixer.music.stop()
                break
            time.sleep(0.08)

    def _speak_local(self, text: str) -> None:
        import pyttsx3

        engine = pyttsx3.init()
        self._local_engine = engine
        try:
            self._pick_chinese_voice(engine)
            rate = engine.getProperty("rate")
            engine.setProperty("rate", max(120, int(rate * 0.92)))
            if self._stop.is_set():
                return
            engine.say(text)
            engine.runAndWait()
        finally:
            try:
                engine.stop()
            except Exception:
                pass
            self._local_engine = None

    @staticmethod
    def _pick_chinese_voice(engine: object) -> None:
        try:
            voices = engine.getProperty("voices")  # type: ignore[attr-defined]
        except Exception:
            return
        for voice in voices or []:
            blob = f"{getattr(voice, 'id', '')} {getattr(voice, 'name', '')}".lower()
            if any(token in blob for token in ("zh", "chinese", "huihui", "yaoyao", "kangkang", "xiaoxiao")):
                try:
                    engine.setProperty("voice", voice.id)  # type: ignore[attr-defined]
                    return
                except Exception:
                    continue

    def _cleanup_temps(self) -> None:
        with self._lock:
            pending = list(self._temp_files)
            self._temp_files.clear()
        for path in pending:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
