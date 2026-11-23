"""
Shared test fixtures and utilities.
"""
import unittest
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine
from src.intake.stt_adapter import transcribe_mock


def make_test_state(duration: float = 300.0, use_mock_stt: bool = False) -> TimelineState:
    """Create a standard test timeline state."""
    if use_mock_stt:
        result = transcribe_mock(duration)
        tokens = result.tokens
    else:
        tokens = [
            Token(id="w1", word="welcome", orig_start=42.0, orig_end=42.5),
            Token(id="w2", word="to", orig_start=42.5, orig_end=42.8),
            Token(id="w3", word="the", orig_start=42.8, orig_end=43.1),
            Token(id="w4", word="channel", orig_start=43.1, orig_end=44.0),
        ]
    return TimelineState(
        source_file_hash="test_source_hash_fixture",
        original_duration_s=duration,
        current_duration_s=duration,
        tokens=tokens,
        segments=[Segment(id="seg_0", source_start=0.0, source_end=duration, speed=1.0)],
        time_policy="current"
    )
