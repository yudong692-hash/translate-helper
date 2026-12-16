from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str
    panel: str
    border: str
    text: str
    muted: str
    accent: str
    accent_hover: str
    danger: str
    success: str
    shadow: str


DARK = Theme(
    name="dark",
    bg="#12151A",
    panel="#1A1F27",
    border="#2A3340",
    text="#E8EDF4",
    muted="#8B97A8",
    accent="#2F6FED",
    accent_hover="#3B7CFF",
    danger="#E35D6A",
    success="#3CB371",
    shadow="#000000",
)

LIGHT = Theme(
    name="light",
    bg="#F3F5F8",
    panel="#FFFFFF",
    border="#D5DCE6",
    text="#1B2430",
    muted="#667588",
    accent="#1F5EFF",
    accent_hover="#164AD1",
    danger="#C62839",
    success="#1F8A4C",
    shadow="#1B2430",
)


def get_theme(name: str) -> Theme:
    return LIGHT if name == "light" else DARK
