from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class Token(BaseModel):
    id: str
    word: str
    orig_start: float
    orig_end: float
    speaker: str = "speaker_0"
    confidence: float = 1.0
    is_filler: bool = False


class Segment(BaseModel):
    id: str
    source_start: float
    source_end: float
    speed: float = 1.0
    start_token_id: Optional[str] = None
    end_token_id: Optional[str] = None

    @property
    def duration(self) -> float:
        return (self.source_end - self.source_start) / self.speed


class Effect(BaseModel):
    id: str
    type: Literal["caption", "text_overlay", "mute", "bleep"]
    anchor_type: Literal["token_range", "time_span"] = "token_range"
    start_token_id: Optional[str] = None
    end_token_id: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    active: bool = True
    properties: Dict[str, Any] = Field(default_factory=dict)


class AudioTrack(BaseModel):
    id: str
    type: Literal["music", "sfx"] = "music"
    source_url: str
    ducking_db: float = -18.0
    active: bool = True


class HistoryOp(BaseModel):
    op_id: str
    step_index: int
    type: str
    params: Dict[str, Any] = Field(default_factory=dict)
    active: bool = True
    summary: str = ""


class TimelineState(BaseModel):
    version: str = "1.0.0"
    source_file_hash: str
    original_duration_s: float
    current_duration_s: float
    time_policy: Literal["current", "original"] = "current"
    tokens: List[Token] = Field(default_factory=list)
    segments: List[Segment] = Field(default_factory=list)
    effects: List[Effect] = Field(default_factory=list)
    audio_tracks: List[AudioTrack] = Field(default_factory=list)
    history: List[HistoryOp] = Field(default_factory=list)

    def canonical_hash(self) -> str:
        data = {
            "version": self.version,
            "source_file_hash": self.source_file_hash,
            "original_duration_s": round(self.original_duration_s, 4),
            "current_duration_s": round(self.current_duration_s, 4),
            "time_policy": self.time_policy,
            "segments": [
                {
                    "source_start": round(s.source_start, 4),
                    "source_end": round(s.source_end, 4),
                    "speed": round(s.speed, 4),
                }
                for s in self.segments
            ],
            "effects": [
                {
                    "id": e.id,
                    "type": e.type,
                    "active": e.active,
                    "start_token_id": e.start_token_id,
                    "end_token_id": e.end_token_id,
                    "properties": e.properties,
                }
                for e in self.effects
                if e.active
            ],
            "audio_tracks": [
                {
                    "id": a.id,
                    "type": a.type,
                    "source_url": a.source_url,
                    "ducking_db": a.ducking_db,
                    "active": a.active,
                }
                for a in self.audio_tracks
                if a.active
            ],
            "history": [
                {
                    "op_id": h.op_id,
                    "step_index": h.step_index,
                    "type": h.type,
                    "params": h.params,
                    "active": h.active,
                }
                for h in self.history
            ],
        }
        canonical_str = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()

