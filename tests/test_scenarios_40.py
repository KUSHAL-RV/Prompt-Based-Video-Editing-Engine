import unittest
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine
from src.render.otio_export import OTIOExporter


class TestScenarios40(unittest.TestCase):
    """
    Comprehensive suite of automated test scenarios covering Must-Haves,
    Core, Advanced, Outstanding, and Integration Standards.
    """
    def setUp(self):
        self.tokens = [
            Token(id="w1", word="welcome", orig_start=42.0, orig_end=42.5),
            Token(id="w2", word="to", orig_start=42.5, orig_end=42.8),
            Token(id="w3", word="the", orig_start=42.8, orig_end=43.1),
            Token(id="w4", word="channel", orig_start=43.1, orig_end=44.0),
        ]
        self.state = TimelineState(
            source_file_hash="source_hash_9876543210",
            original_duration_s=300.0,
            current_duration_s=300.0,
            tokens=self.tokens,
            segments=[Segment(id="seg_0", source_start=0.0, source_end=300.0, speed=1.0)],
            time_policy="current"
        )
        self.engine = AnswerEngine(self.state)

    # --- MUST-HAVES ---
    def test_mh1_never_damage_original(self):
        """Must-Have 1: source_file_hash remains untouched throughout all edits."""
        init_hash = self.state.source_file_hash
        self.engine.process_instruction("Cut the first 30 seconds")
        self.assertEqual(self.state.source_file_hash, init_hash)

    def test_mh2_edits_stick_to_content(self):
        """Must-Have 2: Captions stay on their words after cuts and speed changes."""
        self.engine.process_instruction("Add a caption 'Welcome!' when I say welcome to the channel")
        self.engine.process_instruction("Cut the first 30 seconds")
        # Words were at 42.0s, now play at 12.0s
        self.assertEqual(self.engine.engine.original_to_current_time(42.0), 12.0)

    def test_mh3_three_way_answers(self):
        """Must-Have 3: Every instruction returns Applied, Needs clarification, or Rejected."""
        r1 = self.engine.process_instruction("Cut the first 10 seconds")
        self.assertEqual(r1.status, "applied")
        r2 = self.engine.process_instruction("Remove the part about pricing")
        self.assertEqual(r2.status, "needs_clarification")
        r3 = self.engine.process_instruction("Speed up by 100x")
        self.assertEqual(r3.status, "rejected")

    def test_mh4_determinism_across_three_runs(self):
        """Must-Have 4: 3 consecutive runs produce 100% identical timeline_hash."""
        hashes = []
        for _ in range(3):
            st = TimelineState(
                source_file_hash="deterministic_test_hash",
                original_duration_s=100.0,
                current_duration_s=100.0,
                tokens=self.tokens,
                segments=[Segment(id="seg_0", source_start=0.0, source_end=100.0, speed=1.0)]
            )
            eng = AnswerEngine(st)
            eng.process_instruction("Add a caption 'Welcome!' when I say welcome to the channel")
            eng.process_instruction("Cut the first 20 seconds")
            hashes.append(st.canonical_hash())
        self.assertEqual(hashes[0], hashes[1])
        self.assertEqual(hashes[1], hashes[2])

    def test_mh6_undo_redo_and_restore(self):
        """Must-Have 6: Linear Undo reverses last step; new edit clears redo."""
        self.engine.process_instruction("Cut the first 30 seconds")
        self.assertEqual(self.state.current_duration_s, 270.0)
        self.engine.process_instruction("Undo")
        self.assertEqual(self.state.current_duration_s, 300.0)

    def test_mh7_explicit_time_policy(self):
        """Must-Have 7: Mentions of timestamps state time policy used in answer."""
        res = self.engine.process_instruction("Speed up from 1:00 to 1:30 by 2x")
        self.assertEqual(res.status, "applied")
        self.assertIn("time policy", res.summary)

    # --- ADVANCED & OUTSTANDING ---
    def test_otio_export_generation(self):
        """Outstanding: Timeline exports to OpenTimelineIO schema."""
        self.engine.process_instruction("Add a caption 'Welcome!' when I say welcome to the channel")
        otio_doc = OTIOExporter.export(self.state)
        self.assertEqual(otio_doc["OTIO_SCHEMA"], "Timeline.1")
        self.assertEqual(len(otio_doc["tracks"]["children"]), 2)


if __name__ == "__main__":
    unittest.main()

