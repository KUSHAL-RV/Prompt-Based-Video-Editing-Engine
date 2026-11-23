# IncuBrix Prompt-Based Video Editing Engine

A containerised, prompt-driven video editing engine for talking-head content (podcasts, tutorials, interviews) that translates natural language instructions into content-anchored timeline operations and renders frame-accurate video.

## Architecture Overview

```
                      +---------------------------------------+
                      |       HTTP Client / Session Runner    |
                      +---------------------------------------+
                                          |
                     [Idempotency-Key & X-Correlation-Id]
                                          v
+-------------------+       +---------------------------+       +-------------------+
|  Root Probes      |       |  FastAPI Gateway          |       |  S3 / MinIO       |
|  GET /health      | <---> |  /api/v1/sessions         | <---> |  Storage Outputs  |
|  GET /ready       |       |  /api/v1/jobs             |       +-------------------+
+-------------------+       +---------------------------+
                                          |
                      +-------------------+-------------------+
                      |                                       |
                      v                                       v
         +-------------------------+             +-------------------------+
         | Video Intake Worker     |             | Deterministic Timeline  |
         | - VFR to CFR Normalizer |             | - Event-Log Replayer    |
         | - Word Timestamps (STT) |             | - Content-Anchoring     |
         | - VAD Silence Detection |             | - SHA256 Timeline Hash  |
         +-------------------------+             +-------------------------+
                                                              |
                                                              v
                                                 +-------------------------+
                                                 | FFmpeg Render Pipeline  |
                                                 | - <= 1 Frame A/V Sync   |
                                                 | - Audio Ducking Filter  |
                                                 | - OpenTimelineIO Export |
                                                 +-------------------------+
```

## Setup in Under 10 Commands

```bash
# 1. Clone repository
git clone https://github.com/incubrix/editor-engine.git && cd editor-engine

# 2. Copy environment configuration
cp .env.example .env

# 3. Build & start all services (API, MinIO, Redis)
docker compose up -d

# 4. Run full test suite (Unit, Integration, 40+ Scenarios, with no API keys)
python -m unittest discover tests

# 5. Run scripted session with the session runner
python -m src.cli.runner tests/session_worked_example.yaml --output-dir results/run1
```

## Error Codes Catalog

All errors returned by the API conform to the standardized error envelope:
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description.",
    "retryable": false,
    "details": {}
  }
}
```

| Error Code | HTTP Status | Retryable | Description |
| :--- | :--- | :--- | :--- |
| `VIDEO_HAS_NO_AUDIO` | 422 | False | Uploaded video has no audio track or silent stream. |
| `TIMECODE_OUT_OF_BOUNDS` | 400 | False | Timestamp referenced exceeds current or original duration. |
| `SPEED_EXCEEDS_LIMIT` | 400 | False | Requested speed factor exceeds the allowable maximum (5.0x). |
| `AMBIGUOUS_INSTRUCTION` | 400 | False | Instruction refers to an entity mentioned multiple times without specifying which one. |
| `CANNOT_CUT_WHOLE_VIDEO` | 400 | False | Cut operation would reduce video duration to zero. |
| `NO_ACTIVE_CAPTION` | 404 | False | Attempted to modify or recolor a caption when none exists. |
| `SESSION_NOT_FOUND` | 404 | False | Session ID does not exist. |
| `JOB_NOT_FOUND` | 404 | False | Background Job ID does not exist. |

## Running the Batch Runner

```bash
python -m src.cli.batch --input-dir test_sessions/ --output-dir batch_results/
```

