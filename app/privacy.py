from __future__ import annotations

import re
from dataclasses import dataclass


SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("私钥块", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("API Key 形态", re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|secret[_-]?key)\b\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}")),
    ("Bearer Token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9\-._~+/]+=*")),
    ("密码字段", re.compile(r"(?i)\b(password|passwd|pwd)\b\s*[:=]\s*\S+")),
    ("AWS 密钥", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("长 Token", re.compile(r"\b(?:sk|rk|pk|ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
]


@dataclass
class PrivacyCheck:
    safe: bool
    reason: str = ""


def looks_like_secret(text: str) -> PrivacyCheck:
    sample = text.strip()
    if not sample:
        return PrivacyCheck(False, "没有可翻译的内容")

    for label, pattern in SECRET_PATTERNS:
        if pattern.search(sample):
            return PrivacyCheck(False, f"检测到疑似敏感信息（{label}），已拦截，不会上传。")

    # Dense high-entropy single line that looks like a raw secret paste
    lines = [ln.strip() for ln in sample.splitlines() if ln.strip()]
    if len(lines) == 1:
        line = lines[0]
        if len(line) >= 40 and " " not in line and re.fullmatch(r"[A-Za-z0-9\-_/+=.]{40,}", line):
            return PrivacyCheck(False, "检测到疑似密钥/令牌字符串，已拦截，不会上传。")

    return PrivacyCheck(True)


def redact_for_log(text: str, limit: int = 80) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1] + "…"
