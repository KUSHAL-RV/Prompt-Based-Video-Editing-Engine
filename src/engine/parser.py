"""
Deterministic rule-based parser for unambiguous commands.
Parses cuts, speed changes, undo/redo, timecodes, and simple operations
without touching an LLM. The LLM adapter is only a fallback for complex/vague prompts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class IntentType(Enum):
    CUT_RANGE = "cut_range"
    CUT_FIRST = "cut_first"
    CUT_LAST = "cut_last"
    SPEED_RANGE = "speed_range"
    UNDO = "undo"
    REDO = "redo"
    ADD_CAPTION = "add_caption"
    CAPTION_COLOR = "caption_color"
    REMOVE_FILLERS = "remove_fillers"
    REMOVE_SILENCE = "remove_silence"
    MUTE_RANGE = "mute_range"
    BLEEP_WORD = "bleep_word"
    RESTORE = "restore"
    RENDER = "render"
    UNKNOWN = "unknown"


@dataclass
class ParsedIntent:
    intent: IntentType
    params: Dict[str, Any]
    confidence: float = 1.0
    raw_text: str = ""


def _parse_time(t_str: str) -> float:
    """Parse time strings: '1:30', '90', '1:05:30'."""
    parts = t_str.strip().split(":")
    if len(parts) == 3:
        return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    elif len(parts) == 2:
        return float(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


# Ordered list of (pattern, intent_type, param_extractor)
_PATTERNS: List[Tuple[re.Pattern, IntentType, Any]] = []


def _register(pattern_str: str, intent: IntentType):
    """Decorator-style registration isn't needed; we just build the list inline."""
    _PATTERNS.append((re.compile(pattern_str, re.IGNORECASE), intent, None))


# Build patterns
_CUT_FIRST = re.compile(r"cut\s+(?:the\s+)?first\s+(\d+(?:\.\d+)?)\s*(?:seconds?|s\b)?", re.IGNORECASE)
_CUT_LAST = re.compile(r"cut\s+(?:the\s+)?last\s+(\d+(?:\.\d+)?)\s*(?:seconds?|s\b)?", re.IGNORECASE)
_CUT_RANGE = re.compile(r"cut\s+(?:from\s+)?(\d+:\d+(?::\d+)?|\d+(?:\.\d+)?)\s*(?:to|-)\s*(\d+:\d+(?::\d+)?|\d+(?:\.\d+)?)", re.IGNORECASE)
_SPEED_RANGE = re.compile(r"speed\s+up\s+(?:from\s+)?(\d+:\d+(?::\d+)?|\d+(?:\.\d+)?)\s+to\s+(\d+:\d+(?::\d+)?|\d+(?:\.\d+)?)\s+(?:by\s+)?(\d+(?:\.\d+)?)\s*x?", re.IGNORECASE)
_CAPTION_ADD = re.compile(r"add\s+(?:a\s+)?caption\s+['\"]([^'\"]+)['\"]\s+when\s+(?:i\s+)?say\s+(.+)", re.IGNORECASE)
_CAPTION_COLOR = re.compile(r"(?:make|change|set)\s+(?:that|the)?\s*caption\s+(\w+)", re.IGNORECASE)
_UNDO = re.compile(r"^\s*undo\s*$", re.IGNORECASE)
_REDO = re.compile(r"^\s*redo\s*$", re.IGNORECASE)
_RENDER = re.compile(r"^\s*render\s*$", re.IGNORECASE)
_REMOVE_FILLERS = re.compile(r"remove\s+(?:all\s+)?(?:the\s+)?(?:filler|um|uh)s?", re.IGNORECASE)
_REMOVE_SILENCE = re.compile(r"(?:remove|trim|cut)\s+(?:all\s+)?(?:dead\s+)?silence", re.IGNORECASE)
_RESTORE = re.compile(r"(?:put\s+(?:the\s+)?(.+?)\s+back|restore\s+(?:the\s+)?(.+?))", re.IGNORECASE)
_MUTE_RANGE = re.compile(r"mute\s+(?:from\s+)?(\d+:\d+(?::\d+)?|\d+(?:\.\d+)?)\s*(?:to|-)\s*(\d+:\d+(?::\d+)?|\d+(?:\.\d+)?)", re.IGNORECASE)
_BLEEP = re.compile(r"bleep\s+(?:the\s+word\s+)?['\"]?(\w+)['\"]?", re.IGNORECASE)


def parse_deterministic(text: str) -> ParsedIntent:
    """
    Attempt to parse the instruction using deterministic regex patterns.
    Returns IntentType.UNKNOWN if no pattern matches — signals LLM fallback.
    """
    text = text.strip()

    # Undo
    m = _UNDO.match(text)
    if m:
        return ParsedIntent(IntentType.UNDO, {}, 1.0, text)

    # Redo
    m = _REDO.match(text)
    if m:
        return ParsedIntent(IntentType.REDO, {}, 1.0, text)

    # Render
    m = _RENDER.match(text)
    if m:
        return ParsedIntent(IntentType.RENDER, {}, 1.0, text)

    # Cut first N seconds
    m = _CUT_FIRST.search(text)
    if m:
        return ParsedIntent(IntentType.CUT_FIRST, {"seconds": float(m.group(1))}, 1.0, text)

    # Cut last N seconds
    m = _CUT_LAST.search(text)
    if m:
        return ParsedIntent(IntentType.CUT_LAST, {"seconds": float(m.group(1))}, 1.0, text)

    # Cut range
    m = _CUT_RANGE.search(text)
    if m:
        return ParsedIntent(IntentType.CUT_RANGE, {
            "start": _parse_time(m.group(1)),
            "end": _parse_time(m.group(2))
        }, 1.0, text)

    # Speed range
    m = _SPEED_RANGE.search(text)
    if m:
        return ParsedIntent(IntentType.SPEED_RANGE, {
            "start": _parse_time(m.group(1)),
            "end": _parse_time(m.group(2)),
            "speed": float(m.group(3))
        }, 1.0, text)

    # Caption add
    m = _CAPTION_ADD.search(text)
    if m:
        return ParsedIntent(IntentType.ADD_CAPTION, {
            "text": m.group(1),
            "trigger_phrase": m.group(2).strip()
        }, 1.0, text)

    # Caption color
    m = _CAPTION_COLOR.search(text)
    if m:
        return ParsedIntent(IntentType.CAPTION_COLOR, {"color": m.group(1).lower()}, 1.0, text)

    # Remove fillers
    m = _REMOVE_FILLERS.search(text)
    if m:
        return ParsedIntent(IntentType.REMOVE_FILLERS, {}, 1.0, text)

    # Remove silence
    m = _REMOVE_SILENCE.search(text)
    if m:
        return ParsedIntent(IntentType.REMOVE_SILENCE, {}, 1.0, text)

    # Restore / put back
    m = _RESTORE.search(text)
    if m:
        label = (m.group(1) or m.group(2) or "").strip()
        return ParsedIntent(IntentType.RESTORE, {"label": label}, 0.9, text)

    # Mute range
    m = _MUTE_RANGE.search(text)
    if m:
        return ParsedIntent(IntentType.MUTE_RANGE, {
            "start": _parse_time(m.group(1)),
            "end": _parse_time(m.group(2))
        }, 1.0, text)

    # Bleep word
    m = _BLEEP.search(text)
    if m:
        return ParsedIntent(IntentType.BLEEP_WORD, {"word": m.group(1)}, 1.0, text)

    # No deterministic match — will fall through to LLM adapter
    return ParsedIntent(IntentType.UNKNOWN, {}, 0.0, text)
