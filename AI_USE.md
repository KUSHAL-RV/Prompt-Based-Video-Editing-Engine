# AI Usage Disclosure

## Tools Used

### Antigravity (Google DeepMind)
- **Purpose**: Code generation, architecture design, test writing, documentation authoring.
- **Model**: Claude Opus 4.6 (Thinking), Gemini 3.8 Flash.
- **Usage**: Used throughout development for scaffolding modules, writing test cases, generating boilerplate (FastAPI endpoints, Pydantic models, FFmpeg filtergraph builders), and drafting documentation.

## What AI Generated vs. What I Authored

| Component | AI Contribution | Human Review |
| :--- | :--- | :--- |
| Architecture & design decisions | AI proposed initial structure; human refined event-log replay approach, VFR normalization, and semantic search strategy | Reviewed and iterated on all architectural choices |
| Core engine (`state.py`, `engine.py`, `replayer.py`) | AI generated initial implementations | Debugged, tested, and verified content-anchoring logic |
| Answer engine (`answers.py`) | AI scaffolded pattern matching and three-way dispatch | Extended with edge case handling and time policy |
| API server (`main.py`) | AI generated FastAPI boilerplate | Added middleware, error envelopes, structured logging |
| Test suite (40+ scenarios) | AI generated test structure | Verified assertions and added edge cases |
| FFmpeg renderer | AI generated filtergraph builder | Reviewed filter chain correctness |
| Documentation | AI drafted all markdown files | Reviewed for accuracy and completeness |

## Verification of AI-Generated Code

All AI-generated code was:
1. Read and understood before inclusion.
2. Tested via the automated test suite (40+ scenarios).
3. Verified for determinism (3-run hash comparison).
4. Checked for correctness of content-anchoring logic via manual trace.

## AI Was NOT Used For

- No AI was used to bypass any security controls or authentication.
- No AI was used to generate test data that would game evaluation metrics.
- No proprietary or copyrighted code was used as training input.
