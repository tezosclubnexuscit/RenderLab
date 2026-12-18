"""Regression coverage for request limits and validation response redaction."""
import unittest

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.main import app
from backend.app.schemas.challenge import (
    AIHintRequest,
    ChallengeCreate,
    LLMConfigResponse,
    LLMConfigSchema,
    SubmissionRequest,
)


class RequestLimitTests(unittest.TestCase):
    def test_oversized_requests_return_422_without_echoing_input(self):
        marker = "synthetic-input-marker"
        cases = [
            ("POST", "/api/submissions", {"challenge_id": "demo", "code_html": marker * 20_000}),
            ("POST", "/api/llm/hint", {"challenge_id": "demo", "user_question": marker * 500}),
            ("POST", "/api/challenges/generate", {"custom_prompt": marker * 500}),
            ("PUT", "/api/config/llm", {"api_key": marker * 300}),
            ("POST", "/api/llm/test-connection", {"api_key": marker * 300}),
        ]
        client = TestClient(app)
        self.addCleanup(client.close)
        for method, path, data in cases:
            with self.subTest(path=path):
                response = client.request(method, path, json=data)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"][0]["type"], "string_too_long")
                self.assertNotIn(marker, response.text)

    def test_submission_limits_count_and_nested_fields(self):
        result = {"test_id": "test", "description": "Example", "passed": True}
        self.assertEqual(len(SubmissionRequest(challenge_id="demo", results_override=[result] * 100)
                             .results_override), 100)
        for results in ([result] * 101, [{**result, "message": "x" * 8_193}]):
            with self.subTest(count=len(results)), self.assertRaises(ValidationError):
                SubmissionRequest(challenge_id="demo", results_override=results)

    def test_challenge_test_list_and_nested_content_are_bounded(self):
        challenge = {"id": "demo", "title": "Demo", "description": "Demo", "starter_code": {}}
        test = {"test_id": "demo-test", "description": "Example"}
        self.assertEqual(len(ChallengeCreate(**challenge, tests=[test]).tests), 1)
        for tests in ([test] * 101, [{**test, "assertion_code": "x" * 8_193}]):
            with self.subTest(count=len(tests)), self.assertRaises(ValidationError):
                ChallengeCreate(**challenge, tests=tests)

    def test_hint_limits_cover_code_and_failed_test_descriptions(self):
        self.assertEqual(len(AIHintRequest(challenge_id="demo", code_js="x" * 32_000).code_js), 32_000)
        for fields in (
            {"code_js": "x" * 32_001},
            {"failed_tests": ["x"] * 101},
            {"failed_tests": ["x" * 2_049]},
        ):
            with self.subTest(fields=list(fields)), self.assertRaises(ValidationError):
                AIHintRequest(challenge_id="demo", **fields)

    def test_llm_key_update_semantics_and_legacy_responses(self):
        for payload in ({}, {"api_key": None}, {"api_key": ""}):
            self.assertEqual(LLMConfigSchema(**payload).model_dump(exclude_unset=True), payload)
        self.assertEqual(len(LLMConfigResponse(base_url="x" * 2_049).base_url), 2_049)
