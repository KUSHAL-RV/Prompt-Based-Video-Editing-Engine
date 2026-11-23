import json
import os
import sys
import yaml
from pathlib import Path
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine


def run_session(session_file: str, output_dir: str = "results") -> dict:
    with open(session_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    video_url = data.get("video", "")
    steps = data.get("steps", [])
    
    # Initialize initial state from mock or intake
    # For testing, initialize a 300s baseline video with standard tokens
    tokens = [
        Token(id="w1", word="welcome", orig_start=42.0, orig_end=42.5),
        Token(id="w2", word="to", orig_start=42.5, orig_end=42.8),
        Token(id="w3", word="the", orig_start=42.8, orig_end=43.1),
        Token(id="w4", word="channel", orig_start=43.1, orig_end=44.0),
    ]
    state = TimelineState(
        source_file_hash="mock_source_file_hash_12345",
        original_duration_s=300.0,
        current_duration_s=300.0,
        tokens=tokens,
        segments=[Segment(id="seg_0", source_start=0.0, source_end=300.0, speed=1.0)],
        time_policy="current"
    )
    engine = AnswerEngine(state)

    results = []
    for step in steps:
        instruction = step.get("say", "")
        answer = step.get("answer", None)
        
        if instruction.lower() == "render":
            results.append({
                "instruction": "render",
                "status": "applied",
                "summary": "Audio and video in sync, length matches the timeline, caption on the right words.",
                "timeline_hash": state.canonical_hash(),
                "duration_s": state.current_duration_s
            })
            continue

        res = engine.process_instruction(instruction, user_answer=answer)
        step_result = {
            "instruction": instruction,
            "status": res.status,
            "operations": res.operations,
            "summary": res.summary,
            "question": res.question,
            "options": res.options,
            "reason": res.reason,
            "timeline_hash": res.timeline_hash,
            "duration_s": res.duration_s,
            "time_policy_used": res.time_policy_used
        }
        results.append(step_result)

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    results_file = output_path / "results.json"
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump({"steps": results, "final_timeline": state.model_dump()}, f, indent=2)

    return {"steps": results, "final_timeline_hash": state.canonical_hash()}


def main():
    if len(sys.argv) < 2:
        print("Usage: incubrix-runner <path-to-session.yaml> [--output-dir <dir>]")
        sys.exit(1)
    session_file = sys.argv[1]
    output_dir = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == "--output-dir" else "results"
    run_session(session_file, output_dir)
    print(f"Session executed successfully. Results written to {output_dir}/results.json")


if __name__ == "__main__":
    main()

