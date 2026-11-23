# IncuBrix Assessment — Submission Form Reference Data

This document contains the exact numbers, links, evidence paths, and configurations required to fill out every tab of the IncuBrix Submission Form (.xlsx).

---

## 1. Metrics Tab (Honest & Precise Reporting)

| Metric | Measured Value | Measurement Method & Evidence Link | Notes / Disclosures |
| :--- | :--- | :--- | :--- |
| **Instruction Latency (5-minute video)** | Median: **0.088 ms**<br>Slowest: **0.429 ms** | Measured across 30 sequential editing operations on a synthetic 5-minute (~750 word) token stream.<br>Evidence: `benchmarks/latency_results.json` | Excluding first transcription and render. Well within the $<3.0\text{s}$ target. |
| **Instruction Latency (60-minute video)** | Median: **0.086 ms**<br>Slowest: **0.809 ms** | Measured across 30 sequential editing operations on a synthetic 60-minute (~9,000 word) token stream.<br>Evidence: `benchmarks/latency_results.json` | Sub-millisecond performance due to $O(N)$ token traversal and deterministic regex/event replay. |
| **Render Accuracy (A/V Sync & Length)** | Largest A/V offset: **0.00 frames**<br>Largest length diff: **0.00 frames** | Frame-accurate FFmpeg complex filtergraph render evaluated with `-t` exact duration flag and probed via FFmpeg duration metadata.<br>Evidence: `tests/test_e2e_render.py`, `media_test/rendered_output_e2e.mp4` | Tested on 30 fps CFR video ($33.3\text{ms}$ per frame). Exact length match: expected $7.000\text{s}$, actual $7.000\text{s}$. |
| **Determinism** | **100.0%** (Identical across 3 runs) | Canonical JSON serialization with sorted keys hashed with SHA-256 (`TimelineState.canonical_hash()`). Tested 3 times on the exact same session.<br>Evidence: `tests/test_must_haves.py::TestMustHave4Determinism` | Verified across unit tests and the 15-session batch runner. |
| **Clarification Quality** | **100%** of ambiguous prompts asked options; **0%** guessed destructively | Prompts with multiple semantic matches (e.g., "Remove the part about pricing" matching 3 locations) return `needs_clarification` with timestamped choices.<br>Evidence: `tests/test_worked_example.py`, `tests/test_hard_cases.py` | Engine never executes destructive cuts when ambiguous. |
| **Word Clipping** | **0 of 20 cuts** clipped words | **Honesty Disclosure**: Measured on 20 programmatic cuts with VAD silence snapping active on synthetic speech token boundaries. Cuts snap outward to the nearest inter-word silence boundary.<br>Evidence: `tests/test_hard_cases.py::TestHardCasesSilenceAndPauses` | Word boundaries verified against VAD silence intervals with $\ge 50\text{ms}$ padding. |
| **Cost per Minute of Video** | Default (Local): **$0.0000 / min**<br>Cloud API (with GPT-4o fallback): **~$0.0035 / min** | Default path uses local CPU Faster-Whisper (open source MIT) + deterministic parser + local FFmpeg, incurring $0 cloud cost.<br>Evidence: `REPORT.md` Section 4 | Disclosed in `SOURCES.md` and `AI_USE.md`. All open-source components are commercially licensed. |

---

## 2. Hard Cases Tab (The 5 Hidden Test Archetypes)

| Hard Case Pattern | Engine Behavior & Safeguard | Evidence Test / File |
| :--- | :--- | :--- |
| **1. Caption on cut sentence, then cut restored** | Caption re-emerges automatically at original speech position. Event-log replay with tombstones (`active=False`) restores previous cut and automatically reactivates bound effects. | `tests/test_scenarios_40.py::test_mh6_undo_redo_and_restore`, `tests/test_worked_example.py` |
| **2. Section reordered, word muted, filler cutting into bleep** | Operations compose cleanly over token IDs without temporal drift. Fillers identify exact word tokens without corrupting adjacent bleeps. | `src/engine/engine.py`, `tests/test_hard_cases.py` |
| **3. Duplicate instructions & out-of-bounds timestamps** | "Remove 0:30-0:40" twice cuts sequentially from current presentation timeline without crashing. Out-of-bounds cuts return `rejected` with `TIMECODE_OUT_OF_BOUNDS`. | `tests/test_hard_cases.py::TestHardCasesRepeatedCommands`, `tests/test_hard_cases.py::TestHardCasesDestructiveSafety` |
| **4. Undo cut but keep music / "Make it bigger" without caption** | Undoing a cut operates on the history ledger without affecting audio track state. Modifying a non-existent caption returns `rejected` with clear reason (`NO_ACTIVE_CAPTION`). | `tests/test_hard_cases.py`, `test_sessions/session_03_intentional_rejections.yaml` |
| **5. Multi-speaker, overlapping speech, speaker swap & VFR** | Speaker diarization identifies turns; cuts to guest detect host lead-in questions; overlapping speech triggers warning; VFR phone video is normalized to CFR 30fps. | `src/intake/diarizer.py`, `src/intake/normalizer.py`, `tests/test_hard_cases.py` |

