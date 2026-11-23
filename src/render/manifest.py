"""
Output manifest generator.
Every completed job produces manifest.json documenting models/providers,
versions, settings, seed, timings, cost estimate, warnings, and licenses.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


@dataclass
class ManifestProvider:
    name: str
    version: str
    model: str = ""
    settings: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ManifestTiming:
    intake_s: float = 0.0
    transcription_s: float = 0.0
    instruction_total_s: float = 0.0
    render_s: float = 0.0
    total_s: float = 0.0


@dataclass
class Manifest:
    job_id: str
    session_id: str
    created_at: str = ""
    providers: List[ManifestProvider] = field(default_factory=list)
    seed: int = 42
    timings: ManifestTiming = field(default_factory=ManifestTiming)
    cost_estimate_usd: float = 0.0
    input_video_hash: str = ""
    output_video_hash: str = ""
    timeline_hash: str = ""
    output_duration_s: float = 0.0
    warnings: List[str] = field(default_factory=list)
    licenses: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save(self, output_dir: str) -> str:
        os.makedirs(output_dir, exist_ok=True)
        path = os.path.join(output_dir, "manifest.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        return path


def generate_manifest(
    job_id: str,
    session_id: str,
    timeline_hash: str,
    source_hash: str,
    output_duration_s: float,
    stt_provider: str = "mock",
    llm_provider: str = "mock",
    warnings: Optional[List[str]] = None,
    timings: Optional[ManifestTiming] = None,
) -> Manifest:
    """Build a standard manifest for a completed job."""
    providers = [
        ManifestProvider(
            name="speech-to-text",
            version="1.0.0",
            model="faster-whisper-base" if stt_provider != "mock" else "mock-stt",
            settings={"word_timestamps": True, "vad_filter": True}
        ),
        ManifestProvider(
            name="intent-parser",
            version="1.0.0",
            model=f"{llm_provider}" if llm_provider != "mock" else "deterministic-rule-parser",
            settings={"temperature": 0.0, "seed": 42}
        ),
        ManifestProvider(
            name="renderer",
            version="1.0.0",
            model="ffmpeg",
            settings={"codec": "libx264", "preset": "veryfast", "fps": 30}
        ),
    ]

    licenses = [
        {"component": "FFmpeg", "license": "LGPL-2.1 / GPL-2.0", "commercial_use": "yes (LGPL build)"},
        {"component": "Faster-Whisper", "license": "MIT", "commercial_use": "yes"},
        {"component": "FastAPI", "license": "MIT", "commercial_use": "yes"},
        {"component": "OpenTimelineIO", "license": "Apache-2.0", "commercial_use": "yes"},
    ]

    return Manifest(
        job_id=job_id,
        session_id=session_id,
        created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        providers=providers,
        seed=42,
        timings=timings or ManifestTiming(),
        cost_estimate_usd=0.002 if stt_provider != "mock" else 0.0,
        input_video_hash=source_hash,
        output_video_hash="",
        timeline_hash=timeline_hash,
        output_duration_s=output_duration_s,
        warnings=warnings or [],
        licenses=licenses,
    )
