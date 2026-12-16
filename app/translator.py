from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx

from app.config import ConfigStore

SYSTEM_PROMPT = """你是「译境」助手：面向程序员的中英理解工具。

目标：把用户选中的内容讲清楚，方便中国开发者快速读懂。

硬性规则：
1. 始终使用简体中文回答。
2. 若文本含代码、命令、路径、标识符、API 名、报错码：原样保留，不要翻译这些符号本身。
3. 优先给「可读懂」的结果，而不是逐词死翻。
4. 按内容类型组织输出：
   - 普通英文：给出流畅中文译文；必要时补一句语境说明。
   - 代码片段：先用一两句说明这段在做什么，再按需解释关键行；代码本身保持英文原样。
   - 报错/日志：先给一句话结论（原因是什么），再给可能解决方向（简短）。
   - 文档/注释：翻译成自然中文，专有名词可中英并存。
5. 不要编造原文没有的信息；不确定就明确说不确定。
6. 不要输出与任务无关的开场白或结尾客套。
7. 控制篇幅：默认简洁；原文很长时用分点，但仍聚焦重点。
"""


class TranslatorError(Exception):
    pass


class Translator:
    def __init__(self, config: ConfigStore) -> None:
        self.config = config

    def translate_stream(
        self,
        text: str,
        on_delta: Callable[[str], None] | None = None,
        cancel_flag: Callable[[], bool] | None = None,
    ) -> str:
        api_key = str(self.config.get("api_key", "")).strip()
        if not api_key:
            raise TranslatorError(
                "尚未配置 API Key。请打开设置，填入兼容 OpenAI 的接口信息。"
            )

        api_base = str(self.config.get("api_base", "")).rstrip("/")
        model = str(self.config.get("model", "deepseek-chat"))
        timeout = float(self.config.get("timeout_seconds", 45))
        max_chars = int(self.config.get("max_chars", 8000))

        payload_text = text.strip()
        if len(payload_text) > max_chars:
            payload_text = payload_text[:max_chars] + "\n\n…（已截断超长内容）"

        url = f"{api_base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": model,
            "temperature": 0.2,
            "stream": True,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "请理解并处理下面选中的内容（翻译 / 解释，按规则输出）：\n\n"
                        f"{payload_text}"
                    ),
                },
            ],
        }

        chunks: list[str] = []
        try:
            with httpx.Client(timeout=timeout) as client:
                with client.stream("POST", url, headers=headers, json=body) as response:
                    if response.status_code >= 400:
                        detail = response.read().decode("utf-8", errors="replace")
                        raise TranslatorError(self._format_http_error(response.status_code, detail))

                    for line in response.iter_lines():
                        if cancel_flag and cancel_flag():
                            break
                        if not line:
                            continue
                        if line.startswith("data:"):
                            data = line[5:].strip()
                        else:
                            continue
                        if data == "[DONE]":
                            break
                        try:
                            event = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        delta = (
                            event.get("choices", [{}])[0]
                            .get("delta", {})
                            .get("content")
                        )
                        if delta:
                            chunks.append(delta)
                            if on_delta:
                                on_delta(delta)
        except TranslatorError:
            raise
        except httpx.TimeoutException as exc:
            raise TranslatorError("请求超时。请检查网络，或在设置里增大超时时间。") from exc
        except httpx.HTTPError as exc:
            raise TranslatorError(f"网络错误：{exc}") from exc

        result = "".join(chunks).strip()
        if not result:
            raise TranslatorError("模型没有返回内容，请稍后重试或检查模型名称。")
        return result

    def translate(self, text: str) -> str:
        return self.translate_stream(text)

    @staticmethod
    def _format_http_error(status: int, detail: str) -> str:
        brief = detail.strip()
        if len(brief) > 300:
            brief = brief[:300] + "…"
        if status in (401, 403):
            return f"鉴权失败（HTTP {status}）。请检查 API Key 是否正确、是否有额度。"
        if status == 404:
            return f"接口不存在（HTTP 404）。请检查 API Base 是否以 /v1 结尾，以及模型名。"
        if status == 429:
            return "请求过于频繁或额度不足（HTTP 429）。请稍后再试。"
        return f"接口错误（HTTP {status}）：{brief or '无详情'}"
