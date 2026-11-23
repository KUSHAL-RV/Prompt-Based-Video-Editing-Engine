"""
Time policy resolution engine.
Resolves whether a user-provided timestamp refers to 'current' (edited presentation timeline)
or 'original' (source video time), and explicitly states the policy in every answer.
"""
from __future__ import annotations

import re
from typing import Optional, Tuple

from src.engine.engine import TimelineEngine


def detect_time_reference(text: str) -> Optional[str]:
    """
    Scan instruction text for explicit time references.
    Returns the detected policy hint or None if ambiguous.
    """
    lowered = text.lower()
    if "original time" in lowered or "in the original" in lowered or "source time" in lowered:
        return "original"
    if "current time" in lowered or "in the edit" in lowered or "edited time" in lowered:
        return "current"
    return None  # Use session default


def resolve_timestamp(
    engine: TimelineEngine,
    timestamp_s: float,
    policy: str
) -> float:
    """
    Given a user timestamp and a time policy, return the original source time.
    - 'current': the timestamp is on the presentation timeline; map it back to source.
    - 'original': the timestamp is already in source time; return as-is.
    """
    if policy == "original":
        return timestamp_s
    else:
        return engine.current_to_original_time(timestamp_s)


def format_policy_statement(policy: str, timestamps_referenced: bool = True) -> str:
    """Generate the explicit time policy statement required in every answer (Must-Have 7)."""
    if timestamps_referenced:
        if policy == "current":
            return "Timestamps interpreted using current (edited) timeline time policy."
        else:
            return "Timestamps interpreted using original (source) video time policy."
    return f"Session time policy: {policy}."
