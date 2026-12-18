"""Credential security regressions (no real provider calls)."""
import asyncio
import json
import os
import tempfile
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet

from backend.app.api import llm
from backend.app.services import llm_service


SECRET = 'test-secret-not-a-real-api-key'
CONFIG = {'provider': 'gemini', 'base_url': '', 'model': 'gemini-2.5-flash',
          'temperature': 0.3, 'api_key': SECRET}


class CredentialTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(llm.router)
        self.client = TestClient(app)

    def test_sqlite_persistence(self):
        environment = patch.dict(os.environ, {"RENDERLAB_LLM_ENCRYPTION_KEY": Fernet.generate_key().decode("ascii")})
        environment.start()
        self.addCleanup(environment.stop)
        with tempfile.TemporaryDirectory() as directory:
            engine = create_engine(f"sqlite:///{Path(directory).as_posix()}/test.db")
            try:
                llm_service.LLMSettingModel.__table__.create(engine)
                sessions = sessionmaker(bind=engine)
                with patch.object(llm_service, "SessionLocal", sessions):
                    for payload, expected in [
                        (CONFIG, SECRET), ({"model": "new"}, SECRET),
                        ({"api_key": None}, SECRET), ({"api_key": "replacement"}, "replacement"),
                        ({"api_key": ""}, ""), (CONFIG, SECRET),
                        ({"base_url": "https://other.example"}, ""),
                        (CONFIG, SECRET), ({"provider": "ollama"}, ""),
                    ]:
                        with self.subTest(fields=list(payload)):
                            saved = self.client.put("/api/config/llm", json=payload)
                            with sessions() as db:
                                self.assertEqual(db.get(llm_service.LLMSettingModel, 1).api_key, expected)
                            for response in (saved, self.client.get("/api/config/llm")):
                                self.assertEqual(response.status_code, 200)
                                self.assertEqual(response.json()["has_api_key"], bool(expected))
                                self.assertNotIn("api_key", response.json())
                                self.assertNotIn(SECRET, response.text)
                                self.assertNotIn("replacement", response.text)
            finally:
                engine.dispose()

    def test_provider_requests(self):
        client = httpx.AsyncClient
        messages = [{"role": "system", "content": "Brief"}, {"role": "user", "content": "Ping"}]
        for provider in ("ollama", "gemini", "openai", "groq", "custom", "anthropic"):
            def handler(request):
                self.assertNotIn(SECRET, str(request.url))
                if provider == "ollama":
                    self.assertEqual(request.url.path, "/api/chat")
                    self.assertNotIn("authorization", request.headers)
                    data = {"message": {"content": "OK"}}
                elif provider == "gemini":
                    body = json.loads(request.content)
                    self.assertEqual(body["systemInstruction"]["parts"][0]["text"], "Brief")
                    self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
                    data = {"candidates": [{"content": {"parts": [{"text": "O"}, {"text": "K"}]}}]}
                elif provider == "anthropic":
                    self.assertEqual(request.headers["x-api-key"], SECRET)
                    data = {"content": [{"type": "text", "text": "OK"}]}
                else:
                    self.assertEqual(request.headers["authorization"], f"Bearer {SECRET}")
                    data = {"choices": [{"message": {"content": "OK"}}]}
                return httpx.Response(200, json=data)

            cfg = {**CONFIG, "provider": provider,
                   "base_url": "https://custom.example" if provider == "custom" else ""}
            with self.subTest(provider=provider), patch.object(
                llm_service.httpx, "AsyncClient", return_value=client(transport=httpx.MockTransport(handler))
            ):
                result = asyncio.run(llm_service.LLMService.chat_completion(messages, cfg, response_json=True))
                self.assertEqual(result, "OK")

    def test_get_and_put_never_return_key(self):
        with patch.object(llm, 'get_current_llm_config', return_value=CONFIG), \
             patch.object(llm, 'update_current_llm_config', return_value=CONFIG) as update:
            for response in (self.client.get('/api/config/llm'),
                             self.client.put('/api/config/llm', json=CONFIG)):
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.json()['has_api_key'])
                self.assertNotIn('api_key', response.json())
                self.assertNotIn(SECRET, response.text)
            self.assertEqual(update.call_args.args[0]['api_key'], SECRET)

    def test_no_key_flag(self):
        with patch.object(llm, 'get_current_llm_config', return_value={**CONFIG, 'api_key': ''}):
            self.assertFalse(self.client.get('/api/config/llm').json()['has_api_key'])

    def test_write_preserves_replaces_and_clears_key(self):
        row = SimpleNamespace(**CONFIG)
        session = MagicMock()
        session.query.return_value.filter.return_value.first.return_value = row
        with patch.object(llm_service, 'SessionLocal', return_value=session):
            for change, expected in [({'model': 'new-model'}, SECRET),
                                     ({'api_key': None}, SECRET),
                                     ({'api_key': 'replacement'}, 'replacement'),
                                     ({'api_key': ''}, ''),
                                     ({'api_key': SECRET}, SECRET),
                                     ({'provider': 'openai'}, ''),
                                     ({'api_key': SECRET}, SECRET),
                                     ({'base_url': 'https://different.example'}, '')]:
                self.assertEqual(llm_service.update_current_llm_config(change)['api_key'], expected)

    def test_test_connection_reuses_key_only_for_same_target(self):
        with patch.object(llm_service, 'get_current_llm_config', return_value=CONFIG), \
             patch.object(llm_service.LLMService, 'chat_completion', new_callable=AsyncMock) as chat:
            chat.return_value = 'OK'
            for payload, expected in [({'model': 'new-model', 'base_url': ''}, SECRET),
                                      ({'provider': 'openai'}, ''),
                                      ({'base_url': 'https://different.example'}, ''),
                                      ({'api_key': ''}, ''),
                                      ({'api_key': 'replacement'}, 'replacement')]:
                result = self.client.post('/api/llm/test-connection', json=payload)
                self.assertTrue(result.json()['success'])
                self.assertEqual(chat.call_args.kwargs['config']['api_key'], expected)

    def test_gemini_uses_header_and_error_url_has_no_key(self):
        requests = []
        def handler(request):
            requests.append(request)
            return httpx.Response(403, json={'error': 'denied'})
        original_client = httpx.AsyncClient
        def mocked_client(**kwargs):
            return original_client(transport=httpx.MockTransport(handler), **kwargs)
        with patch.object(llm_service.httpx, 'AsyncClient', side_effect=mocked_client):
            with self.assertRaises(httpx.HTTPStatusError) as error:
                asyncio.run(llm_service.LLMService.chat_completion(
                    [{'role': 'user', 'content': 'Ping'}], config=CONFIG))
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].headers['x-goog-api-key'], SECRET)
        self.assertEqual(requests[0].url.query, b'')
        self.assertNotIn(SECRET, str(error.exception))

    def test_connection_response_redacts_echoed_credential(self):
        with patch.object(llm_service, 'get_current_llm_config', return_value=CONFIG), \
             patch.object(llm_service.LLMService, 'chat_completion', new_callable=AsyncMock) as chat:
            chat.return_value = SECRET
            self.assertNotIn(SECRET, self.client.post('/api/llm/test-connection', json={}).text)
            chat.side_effect = ValueError('Provider error: ' + SECRET)
            self.assertNotIn(SECRET, self.client.post('/api/llm/test-connection', json={}).text)


if __name__ == '__main__':
    unittest.main()
