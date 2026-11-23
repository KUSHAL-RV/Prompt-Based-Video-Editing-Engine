"""
FFprobe video metadata reader and VFR detection.
Detects codec, frame rate mode (VFR vs CFR), audio channels, sample rate.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import List, Optional


def _get_ffprobe_bin() -> str:
    """Locate ffprobe binary: environment variable, PATH, or imageio_ffmpeg fallback."""
    env_path = os.environ.get("FFPROBE_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path
    system_probe = shutil.which("ffprobe")
    if system_probe:
        return system_probe
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        probe_exe = ffmpeg_exe.replace("ffmpeg", "ffprobe")
        if os.path.isfile(probe_exe):
            return probe_exe
    except ImportError:
        pass
    return "ffprobe"


@dataclass
class AudioStreamInfo:
    codec: str = "unknown"
    sample_rate: int = 0
    channels: int = 0
    duration_s: float = 0.0


@dataclass
class VideoProbeResult:
    filepath: str = ""
    duration_s: float = 0.0
    width: int = 0
    height: int = 0
    codec: str = "unknown"
    fps: float = 0.0
    is_vfr: bool = False
    avg_frame_rate: float = 0.0
    r_frame_rate: float = 0.0
    has_audio: bool = False
    audio: Optional[AudioStreamInfo] = None
    raw_metadata: dict = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)


def _parse_rate(rate_str: str) -> float:
    """Parse fractional frame rate string like '30000/1001'."""
    if not rate_str or rate_str == "0/0":
        return 0.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        d = float(den)
        return float(num) / d if d != 0 else 0.0
    return float(rate_str)


def probe_video(filepath: str) -> VideoProbeResult:
    """
    Runs ffprobe on the given video file and returns structured metadata.
    Detects VFR by comparing avg_frame_rate and r_frame_rate divergence.
    """
    result = VideoProbeResult(filepath=filepath)
    ffprobe_bin = _get_ffprobe_bin()

    cmd = [
        ffprobe_bin,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        filepath
    ]

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        result.warnings.append("ffprobe binary not found; returning mock metadata")
        result.duration_s = 300.0
        result.fps = 30.0
        result.has_audio = True
        result.audio = AudioStreamInfo(codec="aac", sample_rate=48000, channels=2, duration_s=300.0)
        return result
    except subprocess.TimeoutExpired:
        result.warnings.append("ffprobe timed out")
        return result

    if proc.returncode != 0:
        result.warnings.append(f"ffprobe exited with code {proc.returncode}")
        return result

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        result.warnings.append("ffprobe output was not valid JSON")
        return result

    result.raw_metadata = data

    # Parse format-level duration
    fmt = data.get("format", {})
    result.duration_s = float(fmt.get("duration", 0))

    # Parse streams
    for stream in data.get("streams", []):
        codec_type = stream.get("codec_type", "")

        if codec_type == "video" and result.codec == "unknown":
            result.codec = stream.get("codec_name", "unknown")
            result.width = int(stream.get("width", 0))
            result.height = int(stream.get("height", 0))

            avg_str = stream.get("avg_frame_rate", "0/0")
            r_str = stream.get("r_frame_rate", "0/0")
            result.avg_frame_rate = _parse_rate(avg_str)
            result.r_frame_rate = _parse_rate(r_str)
            result.fps = result.avg_frame_rate if result.avg_frame_rate > 0 else result.r_frame_rate

            # VFR detection: significant divergence between avg and r frame rates
            if result.avg_frame_rate > 0 and result.r_frame_rate > 0:
                ratio = result.avg_frame_rate / result.r_frame_rate
                if abs(ratio - 1.0) > 0.05:
                    result.is_vfr = True
                    result.warnings.append(
                        f"Variable frame rate detected (avg={result.avg_frame_rate:.2f}, "
                        f"r={result.r_frame_rate:.2f}). Will normalize to CFR."
                    )

        elif codec_type == "audio" and not result.has_audio:
            result.has_audio = True
            result.audio = AudioStreamInfo(
                codec=stream.get("codec_name", "unknown"),
                sample_rate=int(stream.get("sample_rate", 0)),
                channels=int(stream.get("channels", 0)),
                duration_s=float(stream.get("duration", result.duration_s))
            )

    if not result.has_audio:
        result.warnings.append("Video has no audio stream")

    return result