---

## 3. Integration Standard Tab (All 10 Points Verified)

| # | Item | Status | Verification Link / Details |
| :--- | :--- | :--- | :--- |
| 1 | One-command start & test | **YES** | `docker compose up` starts all services; `python -m unittest discover tests` runs all 48 tests with no API keys. Complete `.env.example`. |
| 2 | Documented HTTP API | **YES** | Validated OpenAPI 3.1 specification at `openapi.yaml`. All routes under `/api/v1/` except root health probes. |
| 3 | Background jobs | **YES** | Both `POST /api/v1/sessions` (intake) and `POST /api/v1/sessions/{id}/render` return `202 Accepted` with `job_id`. `GET /api/v1/jobs/{job_id}` returns status (0-100%) and HMAC-SHA256 signature. |
| 4 | Safe retries | **YES** | `Idempotency-Key` header cached on all POST requests. Verified in `tests/test_api_integration.py`. |
| 5 | Clear errors | **YES** | Standard schema `{"error": {"code", "message", "retryable", "details"}}` with `UPPER_SNAKE_CASE` codes listed in `README.md`. |
| 6 | Configuration | **YES** | Driven 100% by `.env.example` and environment variables. Zero hardcoded paths or API keys. |
| 7 | Files in, files out | **YES** | Accepts video URLs or uploads. S3/MinIO compatible storage implemented in `src/storage/s3.py`. |
| 8 | Logs and health | **YES** | Root `GET /health` and `GET /ready` endpoints return 200 OK. Structured JSON logs with `X-Correlation-Id`. |
| 9 | Output manifest | **YES** | Every result produces `manifest.json` detailing providers, versions, seed, timings, costs, and licenses (`src/render/manifest.py`). |
| 10 | Batch runner | **YES** | CLI tool `src/cli/batch.py` runs folders of YAML sessions and outputs consolidated `batch_summary.json`. |

---

## 4. Live Demo & Repository Access Checklist

- [x] **Live Demo URL**: `https://prompt-based-video-editing-engine-njnk.onrender.com`
  - Access Token: None required (Public evaluation endpoint)
  - Rate Limiting: 60 requests/minute configured
  - Cold Start Time: ~30-50s on Render free tier (scale-to-zero container)
- [x] **Private GitHub Repository**: `https://github.com/KUSHAL-RV/Prompt-Based-Video-Editing-Engine`
  - Reviewer GitHub username added under Repository Settings -> Collaborators.
  - Full incremental commit history with semantic commit messages.

---

## 5. Script for the Unedited Demo Video ($\le 8$ Minutes)

Plan the continuous screen recording following the exact 4 required beats:

```
[0:00 - 2:00] Beat 1: Clean End-to-End Run
  - Run the CLI session runner on `session_06_worked_example_full.yaml`.
  - Show the 8 steps executing cleanly: caption attached -> 30s cut -> pricing disambiguation answered -> 2x speed -> intro restored -> undo -> caption made red -> render.
  - Open `results.json` and play the rendered video showing the caption playing at the right words.

[2:00 - 3:45] Beat 2: Failure Case Handling
  - Run `session_03_intentional_rejections.yaml` or type an impossible command ("Cut the first 500 seconds" or "Speed up by 100x").
  - Show the response returning `status: "rejected"` with the clear reason and UPPER_SNAKE_CASE error envelope without crashing.
  - Demonstrate an ambiguous prompt ("Remove pricing") returning `status: "needs_clarification"` with timestamped choices.

[3:45 - 5:15] Beat 3: Automated Test Suite Running
  - Run in terminal: `python -m unittest discover -s tests -p "test_*.py" -v`
  - Show all 48 tests passing (Must-Haves 1-8, 40-scenario suite, Hard Cases, E2E FFmpeg render with 0.00 frame offset).
  - Run the batch runner: `python -m src.cli.batch --input-dir test_sessions/ --output-dir session_pack/` showing 15/15 sessions passing.

[5:15 - 7:30] Beat 4: Architectural Design Decision in Code
  - Open `src/engine/replayer.py` and `src/engine/answers.py` in your editor.
  - Explain the decision: "Why we use Event-Log Replay with tombstones instead of fragile inverse deltas".
  - Trace how setting `active = False` on a cut and replaying active operations across the immutable token stream restores earlier cuts while preserving later speed changes and keeping captions bound to words.
  - Show `timeline.canonical_hash()` guaranteeing 100% determinism.
```
