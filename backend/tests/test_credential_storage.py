"""At-rest credential regression tests backed by disposable SQLite files."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.models import credential_storage, database
from backend.app.services import llm_service


class CredentialStorageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.db"
        self.engine = create_engine(f"sqlite:///{self.path.as_posix()}", hide_parameters=True)
        self.addCleanup(self.engine.dispose)
        self.enterContext(patch.object(database, "engine", self.engine))
        self.sessions = sessionmaker(bind=self.engine)
        self.enterContext(patch.object(llm_service, "SessionLocal", self.sessions))
        self.enterContext(patch.dict(os.environ))
        os.environ.pop(credential_storage.KEY_ENV, None)
        self.key = Fernet.generate_key().decode("ascii")
        database.init_db()

    def insert_legacy(self, value):
        with self.engine.begin() as connection:
            connection.execute(text("INSERT INTO llm_settings (id, api_key) VALUES (1, :key)"), {"key": value})

    def raw_credential(self):
        with self.engine.connect() as connection:
            return connection.execute(text("SELECT api_key FROM llm_settings WHERE id = 1")).scalar_one_or_none()

    def test_startup_migrates_legacy_storage_and_is_idempotent(self):
        secret = "legacy-test-value"
        self.insert_legacy(secret)
        self.assertIn(secret.encode(), self.path.read_bytes())
        os.environ[credential_storage.KEY_ENV] = self.key
        database.init_db()
        encrypted = self.raw_credential()
        self.assertTrue(encrypted.startswith(credential_storage.ENCRYPTED_PREFIX))
        self.assertNotIn(secret.encode(), self.path.read_bytes())
        self.assertEqual(llm_service.get_current_llm_config()["api_key"], secret)
        database.init_db()
        self.assertEqual(self.raw_credential(), encrypted)

    def test_api_rotation_and_removal_never_store_plaintext(self):
        os.environ[credential_storage.KEY_ENV] = self.key
        client = TestClient(app)
        self.addCleanup(client.close)
        for secret in ("first-fixture-credential", "second-fixture-credential"):
            response = client.put("/api/config/llm", json={"api_key": secret})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["has_api_key"])
            self.assertNotIn(secret, response.text)
            self.assertTrue(self.raw_credential().startswith(credential_storage.ENCRYPTED_PREFIX))
            self.assertNotIn(secret.encode(), self.path.read_bytes())
            self.assertEqual(llm_service.get_current_llm_config()["api_key"], secret)
        self.assertFalse(client.put("/api/config/llm", json={"api_key": ""}).json()["has_api_key"])
        self.assertEqual(self.raw_credential(), "")

    def test_missing_encryption_key_blocks_credential_save_without_breaking_keyless_settings(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        self.assertEqual(client.put("/api/config/llm", json={"model": "local-test"}).status_code, 200)
        response = client.put("/api/config/llm", json={"api_key": "fixture-secret"})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("fixture-secret", response.text)
        self.assertEqual(self.raw_credential(), "")

    def test_invalid_keys_fail_without_changing_old_data(self):
        self.insert_legacy("legacy-fixture")
        for key in (None, "invalid-fernet-key"):
            if key is not None:
                os.environ[credential_storage.KEY_ENV] = key
            with self.subTest(configured=key is not None), self.assertRaises(credential_storage.CredentialStorageError):
                database.init_db()
            self.assertEqual(self.raw_credential(), "legacy-fixture")
        os.environ[credential_storage.KEY_ENV] = self.key
        database.init_db()
        ciphertext = self.raw_credential()
        os.environ[credential_storage.KEY_ENV] = Fernet.generate_key().decode("ascii")
        with self.assertRaises(credential_storage.CredentialStorageError):
            database.init_db()
        self.assertEqual(self.raw_credential(), ciphertext)

    def test_saved_encrypted_key_is_used_for_matching_connection_test(self):
        os.environ[credential_storage.KEY_ENV] = self.key
        secret = "connection-test-fixture"
        llm_service.update_current_llm_config({
            "provider": "gemini", "base_url": "", "model": "gemini-2.5-flash", "api_key": secret,
        })
        make_client = httpx.AsyncClient

        def provider(request):
            self.assertEqual(request.headers["x-goog-api-key"], secret)
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "OK"}]}}]})

        client = TestClient(app)
        self.addCleanup(client.close)
        with patch.object(
            llm_service.httpx, "AsyncClient",
            side_effect=lambda **kwargs: make_client(transport=httpx.MockTransport(provider), **kwargs),
        ):
            response = client.post("/api/llm/test-connection", json={"provider": "gemini", "base_url": ""})
        self.assertTrue(response.json()["success"])
        self.assertNotIn(secret, response.text)

    def test_migration_truncates_legacy_wal_with_no_readers(self):
        with self.engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA journal_mode = WAL").close()
        secret = b"legacy-wal-test-value"
        self.insert_legacy(secret.decode("ascii"))
        wal = self.path.with_name(self.path.name + "-wal")
        self.assertIn(secret, wal.read_bytes())
        os.environ[credential_storage.KEY_ENV] = self.key
        database.init_db()
        self.assertNotIn(secret, self.path.read_bytes())
        self.assertEqual(wal.stat().st_size if wal.exists() else 0, 0)
