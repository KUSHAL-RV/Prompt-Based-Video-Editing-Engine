"""
Speaker diarization, overlap detection, and speaker-label swap warning.
Provides diarization metadata over an existing token stream.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from src.engine.state import Token


@dataclass
class OverlapEvent:
    start: float
    end: float
    speakers: Tuple[str, str]
    tokens: List[str]  # token IDs involved


@dataclass
class SpeakerSwapWarning:
    position_s: float
    from_speaker: str
    to_speaker: str
    confidence: float
    message: str


@dataclass
class DiarizationResult:
    speaker_map: Dict[str, str]  # e.g. {"spk_0": "Host", "spk_1": "Guest"}
    speaker_durations: Dict[str, float]
    overlaps: List[OverlapEvent]
    swap_warnings: List[SpeakerSwapWarning]
    warnings: List[str] = field(default_factory=list)


def detect_overlaps(tokens: List[Token]) -> List[OverlapEvent]:
    """Detect time intervals where two speakers are talking simultaneously."""
    overlaps: List[OverlapEvent] = []
    for i in range(1, len(tokens)):
        prev = tokens[i - 1]
        curr = tokens[i]
        if curr.orig_start < prev.orig_end and curr.speaker != prev.speaker:
            overlaps.append(OverlapEvent(
                start=curr.orig_start,
                end=min(prev.orig_end, curr.orig_end),
                speakers=(prev.speaker, curr.speaker),
                tokens=[prev.id, curr.id]
            ))
    return overlaps


def detect_speaker_swaps(tokens: List[Token], min_confidence: float = 0.7) -> List[SpeakerSwapWarning]:
    """
    Flag suspicious speaker-label transitions where the diarizer may have
    mis-assigned a speaker label (low confidence at transition boundary).
    """
    warnings: List[SpeakerSwapWarning] = []
    for i in range(1, len(tokens)):
        prev = tokens[i - 1]
        curr = tokens[i]
        if prev.speaker != curr.speaker:
            boundary_conf = min(prev.confidence, curr.confidence)
            if boundary_conf < min_confidence:
                warnings.append(SpeakerSwapWarning(
                    position_s=curr.orig_start,
                    from_speaker=prev.speaker,
                    to_speaker=curr.speaker,
                    confidence=boundary_conf,
                    message=(
                        f"Speaker transition {prev.speaker} -> {curr.speaker} at "
                        f"{curr.orig_start:.2f}s has low confidence ({boundary_conf:.2f}). "
                        f"Labels may be swapped."
                    )
                ))
    return warnings


def compute_speaker_durations(tokens: List[Token]) -> Dict[str, float]:
    """Sum speaking time per speaker label."""
    durations: Dict[str, float] = {}
    for t in tokens:
        dur = t.orig_end - t.orig_start
        durations[t.speaker] = durations.get(t.speaker, 0.0) + dur
    return {k: round(v, 4) for k, v in durations.items()}


def diarize(tokens: List[Token]) -> DiarizationResult:
    """
    Run post-transcription diarization analysis on the token stream.
    In a production setup this would call pyannote.audio or similar;
    here we analyse the existing speaker labels from STT.
    """
    overlaps = detect_overlaps(tokens)
    swaps = detect_speaker_swaps(tokens)
    durations = compute_speaker_durations(tokens)

    unique_speakers = set(t.speaker for t in tokens)
    speaker_map = {}
    for i, spk in enumerate(sorted(unique_speakers)):
        label = "Host" if i == 0 else f"Guest {i}" if len(unique_speakers) > 2 else "Guest"
        speaker_map[spk] = label

    warnings = []
    if overlaps:
        warnings.append(f"Detected {len(overlaps)} overlapping speech region(s)")
    if swaps:
        warnings.append(f"Detected {len(swaps)} potential speaker-label swap(s)")

    return DiarizationResult(
        speaker_map=speaker_map,
        speaker_durations=durations,
        overlaps=overlaps,
        swap_warnings=swaps,
        warnings=warnings
    )
