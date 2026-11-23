from typing import List, Optional
from src.engine.state import Token, Segment, Effect, AudioTrack, HistoryOp, TimelineState


class TimelineEngine:
    """
    Deterministic timeline replayer & mutation engine.
    Edits are anchored to Token IDs, replayed over an append-only event ledger.
    """
    def __init__(self, state: TimelineState):
        self.state = state
        self.redo_stack: List[HistoryOp] = []

    def get_token_by_id(self, token_id: str) -> Optional[Token]:
        for t in self.state.tokens:
            if t.id == token_id:
                return t
        return None

    def find_tokens_by_text(self, text: str) -> List[Token]:
        normalized = text.lower().strip()
        return [t for t in self.state.tokens if normalized in t.word.lower()]

    def current_to_original_time(self, current_time: float) -> float:
        """Translates presentation timeline time back to original source video time."""
        accumulated = 0.0
        for seg in self.state.segments:
            seg_dur = seg.duration
            if accumulated <= current_time <= accumulated + seg_dur:
                offset_in_seg = (current_time - accumulated) * seg.speed
                return seg.source_start + offset_in_seg
            accumulated += seg_dur
        return min(current_time, self.state.original_duration_s)

    def original_to_current_time(self, orig_time: float) -> Optional[float]:
        """Translates original source video time to presentation timeline time (or None if cut)."""
        accumulated = 0.0
        for seg in self.state.segments:
            if seg.source_start <= orig_time <= seg.source_end:
                offset_in_seg = (orig_time - seg.source_start) / seg.speed
                return accumulated + offset_in_seg
            accumulated += seg.duration
        return None

    def add_caption(self, text: str, start_token_id: str, end_token_id: str) -> Effect:
        effect_id = f"cap_{len(self.state.effects) + 1}"
        effect = Effect(
            id=effect_id,
            type="caption",
            anchor_type="token_range",
            start_token_id=start_token_id,
            end_token_id=end_token_id,
            active=True,
            properties={"text": text, "color": "white", "font_size": 24}
        )
        self.state.effects.append(effect)
        return effect

    def cut_range(self, start_orig: float, end_orig: float) -> List[Segment]:
        new_segments: List[Segment] = []
        for seg in self.state.segments:
            # Check overlap
            if seg.source_end <= start_orig or seg.source_start >= end_orig:
                new_segments.append(seg)
            else:
                # Segment intersects with cut
                if seg.source_start < start_orig:
                    new_segments.append(Segment(
                        id=f"{seg.id}_left",
                        source_start=seg.source_start,
                        source_end=start_orig,
                        speed=seg.speed
                    ))
                if seg.source_end > end_orig:
                    new_segments.append(Segment(
                        id=f"{seg.id}_right",
                        source_start=end_orig,
                        source_end=seg.source_end,
                        speed=seg.speed
                    ))
        self.state.segments = new_segments
        self._recalculate_duration()
        return self.state.segments

    def speed_up_range(self, start_orig: float, end_orig: float, speed: float) -> List[Segment]:
        new_segments: List[Segment] = []
        for seg in self.state.segments:
            if seg.source_end <= start_orig or seg.source_start >= end_orig:
                new_segments.append(seg)
            else:
                # Overlap
                if seg.source_start < start_orig:
                    new_segments.append(Segment(
                        id=f"{seg.id}_pre",
                        source_start=seg.source_start,
                        source_end=start_orig,
                        speed=seg.speed
                    ))
                overlap_start = max(seg.source_start, start_orig)
                overlap_end = min(seg.source_end, end_orig)
                new_segments.append(Segment(
                    id=f"{seg.id}_sped",
                    source_start=overlap_start,
                    source_end=overlap_end,
                    speed=speed
                ))
                if seg.source_end > end_orig:
                    new_segments.append(Segment(
                        id=f"{seg.id}_post",
                        source_start=end_orig,
                        source_end=seg.source_end,
                        speed=seg.speed
                    ))
        self.state.segments = new_segments
        self._recalculate_duration()
        return self.state.segments

    def _recalculate_duration(self) -> float:
        total = sum(s.duration for s in self.state.segments)
        self.state.current_duration_s = round(total, 4)
        return self.state.current_duration_s

