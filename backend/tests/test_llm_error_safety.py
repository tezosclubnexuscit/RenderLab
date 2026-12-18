"""Regression checks for SEC-06 using synthetic provider errors."""
import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api import challenges
from backend.app.services import llm_service
from backend.app.services.challenge_validator import ChallengeValidator


MARKER = "synthetic-private-value"
MESSAGES = [{"role": "user", "content": "Ping"}]


class LLMErrorSafetyTests(unittest.TestCase):
    def test_solution_fields_receive_the_existing_keyword_check(self):
        for field in ("html", "css", "javascript"):
            with self.subTest(field=field):
                valid, errors, _ = ChallengeValidator.validate_challenge_payload({
                    "mode": "build_component",
                    "starter_code": {"html": "<p>Hello</p>"},
                    "solution_code": {field: "/* process.env */"},
                })
                self.assertFalse(valid)
                self.assertTrue(any("Forbidden security-sensitive pattern" in error for error in errors))

    def test_custom_test_type_survives_normalization(self):
        valid, errors, result = ChallengeValidator.validate_challenge_payload({
            "starter_code": {"html": "<p>Hello</p>"},
            "tests": [{"test_type": " CUSTOM ", "assertion_code": "Boolean(document.body)"}],
        })
        self.assertTrue(valid, errors)
        self.assertEqual(result["tests"][0]["test_type"], "custom")

    def test_every_provider_hides_raw_http_errors_and_request_details(self):
        client = httpx.AsyncClient
        for provider in ("ollama", "gemini", "openai", "groq", "custom", "anthropic"):
            config = {"provider": provider, "api_key": MARKER}
            if provider == "gemini":
                config["model"] = "gemini-2.5-flash"
            if provider == "custom":
                config["base_url"] = "http://127.0.0.1:1234"
            for failure in ("status", "transport", "malformed"):
                def upstream(request):
                    if failure == "transport":
                        raise httpx.ConnectError(MARKER, request=request)
                    if failure == "status":
                        return httpx.Response(403, json={"error": MARKER}, headers={"x-test": MARKER})
                    return httpx.Response(200, text=MARKER)

                with self.subTest(provider=provider, failure=failure), patch.object(
                    llm_service.httpx, "AsyncClient",
                    side_effect=lambda **kwargs: client(transport=httpx.MockTransport(upstream), **kwargs),
                ):
                    with self.assertRaises(llm_service.LLMServiceError) as error:
                        asyncio.run(llm_service.LLMService.chat_completion(MESSAGES, config=config))
                    self.assertNotIn(MARKER, str(error.exception))
                    self.assertIsNone(error.exception.__context__)
                    if failure == "status":
                        self.assertIn("HTTP 403", str(error.exception))

    def test_ollama_model_errors_are_safe_for_json_and_streaming_endpoints(self):
        client = httpx.AsyncClient

        def upstream(request):
            if request.url.path == "/api/tags":
                raise httpx.ConnectError(MARKER, request=request)
            return httpx.Response(200, text=f'{{"error":"{MARKER}"}}\n')

        async def fetch_errors():
            listing = await llm_service.LLMService.list_local_models()
            pull = "".join([part async for part in llm_service.LLMService.pull_model_stream("demo")])
            return listing, pull

        with patch.object(llm_service.httpx, "AsyncClient",
                          side_effect=lambda **kwargs: client(transport=httpx.MockTransport(upstream), **kwargs)):
            listing, pull = asyncio.run(fetch_errors())
        self.assertFalse(listing["online"])
        self.assertNotIn(MARKER, listing["error"])
        self.assertIn("could not download", pull)
        self.assertNotIn(MARKER, pull)

    def test_generation_never_returns_raw_output_or_raised_details(self):
        app = FastAPI()
        app.include_router(challenges.router)
        db = MagicMock()
        app.dependency_overrides[challenges.get_db] = lambda: db
        with TestClient(app) as client:
            with patch.object(llm_service.LLMService, "generate_challenge_prompt",
                              new=AsyncMock(side_effect=ValueError(MARKER))):
                response = client.post("/api/challenges/generate", json={})
                self.assertEqual(response.status_code, 500)
                self.assertNotIn(MARKER, response.text)
            with patch.object(llm_service.LLMService, "generate_challenge_prompt",
                              new=AsyncMock(return_value=MARKER)), patch.object(
                challenges, "find_matching_curriculum_challenge", return_value=None,
            ), patch.object(llm_service.LLMService, "generate_fallback_challenge", return_value=None):
                response = client.post("/api/challenges/generate", json={})
                self.assertEqual(response.status_code, 422)
                self.assertNotIn("raw", response.json()["detail"])
                self.assertNotIn(MARKER, response.text)
