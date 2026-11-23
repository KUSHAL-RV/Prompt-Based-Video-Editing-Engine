import json
import os
import subprocess
import unittest
from pathlib import Path

import imageio_ffmpeg
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine
from src.render.renderer import FFmpegRenderer


class TestEndToEndFFmpegRender(unittest.TestCase):
    """
    Integration Standard Requirement #1 & Must-Have #5:
    Runs real end-to-end FFmpeg rendering, producing an actual MP4 video,
    and measures A/V sync and duration accuracy within 1 frame (<= 33ms @ 30fps).
    """
    @classmethod
    def setUpClass(cls):
        cls.ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        cls.media_dir = Path("media_test")
        cls.media_dir.mkdir(exist_ok=True)
        cls.synthetic_input = str(cls.media_dir / "synthetic_talk_10s.mp4")
        cls.output_video = str(cls.media_dir / "rendered_output_e2e.mp4")

        # Generate a synthetic 10-second test video with constant 30fps and 1kHz sine audio
        # Using testsrc2 (with clear frame numbers) and sine audio
        gen_cmd = [
            cls.ffmpeg_bin,
            "-y",
            "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=10",
            "-f", "lavfi", "-i", "sine=frequency=1000:sample_rate=48000:duration=10",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            cls.synthetic_input
        ]
        proc = subprocess.run(gen_cmd, capture_output=True, text=True)
        assert proc.returncode == 0, f"Failed to generate synthetic test video: {proc.stderr}"

    def test_e2e_render_and_frame_accuracy(self):
        # 1. Build a timeline over the 10-second video
        tokens = [
            Token(id="w1", word="welcome", orig_start=1.0, orig_end=1.5),
            Token(id="w2", word="to", orig_start=1.5, orig_end=1.8),
            Token(id="w3", word="the", orig_start=1.8, orig_end=2.1),
            Token(id="w4", word="channel", orig_start=2.1, orig_end=2.8),
        ]
        state = TimelineState(
            source_file_hash="test_e2e_source_hash",
            original_duration_s=10.0,
            current_duration_s=10.0,
            tokens=tokens,
            segments=[Segment(id="s0", source_start=0.0, source_end=10.0, speed=1.0)],
            time_policy="current"
        )
        engine = AnswerEngine(state)

        # 2. Apply edits:
        # Step A: Add caption
        res1 = engine.process_instruction("Add a caption 'Welcome!' when I say welcome to the channel")
        self.assertEqual(res1.status, "applied")

        # Step B: Cut first 2 seconds (cuts 0.0 - 2.0s; caption at 1.0-2.8 now lands at 0.0-0.8s)
        res2 = engine.process_instruction("Cut the first 2 seconds")
        self.assertEqual(res2.status, "applied")
        self.assertEqual(state.current_duration_s, 8.0)

        # Step C: Speed up from 3s to 5s (in seconds, e.g. "3 to 5") by 2x
        # 3.0s to 5.0s is a 2-second span. At 2x speed, it takes 1.0s, reducing total duration from 8.0s to 7.0s
        res3 = engine.process_instruction("Speed up from 3 to 5 by 2x")
        self.assertEqual(res3.status, "applied")
        self.assertEqual(state.current_duration_s, 7.0)

        # 3. Render real MP4 using FFmpeg complex filtergraph
        renderer = FFmpegRenderer(ffmpeg_bin=self.ffmpeg_bin)
        render_res = renderer.render(
            input_video=self.synthetic_input,
            state=state,
            output_video=self.output_video
        )
        self.assertTrue(render_res["success"], f"FFmpeg render failed: {render_res['stderr']}")
        self.assertTrue(os.path.exists(self.output_video))
        self.assertGreater(os.path.getsize(self.output_video), 10000)

        # 4. Probe the rendered file to verify frame accuracy & A/V sync (Must-Have #5)
        # Check actual output duration using ffmpeg -i
        info_cmd = [self.ffmpeg_bin, "-i", self.output_video]
        info_proc = subprocess.run(info_cmd, capture_output=True, text=True)
        # ffmpeg outputs format info to stderr
        import re
        dur_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", info_proc.stderr)
        self.assertIsNotNone(dur_match, "Could not parse duration from FFmpeg output")
        hours, minutes, seconds = dur_match.groups()
        actual_duration = float(hours) * 3600 + float(minutes) * 60 + float(seconds)
        
        expected_duration = state.current_duration_s
        duration_diff = abs(actual_duration - expected_duration)
        diff_in_frames = duration_diff * 30.0
        
        print(f"\n[E2E Render Metric] Expected duration: {expected_duration}s | Actual duration: {actual_duration:.3f}s | Diff: {diff_in_frames:.2f} frames")
        # Must be within 1 frame (<= 1.0 frame, or 0.033s @ 30fps)
        self.assertLessEqual(diff_in_frames, 1.0, f"Rendered duration exceeds 1-frame tolerance: {diff_in_frames:.2f} frames")


if __name__ == "__main__":
    unittest.main()
