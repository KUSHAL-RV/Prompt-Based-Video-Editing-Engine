"""
Hard cases and edge case test suite.
Tests the 5 hidden test archetypes, audio anomalies, and integration boundary conditions.
"""
import unittest
from src.engine.state import TimelineState, Token, Segment, Effect
from src.engine.answers import AnswerEngine
from src.engine.engine import TimelineEngine
from src.engine.parser import parse_deterministic, IntentType
from src.engine.semantic import search_tokens, format_disambiguation_options
from src.intake.stt_adapter import transcribe_mock, SilenceInterval
from src.intake.diarizer import diarize, detect_overlaps, detect_speaker_swaps
from src.render.otio_export import OTIOExporter
from src.render.manifest import generate_manifest
from src.render.audio_ducking import compute_ducking_curve
from tests.conftest import make_test_state


class TestHardCasesSilenceAndPauses(unittest.TestCase):
    """Advanced: Deliberate pauses survive silence removal."""

    def test_deliberate_pause_classification(self):
        result = transcribe_mock()
        deliberate = [s for s in result.silences if s.is_deliberate]
        non_deliberate = [s for s in result.silences if not s.is_deliberate]
        # Mock transcript should have at least one deliberate pause (after period)
        self.assertGreater(len(deliberate), 0, "Should detect at least one deliberate pause")
        self.assertGreater(len(non_deliberate), 0, "Should detect at least one non-deliberate silence")

    def test_filler_detection(self):
        result = transcribe_mock()
        fillers = [t for t in result.tokens if t.is_filler]
        filler_words = [t.word.lower().strip(".,") for t in fillers]
        self.assertIn("um", filler_words)
        self.assertIn("uh", filler_words)
        self.assertGreaterEqual(len(fillers), 2)


class TestHardCasesSemanticSearch(unittest.TestCase):
    """Advanced: Meaning-based search matches synonyms."""

    def test_pricing_matches_cost_and_subscription(self):
        result = transcribe_mock()
        matches = search_tokens(result.tokens, "pricing")
        # Should find multiple distinct regions mentioning pricing/cost/subscription
        self.assertGreater(len(matches), 0, "Should find at least one semantic match for 'pricing'")
        all_words = []
        for m in matches:
            all_words.extend([w.lower().strip(".,") for w in m.matched_words])
        # Should match at least one synonym (cost, subscription, pricing)
        found_synonyms = {"pricing", "cost", "subscription", "affordable", "rates"} & set(all_words)
        self.assertGreater(len(found_synonyms), 0, "Should match pricing-related synonyms")

    def test_disambiguation_options_formatting(self):
        result = transcribe_mock()
        matches = search_tokens(result.tokens, "pricing")
        options = format_disambiguation_options(matches)
        self.assertIsInstance(options, list)
        for opt in options:
            self.assertIn(":", opt)  # Should contain timestamp


class TestHardCasesDiarization(unittest.TestCase):
    """Outstanding: Overlapping speech & speaker-label swap warnings."""

    def test_overlap_detection(self):
        result = transcribe_mock()
        overlaps = detect_overlaps(result.tokens)
        # Mock transcript has overlapping speech zone
        self.assertGreater(len(overlaps), 0, "Should detect overlapping speech")

    def test_speaker_swap_warnings(self):
        result = transcribe_mock()
        swaps = detect_speaker_swaps(result.tokens, min_confidence=0.7)
        # Transitions with low boundary confidence should be flagged
        # (depends on mock data having low-conf transitions)
        for swap in swaps:
            self.assertLess(swap.confidence, 0.7)
            self.assertIn("may be swapped", swap.message)

    def test_full_diarization_analysis(self):
        result = transcribe_mock()
        dia = diarize(result.tokens)
        self.assertIn("spk_0", dia.speaker_map)
        self.assertIn("spk_1", dia.speaker_map)
        self.assertGreater(dia.speaker_durations["spk_0"], 0)

    def test_low_confidence_flagging(self):
        result = transcribe_mock()
        low_conf = [t for t in result.tokens if t.confidence < 0.6]
        self.assertGreater(len(low_conf), 0, "Mock transcript should have low-confidence words")
        # Verify warnings include low-confidence flagging
        low_conf_warnings = [w for w in result.warnings if "Low confidence" in w]
        self.assertGreater(len(low_conf_warnings), 0)


class TestHardCasesNoAudioGraceful(unittest.TestCase):
    """Outstanding: Graceful handling of no-audio videos."""

    def test_no_audio_state(self):
        # Timeline with no tokens simulates no-audio video
        state = TimelineState(
            source_file_hash="no_audio_hash",
            original_duration_s=60.0,
            current_duration_s=60.0,
            tokens=[],
            segments=[Segment(id="seg_0", source_start=0.0, source_end=60.0, speed=1.0)]
        )
        engine = AnswerEngine(state)
        res = engine.process_instruction("Add a caption 'Hello' when I say hello")
        self.assertEqual(res.status, "rejected")


