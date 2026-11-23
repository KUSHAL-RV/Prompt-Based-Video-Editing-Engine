"""
Audio ducking calculator.
Computes sidechain ducking volume curves for background music
based on speech presence intervals from the token stream.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from src.engine.state import Token


@dataclass
class DuckingSegment:
    """A time interval with its target volume level."""
    start: float
    end: float
    volume_db: float  # 0 = full, negative = ducked


def compute_ducking_curve(
    tokens: List[Token],
    timeline_duration: float,
    duck_db: float = -18.0,
    attack_s: float = 0.1,
    release_s: float = 0.3,
    min_gap_s: float = 0.5,
) -> List[DuckingSegment]:
    """
    Build a volume automation curve that ducks background music
    during speech and raises it during gaps.
    
    - During speech: volume = duck_db (e.g. -18 dB)
    - During silence gaps > min_gap_s: volume = 0 dB (full)
    - Attack/release ramps smooth transitions.
    """
    if not tokens:
        return [DuckingSegment(0, timeline_duration, 0.0)]

    # Merge speech intervals (combine tokens into contiguous speech blocks)
    speech_blocks: List[Tuple[float, float]] = []
    current_start = tokens[0].orig_start
    current_end = tokens[0].orig_end

    for t in tokens[1:]:
        gap = t.orig_start - current_end
        if gap < min_gap_s:
            current_end = max(current_end, t.orig_end)
        else:
            speech_blocks.append((current_start, current_end))
            current_start = t.orig_start
            current_end = t.orig_end
    speech_blocks.append((current_start, current_end))

    # Build ducking segments
    segments: List[DuckingSegment] = []
    pos = 0.0

    for block_start, block_end in speech_blocks:
        # Gap before this speech block: full volume
        if block_start > pos + 0.01:
            segments.append(DuckingSegment(pos, block_start - attack_s, 0.0))
            # Attack ramp
            segments.append(DuckingSegment(block_start - attack_s, block_start, duck_db / 2))

        # During speech: ducked
        segments.append(DuckingSegment(block_start, block_end, duck_db))

        # Release ramp
        release_end = min(block_end + release_s, timeline_duration)
        segments.append(DuckingSegment(block_end, release_end, duck_db / 2))
        pos = release_end

    # Remaining tail: full volume
    if pos < timeline_duration:
        segments.append(DuckingSegment(pos, timeline_duration, 0.0))

    return segments


def ducking_to_ffmpeg_volume_expr(segments: List[DuckingSegment]) -> str:
    """
    Convert ducking segments into an FFmpeg volume filter expression.
    Uses between(t,start,end) to select intervals.
    """
    parts = []
    for seg in segments:
        if seg.volume_db == 0.0:
            continue  # full volume, no filter needed
        db_str = f"{seg.volume_db:.1f}dB"
        parts.append(
            f"volume=enable='between(t,{seg.start:.3f},{seg.end:.3f})':volume={db_str}"
        )
    return ",".join(parts) if parts else "anull"
