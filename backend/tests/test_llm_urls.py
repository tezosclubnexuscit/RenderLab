"""Destination policy tests with synthetic DNS and mocked HTTP requests."""
import asyncio
import socket
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api import llm
from backend.app.services.llm_service import LLMService
from backend.app.services.llm_urls import LLMEndpointError, gemini_model_segment, validate_llm_base_url


class LLMURLTests(unittest.TestCase):
    def test_invalid_config_returns_422_before_commit(self):
        app = FastAPI()
        app.include_router(llm.router)
        session = MagicMock()
        session.query.return_value.filter.return_value.first.return_value = SimpleNamespace(
            provider="ollama", base_url="http://localhost:11434", model="demo", api_key="",
        )
        with TestClient(app) as client, patch(
            "backend.app.services.llm_service.SessionLocal", return_value=session,
        ):
            response = client.put("/api/config/llm", json={"base_url": "http://10.0.0.1"})
        self.assertEqual(response.status_code, 422)
        session.commit.assert_not_called()

    def test_rejects_unsupported_urls_and_destinations(self):
        cases = [
            ("ollama", "ftp://127.0.0.1"),
            ("ollama", "http://user:password@127.0.0.1"),
            ("ollama", "http://10.0.0.1"),
            ("ollama", "http://127.0.0.1?format=json"),
            ("openai", "http://8.8.8.8"),
            ("openai", "https://127.0.0.1"),
            ("groq", "https://[::ffff:127.0.0.1]"),
            ("custom", "https://169.254.1.1"),
            ("custom", "https://[fe80::1]"),
            ("custom", "https://224.0.0.1"),
            ("custom", "https://0.0.0.0"),
        ]
        for provider, url in cases:
            with self.subTest(provider=provider), self.assertRaises(LLMEndpointError):
                validate_llm_base_url(url, provider)

    def test_mixed_dns_answers_fail_closed(self):
        records = [
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", (address, 443))
            for address in ("8.8.8.8", "10.0.0.2")
        ]
        with patch("backend.app.services.llm_urls.socket.getaddrinfo", return_value=records):
            with self.assertRaises(LLMEndpointError):
                validate_llm_base_url("https://gateway.example", "openai")

    def test_cloud_connection_pins_dns_and_does_not_follow_redirects(self):
        real_client = httpx.AsyncClient
        requests = []

        def handler(request):
            requests.append(request)
            self.assertEqual(str(request.url), "https://8.8.8.8:8443/v1/chat/completions")
            self.assertEqual(request.headers["host"], "gateway.example:8443")
            self.assertEqual(request.extensions["sni_hostname"], "gateway.example")
            return httpx.Response(302, headers={"Location": "https://other.example"})

        records = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("8.8.8.8", 8443))]
        with patch("backend.app.services.llm_urls.socket.getaddrinfo", return_value=records) as dns, patch(
            "backend.app.services.llm_service.httpx.AsyncClient",
            side_effect=lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
        ) as client:
            # SEC-06 translates the upstream status error into a safe ValueError.
            with self.assertRaisesRegex((httpx.HTTPStatusError, ValueError), r"\b302\b"):
                asyncio.run(LLMService.chat_completion(
                    [{"role": "user", "content": "Ping"}],
                    {"provider": "openai", "base_url": "https://gateway.example:8443/v1"},
                ))
        dns.assert_called_once()
        self.assertEqual(len(requests), 1)
        self.assertFalse(client.call_args.kwargs["follow_redirects"])
        self.assertFalse(client.call_args.kwargs["trust_env"])

    def test_loopback_ollama_tags_and_pull(self):
        real_client = httpx.AsyncClient
        requests = []

        def handler(request):
            requests.append(request)
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "demo", "size": 0}]})
            return httpx.Response(200, text='{"status":"success"}\n')

        async def check():
            base = "http://[::1]:11434"
            self.assertTrue((await LLMService.list_local_models(base))["online"])
            self.assertIn("success", "".join([part async for part in LLMService.pull_model_stream("demo", base)]))
            self.assertFalse((await LLMService.list_local_models("http://10.0.0.1"))["online"])
            self.assertIn("error", "".join([
                part async for part in LLMService.pull_model_stream("demo", "http://10.0.0.1")
            ]))

        with patch("backend.app.services.llm_service.httpx.AsyncClient",
                   side_effect=lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs)):
            asyncio.run(check())
        self.assertEqual([request.url.path for request in requests], ["/api/tags", "/api/pull"])
        self.assertTrue(all(request.url.host == "::1" for request in requests))

    def test_gemini_accepts_one_model_segment(self):
        self.assertEqual(gemini_model_segment("models/gemini-2.5-flash"), "gemini-2.5-flash")
        for model in ("gemini trial", "name?query", "name#other", "name%20", "name/other", "name..other"):
            with self.subTest(model=model), self.assertRaises(LLMEndpointError):
                gemini_model_segment(model)