class TestHardCasesDeterministicParser(unittest.TestCase):
    """Must-Have 4: Deterministic rule parser catches unambiguous commands."""

    def test_cut_first_parsed(self):
        result = parse_deterministic("Cut the first 30 seconds")
        self.assertEqual(result.intent, IntentType.CUT_FIRST)
        self.assertEqual(result.params["seconds"], 30.0)

    def test_speed_range_parsed(self):
        result = parse_deterministic("Speed up from 1:00 to 1:30 by 2x")
        self.assertEqual(result.intent, IntentType.SPEED_RANGE)
        self.assertEqual(result.params["start"], 60.0)
        self.assertEqual(result.params["end"], 90.0)
        self.assertEqual(result.params["speed"], 2.0)

    def test_undo_redo_parsed(self):
        self.assertEqual(parse_deterministic("undo").intent, IntentType.UNDO)
        self.assertEqual(parse_deterministic("redo").intent, IntentType.REDO)

    def test_caption_add_parsed(self):
        result = parse_deterministic("Add a caption 'Welcome!' when I say welcome to the channel")
        self.assertEqual(result.intent, IntentType.ADD_CAPTION)
        self.assertEqual(result.params["text"], "Welcome!")

    def test_unknown_falls_through(self):
        result = parse_deterministic("Make the video more engaging")
        self.assertEqual(result.intent, IntentType.UNKNOWN)

    def test_restore_parsed(self):
        result = parse_deterministic("Actually, put the intro back")
        self.assertEqual(result.intent, IntentType.RESTORE)
        self.assertIn("intro", result.params["label"])

    def test_remove_fillers_parsed(self):
        result = parse_deterministic("Remove all the filler words")
        self.assertEqual(result.intent, IntentType.REMOVE_FILLERS)

    def test_mute_range_parsed(self):
        result = parse_deterministic("Mute from 1:00 to 1:30")
        self.assertEqual(result.intent, IntentType.MUTE_RANGE)
        self.assertEqual(result.params["start"], 60.0)

    def test_bleep_word_parsed(self):
        result = parse_deterministic("Bleep the word 'damn'")
        self.assertEqual(result.intent, IntentType.BLEEP_WORD)
        self.assertEqual(result.params["word"], "damn")


class TestHardCasesOTIOAndManifest(unittest.TestCase):
    """Outstanding: OTIO export and manifest generation."""

    def test_otio_has_video_and_audio_tracks(self):
        state = make_test_state()
        otio = OTIOExporter.export(state)
        tracks = otio["tracks"]["children"]
        self.assertEqual(len(tracks), 2)
        self.assertEqual(tracks[0]["kind"], "Video")
        self.assertEqual(tracks[1]["kind"], "Audio")

    def test_otio_has_caption_markers(self):
        state = make_test_state()
        engine = TimelineEngine(state)
        engine.add_caption("Test Caption", "w1", "w4")
        otio = OTIOExporter.export(state)
        markers = otio["tracks"]["children"][0].get("markers", [])
        self.assertGreater(len(markers), 0)
        self.assertEqual(markers[0]["name"], "Test Caption")

    def test_manifest_generation(self):
        manifest = generate_manifest(
            job_id="job_test123",
            session_id="sess_test456",
            timeline_hash="abc123def456",
            source_hash="source_hash_789",
            output_duration_s=270.0,
            warnings=["VFR normalized to CFR"]
        )
        d = manifest.to_dict()
        self.assertEqual(d["job_id"], "job_test123")
        self.assertEqual(len(d["providers"]), 3)
        self.assertEqual(d["output_duration_s"], 270.0)
        self.assertIn("VFR normalized to CFR", d["warnings"])
        self.assertGreater(len(d["licenses"]), 0)


class TestHardCasesAudioDucking(unittest.TestCase):
    """Advanced: Audio ducking computation."""

    def test_ducking_curve_generation(self):
        result = transcribe_mock()
        curve = compute_ducking_curve(result.tokens, 300.0)
        self.assertGreater(len(curve), 0)
        # Should have ducked segments (negative dB) and full segments (0 dB)
        ducked = [s for s in curve if s.volume_db < 0]
        full = [s for s in curve if s.volume_db == 0]
        self.assertGreater(len(ducked), 0, "Should have ducked regions during speech")
        self.assertGreater(len(full), 0, "Should have full-volume regions during silence")


class TestHardCasesDestructiveSafety(unittest.TestCase):
    """Advanced: Destructive operations are rejected."""

    def test_cut_whole_video_rejected(self):
        state = make_test_state(duration=100.0)
        engine = AnswerEngine(state)
        res = engine.process_instruction("Cut the first 100 seconds")
        self.assertEqual(res.status, "rejected")

    def test_speed_exceeds_limit(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        res = engine.process_instruction("Speed up from 0:00 to 1:00 by 100x")
        self.assertEqual(res.status, "rejected")


class TestHardCasesRepeatedCommands(unittest.TestCase):
    """Advanced: Repeated identical commands don't corrupt state."""

    def test_double_cut_same_range(self):
        state = make_test_state()
        engine = AnswerEngine(state)
        res1 = engine.process_instruction("Cut the first 10 seconds")
        self.assertEqual(res1.status, "applied")
        self.assertEqual(state.current_duration_s, 290.0)
        # Second cut of "first 10 seconds" operates on the NOW-shorter timeline
        # It cuts 0-10 from current, which maps to 10-20 in original
        res2 = engine.process_instruction("Cut the first 10 seconds")
        self.assertEqual(res2.status, "applied")
        self.assertEqual(state.current_duration_s, 280.0)
        # State should be consistent: two clean cuts, no corruption
        self.assertIsNotNone(state.canonical_hash())


if __name__ == "__main__":
    unittest.main()
