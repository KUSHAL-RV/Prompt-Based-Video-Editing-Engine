import unittest
from src.engine.state import TimelineState, Token, Segment
from src.engine.engine import TimelineEngine


class TestTimelineEngine(unittest.TestCase):
    def test_content_anchoring_and_hash(self):
        tokens = [
            Token(id="w1", word="welcome", orig_start=42.0, orig_end=42.5),
            Token(id="w2", word="to", orig_start=42.5, orig_end=42.8),
            Token(id="w3", word="the", orig_start=42.8, orig_end=43.1),
            Token(id="w4", word="channel", orig_start=43.1, orig_end=44.0),
        ]
        initial_segments = [Segment(id="s1", source_start=0.0, source_end=100.0, speed=1.0)]
        state = TimelineState(
            source_file_hash="mock_hash_123",
            original_duration_s=100.0,
            current_duration_s=100.0,
            tokens=tokens,
            segments=initial_segments,
        )
        engine = TimelineEngine(state)

        # 1. Add caption
        cap = engine.add_caption("Welcome!", "w1", "w4")
        self.assertEqual(cap.start_token_id, "w1")

        # Caption start at 42.0
        self.assertEqual(engine.original_to_current_time(42.0), 42.0)

        # 2. Cut first 30 seconds
        engine.cut_range(0.0, 30.0)
        self.assertEqual(engine.state.current_duration_s, 70.0)

        # Caption shifts automatically to 12.0
        self.assertEqual(engine.original_to_current_time(42.0), 12.0)

        # 3. Deterministic hash
        h1 = state.canonical_hash()
        h2 = state.canonical_hash()
        self.assertEqual(h1, h2)


if __name__ == "__main__":
    unittest.main()

