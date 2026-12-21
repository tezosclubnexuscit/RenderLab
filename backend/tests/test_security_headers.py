import unittest

from fastapi.testclient import TestClient

from backend.app.main import app


class SecurityHeadersTests(unittest.TestCase):
    def test_headers_on_api_success_errors_and_preflights(self):
        client = TestClient(app)
        responses = (
            client.get("/api/health"),
            client.get("/missing"),
            client.options(
                "/api/health",
                headers={
                    "Origin": "http://localhost:5173",
                    "Access-Control-Request-Method": "GET",
                },
            ),
        )
        self.assertEqual([response.status_code for response in responses], [200, 404, 200])
        for response in responses:
            self.assertEqual(response.headers["x-content-type-options"], "nosniff")
            self.assertEqual(response.headers["referrer-policy"], "no-referrer")
            self.assertEqual(response.headers["x-frame-options"], "DENY")
