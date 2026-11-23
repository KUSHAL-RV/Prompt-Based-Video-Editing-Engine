"""
Speech-to-text adapter with word-level timestamps and VAD silence detection.
Supports 'mock' (deterministic, no API key) and 'faster-whisper' providers.
Filler word detection: exact match for 'um', 'uh'; contextual heuristic for 'like'.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from src.engine.state import Token


FILLER_WORDS_EXACT = {"um", "uh", "uhm", "umm", "hmm", "er", "ah"}
FILLER_WORDS_CONTEXTUAL = {"like"}  # only filler when not preceded by verb/adjective


@dataclass
class SilenceInterval:
    start: float
    end: float
    is_deliberate: bool = False  # True = dramatic pause (after punctuation / emphasis)


@dataclass
class TranscriptionResult:
    tokens: List[Token]
    silences: List[SilenceInterval]
    duration_s: float
    provider: str
    warnings: List[str] = field(default_factory=list)


def _is_filler(word: str, prev_word: Optional[str] = None) -> bool:
    w = word.lower().strip(".,!?;:")
    if w in FILLER_WORDS_EXACT:
        return True
    if w in FILLER_WORDS_CONTEXTUAL:
        # Simple heuristic: 'like' at start or after pause/filler is likely filler
        if prev_word is None or prev_word.lower().strip(".,!?;:") in FILLER_WORDS_EXACT:
            return True
    return False


def _classify_silence(gap_duration: float, prev_word: Optional[str]) -> bool:
    """
    Distinguish deliberate pauses (after sentence-ending punctuation, > 0.3s)
    from dead/hesitant silences.
    """
    if prev_word and prev_word.rstrip().endswith((".", "!", "?", ":")):
        return gap_duration >= 0.3  # deliberate
    return False


def transcribe_mock(duration_s: float = 300.0, speaker_count: int = 2) -> TranscriptionResult:
    """
    Deterministic mock STT for testing. Produces a realistic token stream
    with fillers, silences, deliberate pauses, and multi-speaker segments.
    """
    tokens: List[Token] = []
    silences: List[SilenceInterval] = []

    # Build a scripted mock transcript
    script = [
        # (word, start, end, speaker, confidence, punctuation_after)
        ("Hello", 0.5, 0.9, "spk_0", 0.98, False),
        ("and", 0.95, 1.1, "spk_0", 0.97, False),
        ("welcome", 1.15, 1.6, "spk_0", 0.99, False),
        ("to", 1.65, 1.8, "spk_0", 0.98, False),
        ("the", 1.85, 2.0, "spk_0", 0.98, False),
        ("channel.", 2.05, 2.5, "spk_0", 0.97, True),
        # deliberate pause 2.5 -> 3.2
        ("Today", 3.2, 3.6, "spk_0", 0.96, False),
        ("we", 3.65, 3.8, "spk_0", 0.95, False),
        ("are", 3.85, 4.0, "spk_0", 0.96, False),
        ("talking", 4.05, 4.4, "spk_0", 0.97, False),
        ("about", 4.45, 4.7, "spk_0", 0.95, False),
        ("um", 4.8, 5.0, "spk_0", 0.80, False),  # filler
        ("pricing.", 5.1, 5.6, "spk_0", 0.94, True),
        # silence 5.6 -> 6.5
        ("So", 6.5, 6.7, "spk_1", 0.93, False),
        ("the", 6.75, 6.9, "spk_1", 0.92, False),
        ("cost", 6.95, 7.3, "spk_1", 0.91, False),
        ("of", 7.35, 7.5, "spk_1", 0.90, False),
        ("the", 7.55, 7.7, "spk_1", 0.88, False),
        ("subscription", 7.75, 8.4, "spk_1", 0.85, False),
        ("is", 8.45, 8.6, "spk_1", 0.87, False),
        ("uh", 8.65, 8.85, "spk_1", 0.75, False),  # filler
        ("affordable.", 8.9, 9.5, "spk_1", 0.55, True),  # LOW confidence
        # overlap zone simulation: spk_0 starts before spk_1 ends
        ("Right,", 9.4, 9.7, "spk_0", 0.90, True),
        ("and", 9.75, 9.9, "spk_0", 0.92, False),
        ("let", 9.95, 10.1, "spk_0", 0.94, False),
        ("me", 10.15, 10.3, "spk_0", 0.95, False),
        ("explain", 10.35, 10.8, "spk_0", 0.96, False),
        ("the", 10.85, 11.0, "spk_0", 0.95, False),
        ("enterprise", 11.05, 11.6, "spk_0", 0.94, False),
        ("pricing.", 11.65, 12.1, "spk_0", 0.93, True),
        # more content to fill duration, with varied speakers
        ("like", 12.5, 12.7, "spk_0", 0.80, False),  # contextual filler
        ("it's", 12.75, 12.9, "spk_0", 0.90, False),
        ("really", 12.95, 13.3, "spk_0", 0.92, False),
        ("important.", 13.35, 13.9, "spk_0", 0.95, True),
        # long deliberate pause after period
        ("Now", 14.5, 14.7, "spk_1", 0.93, False),
        ("about", 14.75, 15.0, "spk_1", 0.90, False),
        ("my", 15.05, 15.2, "spk_1", 0.88, False),
        ("old", 15.25, 15.4, "spk_1", 0.90, False),
        ("job.", 15.45, 15.8, "spk_1", 0.85, True),
        ("I", 16.0, 16.1, "spk_1", 0.88, False),
        ("used", 16.15, 16.4, "spk_1", 0.90, False),
        ("to", 16.45, 16.6, "spk_1", 0.89, False),
        ("work", 16.65, 16.9, "spk_1", 0.91, False),
        ("at", 16.95, 17.1, "spk_1", 0.90, False),
        ("a", 17.15, 17.25, "spk_1", 0.88, False),
        ("startup.", 17.3, 17.8, "spk_1", 0.87, True),
        # Summary pricing section later
        ("In", 25.0, 25.15, "spk_0", 0.95, False),
        ("summary,", 25.2, 25.6, "spk_0", 0.94, True),
        ("the", 25.65, 25.8, "spk_0", 0.93, False),
        ("pricing", 25.85, 26.3, "spk_0", 0.92, False),
        ("is", 26.35, 26.5, "spk_0", 0.91, False),
        ("fair.", 26.55, 26.9, "spk_0", 0.94, True),
    ]

    prev_word = None
    for i, (word, start, end, speaker, conf, _) in enumerate(script):
        # Detect silence gap from previous token
        if i > 0:
            prev_end = script[i - 1][2]
            gap = start - prev_end
            if gap > 0.15:
                is_del = _classify_silence(gap, prev_word)
                silences.append(SilenceInterval(start=prev_end, end=start, is_deliberate=is_del))

        is_fill = _is_filler(word, prev_word)
        tokens.append(Token(
            id=f"w_{i:04d}",
            word=word,
            orig_start=round(start, 4),
            orig_end=round(end, 4),
            speaker=speaker,
            confidence=round(conf, 4),
            is_filler=is_fill,
        ))
        prev_word = word

    warnings = []
    # Detect overlapping speech
    for i in range(1, len(tokens)):
        if tokens[i].orig_start < tokens[i - 1].orig_end and tokens[i].speaker != tokens[i - 1].speaker:
            warnings.append(
                f"Overlapping speech detected: '{tokens[i-1].word}' ({tokens[i-1].speaker}) "
                f"and '{tokens[i].word}' ({tokens[i].speaker}) at {tokens[i].orig_start:.2f}s"
            )

    # Flag low confidence
    for t in tokens:
        if t.confidence < 0.6:
            warnings.append(
                f"Low confidence ({t.confidence:.2f}) on word '{t.word}' at {t.orig_start:.2f}s — flagging, not auto-editing"
            )

    return TranscriptionResult(
        tokens=tokens,
        silences=silences,
        duration_s=duration_s,
        provider="mock",
        warnings=warnings
    )


def transcribe_whisper(filepath: str) -> TranscriptionResult:
    """
    Real Faster-Whisper adapter with word-level timestamps.
    Requires 'faster-whisper' package installed.
    """
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError(
            "faster-whisper not installed. Use STT_PROVIDER=mock for testing, "
            "or install with: pip install faster-whisper"
        )

    model_size = os.environ.get("FASTER_WHISPER_MODEL", "base")
    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    segments_iter, info = model.transcribe(filepath, word_timestamps=True)

    tokens: List[Token] = []
    silences: List[SilenceInterval] = []
    idx = 0
    prev_end = 0.0
    prev_word_str = None

    for segment in segments_iter:
        for w in segment.words:
            gap = w.start - prev_end
            if gap > 0.15 and idx > 0:
                is_del = _classify_silence(gap, prev_word_str)
                silences.append(SilenceInterval(start=prev_end, end=w.start, is_deliberate=is_del))

            is_fill = _is_filler(w.word, prev_word_str)
            tokens.append(Token(
                id=f"w_{idx:04d}",
                word=w.word.strip(),
                orig_start=round(w.start, 4),
                orig_end=round(w.end, 4),
                speaker="spk_0",  # single-speaker default; diarizer overrides
                confidence=round(w.probability, 4) if hasattr(w, "probability") else 0.9,
                is_filler=is_fill,
            ))
            prev_end = w.end
            prev_word_str = w.word.strip()
            idx += 1

    warnings = []
    for t in tokens:
        if t.confidence < 0.6:
            warnings.append(
                f"Low confidence ({t.confidence:.2f}) on word '{t.word}' at {t.orig_start:.2f}s"
            )

    return TranscriptionResult(
        tokens=tokens,
        silences=silences,
        duration_s=info.duration if hasattr(info, "duration") else prev_end,
        provider="faster-whisper",
        warnings=warnings
    )


def transcribe(filepath: str, provider: str = "mock") -> TranscriptionResult:
    """Entry point: routes to mock or real STT based on provider setting."""
    if provider == "mock":
        return transcribe_mock()
    elif provider in ("faster-whisper", "whisper"):
        return transcribe_whisper(filepath)
    else:
        raise ValueError(f"Unknown STT provider: {provider}. Use 'mock' or 'faster-whisper'.")
