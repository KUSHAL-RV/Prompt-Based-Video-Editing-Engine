"""
Must-haves verification test suite (1-8).
"""
import unittest
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine
from src.engine.engine import TimelineEngine
from tests.conftest import make_test_state


class TestMustHave1NeverDamageOriginal(unittest.TestCase):
    def test_source_hash_immutable(self):
        state = make_test_state()
        original_hash = state.source_file_hash
        engine = AnswerEngine(state)
        engine.process_instruction("Cut the first 30 seconds")
        engine.process_instruction("Speed up from 1:00 to 1:30 by 2x")
        engine.process_instruction("Undo")
        self.assertEqual(state.source_file_hash, original_hash)

    def test_original_duration_preserved(self):
        state = make_test_state()
        orig_dur = state.original_duration_s
        engine = AnswerEngine(state)
        engine.process_instruction("Cut the first 50 seconds")
        self.assertEqual(state.original_duration_s, orig_dur)


class TestMustHave2EditsStickToContent(unittest.TestCase):
    def test_caption_follows_words_through_cut(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        engine.process_instruction("Add a caption 'Welcome!' when I say welcome to the channel")
        self.assertEqual(state.effects[0].start_token_id, "w1")

        engine.process_instruction("Cut the first 30 seconds")
        # Caption still bound to w1, which is at orig 42s, now at 12s presentation
        t = engine.engine.original_to_current_time(42.0)
        self.assertAlmostEqual(t, 12.0, places=2)


class TestMustHave3ThreeWayAnswers(unittest.TestCase):
    def test_applied(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        res = engine.process_instruction("Cut the first 10 seconds")
        self.assertEqual(res.status, "applied")
        self.assertIsNotNone(res.timeline_hash)

    def test_needs_clarification(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        res = engine.process_instruction("Remove the part about pricing")
        self.assertEqual(res.status, "needs_clarification")
        self.assertIsNotNone(res.question)
        self.assertIsNotNone(res.options)

    def test_rejected(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        res = engine.process_instruction("Do something impossible and magical")
        self.assertEqual(res.status, "rejected")
        self.assertIsNotNone(res.reason)


class TestMustHave4Determinism(unittest.TestCase):
    def test_three_runs_identical_hash(self):
        hashes = []
        for _ in range(3):
            state = make_test_state()
            engine = AnswerEngine(state)
            engine.process_instruction("Add a caption 'Welcome!' when I say welcome to the channel")
            engine.process_instruction("Cut the first 30 seconds")
            hashes.append(state.canonical_hash())
        self.assertEqual(hashes[0], hashes[1])
        self.assertEqual(hashes[1], hashes[2])


class TestMustHave6UndoRedo(unittest.TestCase):
    def test_linear_undo(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        engine.process_instruction("Cut the first 30 seconds")
        self.assertEqual(state.current_duration_s, 270.0)
        engine.process_instruction("Undo")
        self.assertEqual(state.current_duration_s, 300.0)

    def test_undo_nothing_rejected(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        res = engine.process_instruction("Undo")
        self.assertEqual(res.status, "rejected")


class TestMustHave7TimePolicy(unittest.TestCase):
    def test_time_policy_stated_in_response(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        res = engine.process_instruction("Speed up from 1:00 to 1:30 by 2x")
        self.assertEqual(res.status, "applied")
        self.assertIsNotNone(res.time_policy_used)
        self.assertIn("time policy", res.summary.lower())


if __name__ == "__main__":
    unittest.main()
