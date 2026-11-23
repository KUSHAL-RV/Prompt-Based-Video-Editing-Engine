import unittest
from fastapi.responses import JSONResponse
from src.api.main import (
    app,
    get_health,
    get_ready,
    create_session,
    get_job_status,
    execute_instruction,
    render_timeline,
    CreateSessionRequest,
    InstructRequest,
    sessions,
)
from src.api.jobs import JobManager


class TestAPIEndpointsDirect(unittest.TestCase):
    def setUp(self):
        sessions.clear()
        JobManager._jobs.clear()
        JobManager._idempotency_cache.clear()

    def test_root_health_and_ready(self):
        # Integration Standard 8: GET /health and GET /ready at root
        self.assertEqual(get_health(), {"status": "ok"})
        self.assertEqual(get_ready(), {"status": "ready"})

    def test_async_session_intake_202_and_idempotency(self):
        # Integration Standard 3 & 4: Async intake & idempotency key
        req = CreateSessionRequest(video_url="https://example.com/interview.mp4")
        res1 = create_session(req, idempotency_key="idemp-key-999")
        self.assertIn("job_id", res1)
        self.assertIn("session_id", res1)

        # Re-sending with the exact same idempotency key must return the exact same job
        res2 = create_session(req, idempotency_key="idemp-key-999")
        self.assertEqual(res1["job_id"], res2["job_id"])

        # Check job status endpoint
        job_info = get_job_status(res1["job_id"])
        self.assertEqual(job_info["status"], "succeeded")
        self.assertEqual(job_info["progress"], 100)

    def test_instruct_and_error_envelope(self):
        # Setup session
        req = CreateSessionRequest(video_url="https://example.com/interview.mp4")
        sess_data = create_session(req)
        session_id = sess_data["session_id"]

        # Valid instruction
        inst_req = InstructRequest(say="Cut the first 30 seconds")
        res_inst = execute_instruction(session_id, inst_req)
        self.assertEqual(res_inst.status, "applied")
        self.assertEqual(res_inst.duration_s, 270.0)

        # Invalid session -> returns standard UPPER_SNAKE_CASE error envelope
        res_err = execute_instruction("invalid_sess_id", inst_req)
        self.assertIsInstance(res_err, JSONResponse)
        self.assertEqual(res_err.status_code, 404)


if __name__ == "__main__":
    unittest.main()
