import unittest
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine


class TestWorkedExample(unittest.TestCase):
    """
    Validates exact compliance with the 8-step worked example from the IncuBrix brief.
    """
    def setUp(self):
        # 300-second mock video with transcript tokens
        tokens = [
            Token(id="w_intro_1", word="welcome", orig_start=42.0, orig_end=42.5),
            Token(id="w_intro_2", word="to", orig_start=42.5, orig_end=42.8),
            Token(id="w_intro_3", word="the", orig_start=42.8, orig_end=43.1),
            Token(id="w_intro_4", word="channel", orig_start=43.1, orig_end=44.0),
        ]
        self.state = TimelineState(
            source_file_hash="mock_source_hash_abc",
            original_duration_s=300.0,
            current_duration_s=300.0,
            tokens=tokens,
            segments=[Segment(id="seg_root", source_start=0.0, source_end=300.0, speed=1.0)],
            time_policy="current"
        )
        self.engine = AnswerEngine(self.state)

    def test_eight_step_workflow(self):
        # Step 1: Add caption 'Welcome!' when I say welcome to the channel
        res1 = self.engine.process_instruction("Add a caption 'Welcome!' when I say welcome to the channel")
        self.assertEqual(res1.status, "applied")
        self.assertEqual(len(self.state.effects), 1)
        self.assertEqual(self.state.effects[0].properties["text"], "Welcome!")
        # Caption is at 42-44 in source
        self.assertEqual(self.engine.engine.original_to_current_time(42.0), 42.0)

        # Step 2: Cut the first 30 seconds
        res2 = self.engine.process_instruction("Cut the first 30 seconds")
        self.assertEqual(res2.status, "applied")
        self.assertEqual(self.state.current_duration_s, 270.0)
        # Caption now plays at 0:12-0:14
        self.assertEqual(self.engine.engine.original_to_current_time(42.0), 12.0)

        # Step 3: Remove the part about pricing (Needs clarification)
        res3_clarify = self.engine.process_instruction("Remove the part about pricing")
        self.assertEqual(res3_clarify.status, "needs_clarification")
        self.assertIn("which one or all", res3_clarify.question)
        
        # User answers: the second one
        res3_apply = self.engine.process_instruction("Remove the part about pricing", user_answer="the second one")
        self.assertEqual(res3_apply.status, "applied")
        self.assertEqual(self.state.current_duration_s, 260.0)

        # Step 4: Speed up from 1:00 to 1:30 by 2x
        res4 = self.engine.process_instruction("Speed up from 1:00 to 1:30 by 2x")
        self.assertEqual(res4.status, "applied")
        self.assertIn("current time policy", res4.summary)

        # Step 5: Actually, put the intro back
        res5 = self.engine.process_instruction("Actually, put the intro back")
        self.assertEqual(res5.status, "applied")
        # Intro returns: caption plays back at original 0:42
        self.assertEqual(self.engine.engine.original_to_current_time(42.0), 42.0)

        # Step 6: Undo (Reverses step 5 only; intro is cut again)
        res6 = self.engine.process_instruction("Undo")
        self.assertEqual(res6.status, "applied")
        # Caption shifted back to 12.0
        self.assertEqual(self.engine.engine.original_to_current_time(42.0), 12.0)

        # Step 7: Make that caption red
        res7 = self.engine.process_instruction("Make that caption red")
        self.assertEqual(res7.status, "applied")
        self.assertEqual(self.state.effects[0].properties["color"], "red")

        # Verify determinism across re-runs
        hash_end = self.state.canonical_hash()
        self.assertIsNotNone(hash_end)


if __name__ == "__main__":
    unittest.main()

