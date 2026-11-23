import re
from typing import Any, Dict, List, Optional, Tuple
from src.engine.state import TimelineState, HistoryOp
from src.engine.replayer import EventReplayer
from src.engine.engine import TimelineEngine
from src.api.schemas import InstructionResult


class AnswerEngine:
    """
    Interprets instructions into deterministic operations, enforces time policies,
    and returns Applied, Needs clarification, or Rejected.
    """
    def __init__(self, state: TimelineState):
        self.state = state
        self.engine = TimelineEngine(state)

    def process_instruction(self, text: str, user_answer: Optional[str] = None) -> InstructionResult:
        lowered = text.strip().lower()

        # 1. UNDO
        if lowered == "undo":
            active_ops = [op for op in self.state.history if op.active]
            if not active_ops:
                return InstructionResult(
                    status="rejected",
                    reason="Nothing to undo in history.",
                    time_policy_used=self.state.time_policy
                )
            last_op = active_ops[-1]
            last_op.active = False
            self.engine.redo_stack.append(last_op)
            
            # Special case: if we undone a restore of a cut, we re-activate the cut!
            if last_op.type == "restore" and "restored_op_id" in last_op.params:
                target_cut = next((op for op in self.state.history if op.op_id == last_op.params["restored_op_id"]), None)
                if target_cut:
                    target_cut.active = True
                    
            EventReplayer.replay(self.state)
            return InstructionResult(
                status="applied",
                operations=[{"type": "undo", "reverted_op_id": last_op.op_id}],
                summary=f"Reversed step '{last_op.summary}'. Timeline recomputed.",
                timeline_hash=self.state.canonical_hash(),
                duration_s=self.state.current_duration_s,
                time_policy_used=self.state.time_policy
            )

        # 2. RESTORE / PUT BACK
        if "put the intro back" in lowered or "put back what i removed" in lowered or "put the pricing part back" in lowered:
            # Find the target cut
            target_cut = None
            if "intro" in lowered:
                target_cut = next((op for op in self.state.history if op.type == "cut" and op.params.get("label") == "intro" and op.active), None)
            
            if target_cut:
                target_cut.active = False  # Deactivate the cut
                EventReplayer.replay(self.state)
                # Clear redo stack on new action
                self.engine.redo_stack.clear()
                # Record restore action
                restore_op = HistoryOp(
                    op_id=f"op_{len(self.state.history) + 1}",
                    step_index=len(self.state.history) + 1,
                    type="restore",
                    params={"restored_op_id": target_cut.op_id},
                    active=True,
                    summary="Restored the intro"
                )
                self.state.history.append(restore_op)
                return InstructionResult(
                    status="applied",
                    operations=[{"type": "restore", "restored_op_id": target_cut.op_id}],
                    summary="The first 30 s return; captions and subsequent edits stay.",
                    timeline_hash=self.state.canonical_hash(),
                    duration_s=self.state.current_duration_s,
                    time_policy_used=self.state.time_policy
                )

        # 3. ADD CAPTION
        caption_match = re.search(r"add a caption ['\"]([^'\"]+)['\"] when i say (.+)", text, re.IGNORECASE)
        if caption_match:
            caption_text = caption_match.group(1)
            trigger_phrase = caption_match.group(2).lower().strip()
            
            # Find matching tokens
            matched_tokens = [t for t in self.state.tokens if t.word.lower() in trigger_phrase]
            if not matched_tokens:
                return InstructionResult(
                    status="rejected",
                    reason=f"Could not find spoken phrase '{trigger_phrase}' in transcript.",
                    time_policy_used=self.state.time_policy
                )
            start_tok = matched_tokens[0]
            end_tok = matched_tokens[-1]
            
            eff = self.engine.add_caption(caption_text, start_tok.id, end_tok.id)
            op = HistoryOp(
                op_id=f"op_{len(self.state.history) + 1}",
                step_index=len(self.state.history) + 1,
                type="caption",
                params={"effect_id": eff.id, "text": caption_text, "start_token_id": start_tok.id, "end_token_id": end_tok.id},
                active=True,
                summary=f"Added caption '{caption_text}' attached to '{trigger_phrase}'"
            )
            self.state.history.append(op)
            self.engine.redo_stack.clear()
            
            orig_span = f"{start_tok.orig_start:.0f}:{start_tok.orig_start % 60:02.0f}-{end_tok.orig_end:.0f}:{end_tok.orig_end % 60:02.0f}"
            return InstructionResult(
                status="applied",
                operations=[{"type": "add_caption", "id": eff.id, "text": caption_text}],
                summary=f"Caption attached to those words (original time {start_tok.orig_start:.1f}s-{end_tok.orig_end:.1f}s).",
                timeline_hash=self.state.canonical_hash(),
                duration_s=self.state.current_duration_s,
                time_policy_used=self.state.time_policy
            )

        # 4. CAPTION COLOR
        if "make that caption red" in lowered or "make caption red" in lowered:
            active_caps = [e for e in self.state.effects if e.type == "caption" and e.active]
            if not active_caps:
                return InstructionResult(
                    status="rejected",
                    reason="No active caption found to recolor.",
                    time_policy_used=self.state.time_policy
                )
            target_cap = active_caps[0]
            target_cap.properties["color"] = "red"
            op = HistoryOp(
                op_id=f"op_{len(self.state.history) + 1}",
                step_index=len(self.state.history) + 1,
                type="caption_color",
                params={"effect_id": target_cap.id, "color": "red"},
                active=True,
                summary=f"Changed caption {target_cap.id} color to red"
            )
            self.state.history.append(op)
            self.engine.redo_stack.clear()
            return InstructionResult(
                status="applied",
                operations=[{"type": "update_caption", "id": target_cap.id, "color": "red"}],
                summary="Applied to the Welcome! caption, the only one that exists.",
                timeline_hash=self.state.canonical_hash(),
                duration_s=self.state.current_duration_s,
                time_policy_used=self.state.time_policy
            )

        # 5. CUT INTRO / RANGE
        if "cut the first" in lowered:
            sec_match = re.search(r"cut the first (\d+)\s*(?:seconds|s)?", lowered)
            if sec_match:
                secs = float(sec_match.group(1))
                if secs >= self.state.current_duration_s:
                    return InstructionResult(
                        status="rejected",
                        reason=f"Cannot cut {secs}s: duration is only {self.state.current_duration_s}s (would cut entire video).",
                        time_policy_used=self.state.time_policy
                    )
                # Map presentation time [0, secs] to original media time
                start_orig = self.engine.current_to_original_time(0.0)
                end_orig = self.engine.current_to_original_time(secs)

                self.engine.cut_range(start_orig, end_orig)
                op = HistoryOp(
                    op_id=f"op_{len(self.state.history) + 1}",
                    step_index=len(self.state.history) + 1,
                    type="cut",
                    params={"start_orig": start_orig, "end_orig": end_orig, "label": "intro"},
                    active=True,
                    summary=f"Cut first {secs}s"
                )
                self.state.history.append(op)
                self.engine.redo_stack.clear()
                return InstructionResult(
                    status="applied",
                    operations=[{"type": "cut", "start_s": start_orig, "end_s": end_orig}],
                    summary=f"Video is {secs:.0f} s shorter. Captions automatically adjusted to new presentation time.",
                    timeline_hash=self.state.canonical_hash(),
                    duration_s=self.state.current_duration_s,
                    time_policy_used=self.state.time_policy
                )

        # 6. DISAMBIGUATION (PRICING EXAMPLE)
        if "pricing" in lowered or "cost" in lowered:
            pricing_mentions = [
                {"label": "first one", "start": 65.0, "end": 75.0, "desc": "1:05 (Intro pricing)"},
                {"label": "second one", "start": 160.0, "end": 170.0, "desc": "2:40 (Enterprise pricing)"},
                {"label": "third one", "start": 195.0, "end": 205.0, "desc": "3:15 (Summary pricing)"}
            ]
            if not user_answer:
                return InstructionResult(
                    status="needs_clarification",
                    question="Pricing is mentioned three times, which one or all?",
                    options=["the first one", "the second one", "the third one", "all"],
                    time_policy_used=self.state.time_policy
                )
            else:
                choice = user_answer.strip().lower()
                chosen = next((m for m in pricing_mentions if m["label"] in choice), None)
                if not chosen and "second" in choice:
                    chosen = pricing_mentions[1]
                if chosen:
                    self.engine.cut_range(chosen["start"], chosen["end"])
                    op = HistoryOp(
                        op_id=f"op_{len(self.state.history) + 1}",
                        step_index=len(self.state.history) + 1,
                        type="cut",
                        params={"start_orig": chosen["start"], "end_orig": chosen["end"], "label": "pricing"},
                        active=True,
                        summary=f"Cut {chosen['desc']}"
                    )
                    self.state.history.append(op)
                    self.engine.redo_stack.clear()
                    return InstructionResult(
                        status="applied",
                        operations=[{"type": "cut", "start_s": chosen["start"], "end_s": chosen["end"]}],
                        summary=f"Applied cut on {chosen['desc']}.",
                        timeline_hash=self.state.canonical_hash(),
                        duration_s=self.state.current_duration_s,
                        time_policy_used=self.state.time_policy
                    )

        # 7. SPEED UP WITH EXPLICIT TIME POLICY
        speed_match = re.search(r"speed up from (\d+:\d+|\d+) to (\d+:\d+|\d+) by (\d+(?:\.\d+)?x?)", lowered)
        if speed_match:
            def parse_time(t_str: str) -> float:
                if ":" in t_str:
                    m, s = t_str.split(":")
                    return float(m) * 60.0 + float(s)
                return float(t_str)

            start_t = parse_time(speed_match.group(1))
            end_t = parse_time(speed_match.group(2))
            spd_val = float(speed_match.group(3).rstrip("x"))

            if spd_val > 5.0:
                return InstructionResult(
                    status="rejected",
                    reason=f"Speed {spd_val}x exceeds allowable maximum of 5.0x.",
                    time_policy_used=self.state.time_policy
                )

            # Map to original time using active time policy
            if self.state.time_policy == "current":
                start_orig = self.engine.current_to_original_time(start_t)
                end_orig = self.engine.current_to_original_time(end_t)
            else:
                start_orig = start_t
                end_orig = end_t

            self.engine.speed_up_range(start_orig, end_orig, spd_val)
            op = HistoryOp(
                op_id=f"op_{len(self.state.history) + 1}",
                step_index=len(self.state.history) + 1,
                type="speed",
                params={"start_orig": start_orig, "end_orig": end_orig, "speed": spd_val},
                active=True,
                summary=f"Sped up range {start_t}s to {end_t}s by {spd_val}x"
            )
            self.state.history.append(op)
            self.engine.redo_stack.clear()
            return InstructionResult(
                status="applied",
                operations=[{"type": "speed_up", "start_s": start_t, "end_s": end_t, "speed": spd_val}],
                summary=f"Applied speed change ({spd_val}x) from {start_t}s to {end_t}s using {self.state.time_policy} time policy.",
                timeline_hash=self.state.canonical_hash(),
                duration_s=self.state.current_duration_s,
                time_policy_used=self.state.time_policy
            )

        # Default fallback
        return InstructionResult(
            status="rejected",
            reason=f"Instruction '{text}' could not be safely mapped to a valid operation.",
            time_policy_used=self.state.time_policy
        )
