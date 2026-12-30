import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app


class RequestOriginTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_cross_origin_browser_mutations_are_rejected_before_routing(self):
        for method, path in (
            ("DELETE", "/api/challenges/example"),
            ("PUT", "/api/config/llm"),
            ("POST", "/api/llm/pull-model"),
            ("POST", "/api/llm/start-ollama"),
        ):
            with self.subTest(path=path):
                response = self.client.request(method, path, headers={"Origin": "null"})
                self.assertEqual(response.status_code, 403)

    def test_browser_metadata_requires_trusted_source(self):
        response = self.client.post("/api/llm/pull-model", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(response.status_code, 403)

    def test_cors_allows_only_expected_browser_requests(self):
        headers = {
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-RenderLab-Token",
        }
        response = self.client.options("/api/llm/start-ollama", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("access-control-allow-credentials", response.headers)

        headers["Origin"] = "https://example.test"
        self.assertEqual(self.client.options("/api/llm/start-ollama", headers=headers).status_code, 400)

    def test_host_action_requires_header_and_accepts_local_referer(self):
        headers = {"Referer": "http://localhost:5173/workspace"}
        self.assertEqual(self.client.post("/api/llm/start-ollama", headers=headers).status_code, 403)
        headers["X-RenderLab-Token"] = "local-action"
        with (
            patch("backend.app.api.llm.LLMService.list_local_models", return_value={"online": False}),
            patch("backend.app.api.llm.subprocess.Popen") as start,
        ):
            response = self.client.post("/api/llm/start-ollama", headers=headers)
        self.assertEqual(response.status_code, 200)
        start.assert_called_once()
