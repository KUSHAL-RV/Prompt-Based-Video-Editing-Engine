import json
from typing import Dict, Any, List
from src.engine.state import TimelineState


class OTIOExporter:
    """
    Exports IncuBrix content-anchored timeline into OpenTimelineIO (.otio) format.
    Permits opening the edited project in DaVinci Resolve, Premiere Pro, and Final Cut Pro.
    """
    @staticmethod
    def export(state: TimelineState, media_path: str = "media.mp4") -> Dict[str, Any]:
        video_clips = []
        audio_clips = []

        timeline_fps = 30.0

        for i, seg in enumerate(state.segments):
            dur_s = (seg.source_end - seg.source_start) / seg.speed
            clip_dict = {
                "OTIO_SCHEMA": "Clip.1",
                "name": f"Segment_{i}",
                "source_range": {
                    "OTIO_SCHEMA": "TimeRange.1",
                    "start_time": {
                        "OTIO_SCHEMA": "RationalTime.1",
                        "value": round(seg.source_start * timeline_fps),
                        "rate": timeline_fps
                    },
                    "duration": {
                        "OTIO_SCHEMA": "RationalTime.1",
                        "value": round(dur_s * timeline_fps),
                        "rate": timeline_fps
                    }
                },
                "media_reference": {
                    "OTIO_SCHEMA": "ExternalReference.1",
                    "target_url": media_path
                }
            }
            video_clips.append(clip_dict)
            audio_clips.append(clip_dict)

        markers = []
        for eff in state.effects:
            if eff.type == "caption" and eff.active:
                markers.append({
                    "OTIO_SCHEMA": "Marker.1",
                    "name": eff.properties.get("text", "Caption"),
                    "color": eff.properties.get("color", "RED").upper(),
                    "marked_range": {
                        "OTIO_SCHEMA": "TimeRange.1",
                        "start_time": {
                            "OTIO_SCHEMA": "RationalTime.1",
                            "value": 0,
                            "rate": timeline_fps
                        },
                        "duration": {
                            "OTIO_SCHEMA": "RationalTime.1",
                            "value": round(timeline_fps * 2),
                            "rate": timeline_fps
                        }
                    }
                })

        otio_doc = {
            "OTIO_SCHEMA": "Timeline.1",
            "name": "IncuBrix_Edited_Timeline",
            "global_start_time": {
                "OTIO_SCHEMA": "RationalTime.1",
                "value": 0,
                "rate": timeline_fps
            },
            "tracks": {
                "OTIO_SCHEMA": "Stack.1",
                "children": [
                    {
                        "OTIO_SCHEMA": "Track.1",
                        "name": "V1",
                        "kind": "Video",
                        "children": video_clips,
                        "markers": markers
                    },
                    {
                        "OTIO_SCHEMA": "Track.1",
                        "name": "A1",
                        "kind": "Audio",
                        "children": audio_clips
                    }
                ]
            },
            "metadata": {
                "incubrix": {
                    "source_file_hash": state.source_file_hash,
                    "canonical_hash": state.canonical_hash(),
                    "time_policy": state.time_policy
                }
            }
        }
        return otio_doc

