import json
import statistics
import time
from typing import List
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine


def generate_synthetic_timeline(duration_minutes: int, words_per_minute: int = 150) -> TimelineState:
    """Generates a realistic token stream for talking-head video benchmarking."""
    total_duration_s = float(duration_minutes * 60)
    total_words = duration_minutes * words_per_minute
    
    tokens: List[Token] = []
    interval = total_duration_s / total_words
    
    words_vocab = [
        "welcome", "to", "the", "channel", "today", "we", "discuss", "pricing",
        "features", "speed", "quality", "performance", "interview", "podcast",
        "tutorial", "video", "editing", "engine", "summary", "cost"
    ]
    
    for i in range(total_words):
        w_start = round(i * interval + 0.05, 3)
        w_end = round(w_start + (interval * 0.7), 3)
        word_text = words_vocab[i % len(words_vocab)]
        speaker = "spk_0" if (i // 50) % 2 == 0 else "spk_1"
        is_filler = (i % 37 == 0)
        
        tokens.append(Token(
            id=f"w_{i:06d}",
            word=word_text,
            orig_start=w_start,
            orig_end=w_end,
            speaker=speaker,
            confidence=0.95,
            is_filler=is_filler
        ))
        
    state = TimelineState(
        source_file_hash=f"bench_hash_{duration_minutes}m",
        original_duration_s=total_duration_s,
        current_duration_s=total_duration_s,
        tokens=tokens,
        segments=[Segment(id="seg_0", source_start=0.0, source_end=total_duration_s, speed=1.0)],
        time_policy="current"
    )
    return state


def run_latency_benchmark(duration_minutes: int, num_iterations: int = 25) -> dict:
    """Measures median, slowest, fastest, and p95 latency across a sequence of operations."""
    state = generate_synthetic_timeline(duration_minutes)
    engine = AnswerEngine(state)
    
    test_commands = [
        "Add a caption 'Welcome!' when I say welcome to the channel",
        "Cut the first 30 seconds",
        "Speed up from 1:00 to 1:30 by 2x",
        "Actually, put the intro back",
        "Undo",
        "Make that caption red",
        "Cut the first 15 seconds",
        "Speed up from 2:00 to 2:30 by 1.5x",
        "Undo"
    ]
    
    latencies_ms = []
    
    for i in range(num_iterations):
        cmd = test_commands[i % len(test_commands)]
        t0 = time.perf_counter()
        res = engine.process_instruction(cmd)
        t_elapsed = (time.perf_counter() - t0) * 1000.0  # ms
        latencies_ms.append(t_elapsed)
        
    median_ms = statistics.median(latencies_ms)
    slowest_ms = max(latencies_ms)
    fastest_ms = min(latencies_ms)
    p95_ms = statistics.quantiles(latencies_ms, n=20)[18] if len(latencies_ms) >= 20 else slowest_ms
    
    return {
        "duration_minutes": duration_minutes,
        "token_count": len(state.tokens),
        "iterations": num_iterations,
        "median_ms": round(median_ms, 3),
        "slowest_ms": round(slowest_ms, 3),
        "fastest_ms": round(fastest_ms, 3),
        "p95_ms": round(p95_ms, 3),
        "meets_outstanding_target": (slowest_ms < 3000.0)  # brief requires < 3s (3000ms)
    }


def main():
    print("=" * 60)
    print("IncuBrix Engine Latency Benchmarking (Outstanding Rubric)")
    print("=" * 60)
    
    # 1. 5-minute video benchmark (~750 words)
    print("Running 5-minute video benchmark (750 words)...")
    res_5m = run_latency_benchmark(5, num_iterations=30)
    print(f"  5-Min: Median = {res_5m['median_ms']} ms | Slowest = {res_5m['slowest_ms']} ms | <3s: {res_5m['meets_outstanding_target']}")
    
    # 2. 60-minute video benchmark (~9,000 words)
    print("Running 60-minute video benchmark (9,000 words)...")
    res_60m = run_latency_benchmark(60, num_iterations=30)
    print(f"  60-Min: Median = {res_60m['median_ms']} ms | Slowest = {res_60m['slowest_ms']} ms | <3s: {res_60m['meets_outstanding_target']}")
    
    benchmarks_summary = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hardware": "Windows x86_64, Python 3.12",
        "benchmark_5m": res_5m,
        "benchmark_60m": res_60m
    }
    
    with open("benchmarks/latency_results.json", "w", encoding="utf-8") as f:
        json.dump(benchmarks_summary, f, indent=2)
    print("\nSaved benchmark results to benchmarks/latency_results.json")


if __name__ == "__main__":
    main()
