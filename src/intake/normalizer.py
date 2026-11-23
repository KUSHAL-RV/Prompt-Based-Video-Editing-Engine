"""
VFR-to-CFR normalizer.
When Variable Frame Rate video is detected at intake, this module converts
it to Constant Frame Rate (default 30fps, 48kHz audio) to guarantee
frame-accurate editing and <= 1 frame A/V sync.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

from src.intake.probe import VideoProbeResult


@dataclass
class NormalizationResult:
    output_path: str
    was_vfr: bool
    target_fps: float
    target_audio_rate: int
    success: bool
    error: str = ""


def _get_ffmpeg_bin() -> str:
    env_path = os.environ.get("FFMPEG_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path
    system_ff = shutil.which("ffmpeg")
    if system_ff:
        return system_ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def normalize_to_cfr(
    input_path: str,
    output_path: str,
    probe_result: VideoProbeResult,
    target_fps: float = 30.0,
    target_audio_rate: int = 48000,
) -> NormalizationResult:
    """
    If the video is VFR, re-encode to CFR at target_fps with audio at target_audio_rate.
    If already CFR, copies the file without re-encoding.
    """
    if not probe_result.is_vfr:
        # Already CFR — just symlink or copy
        if input_path != output_path:
            shutil.copy2(input_path, output_path)
        return NormalizationResult(
            output_path=output_path,
            was_vfr=False,
            target_fps=probe_result.fps,
            target_audio_rate=probe_result.audio.sample_rate if probe_result.audio else target_audio_rate,
            success=True
        )

    ffmpeg_bin = _get_ffmpeg_bin()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i", input_path,
        "-vsync", "cfr",
        "-r", str(target_fps),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "18",
        "-ar", str(target_audio_rate),
        "-ac", "2",
        "-c:a", "aac",
        output_path
    ]

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if proc.returncode != 0:
            return NormalizationResult(
                output_path=output_path,
                was_vfr=True,
                target_fps=target_fps,
                target_audio_rate=target_audio_rate,
                success=False,
                error=proc.stderr[-500:] if proc.stderr else "Unknown ffmpeg error"
            )
    except FileNotFoundError:
        return NormalizationResult(
            output_path=output_path,
            was_vfr=True,
            target_fps=target_fps,
            target_audio_rate=target_audio_rate,
            success=False,
            error="ffmpeg binary not found"
        )

    return NormalizationResult(
        output_path=output_path,
        was_vfr=True,
        target_fps=target_fps,
        target_audio_rate=target_audio_rate,
        success=True
    )
