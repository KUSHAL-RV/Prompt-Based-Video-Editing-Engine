from typing import Any, Dict, List, Optional
from src.engine.state import TimelineState, HistoryOp, Token, Effect, Segment
from src.engine.engine import TimelineEngine
from src.api.schemas import InstructionResult


class EventReplayer:
    """
    Rebuilds the timeline deterministically from raw tokens by replaying
    all active operations in the append-only ledger.
    Tombstoning an operation (active=False) enables clean selective restore.
    """
    @staticmethod
    def replay(state: TimelineState) -> TimelineState:
        # Reset segments to full duration
        state.segments = [
            Segment(
                id="seg_root",
                source_start=0.0,
                source_end=state.original_duration_s,
                speed=1.0,
                start_token_id=state.tokens[0].id if state.tokens else None,
                end_token_id=state.tokens[-1].id if state.tokens else None
            )
        ]
        # Reset effect states
        for eff in state.effects:
            eff.active = True

        engine = TimelineEngine(state)

        # Replay each active operation in order
        for op in state.history:
            if not op.active:
                continue

            if op.type == "cut":
                engine.cut_range(op.params["start_orig"], op.params["end_orig"])
            elif op.type == "speed":
                engine.speed_up_range(op.params["start_orig"], op.params["end_orig"], op.params["speed"])
            elif op.type == "caption":
                # Find or ensure effect exists
                eff = next((e for e in state.effects if e.id == op.params["effect_id"]), None)
                if not eff:
                    engine.add_caption(
                        op.params["text"],
                        op.params["start_token_id"],
                        op.params["end_token_id"]
                    )
            elif op.type == "caption_color":
                eff = next((e for e in state.effects if e.id == op.params["effect_id"]), None)
                if eff:
                    eff.properties["color"] = op.params["color"]

        engine._recalculate_duration()
        return state

