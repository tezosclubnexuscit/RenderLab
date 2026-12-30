"""Regression tests for curated sync, metadata projection and blueprint selection."""
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import seed_data
from backend.app.api import challenges, progress, submissions
from backend.app.models import database as db
from backend.app.services.llm_service import find_matching_curriculum_challenge


class CurriculumRefreshTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        self.addCleanup(engine.dispose)
        db.Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine)
        with patch.object(seed_data, "SessionLocal", self.sessions):
            seed_data.seed_database()
        app = FastAPI()
        for router in (challenges.router, progress.router, submissions.router):
            app.include_router(router)

        def get_session():
            with self.sessions() as session:
                yield session

        app.dependency_overrides[db.get_db] = get_session
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.statements = []
        event.listen(engine, "before_cursor_execute", lambda conn, cursor, stmt, *args: self.statements.append(stmt))

    def test_projection_and_progress(self):
        rows = self.client.get("/api/challenges").json()
        self.assertEqual(len(rows), 311)
        self.assertLessEqual(len(self.statements), 3)
        self.assertFalse(any("starter_html" in stmt or "code_html" in stmt for stmt in self.statements))
        cid = rows[0]["id"]
        with self.sessions.begin() as session:
            for i, status in enumerate(("passed", "passed", "failed")):
                session.add(db.AttemptModel(id=f"attempt-{i}", challenge_id=cid, status=status))
        result = self.client.get("/api/progress").json()
        self.assertEqual(result["solved_count"], 1)
        self.assertEqual(result["total_attempts"], 3)
        self.assertEqual(result["accuracy_percent"], 66.7)
        self.assertEqual(self.client.get("/api/submissions/attempts?limit=0").status_code, 422)
        self.assertEqual(self.client.get("/api/submissions/attempts?limit=101").status_code, 422)
        self.assertEqual(len(self.client.get("/api/submissions/attempts?limit=1").json()), 1)

    def test_reseed_updates_tests_and_retains_attempts_and_deletions(self):
        cid = "html-033"
        with self.sessions.begin() as session:
            row = session.get(db.ChallengeModel, cid)
            row.test_cases[0].assertion_code = "false"
            row.starter_css = "obsolete"
            session.add(db.AttemptModel(id="history", challenge_id=cid, status="failed"))
        self.assertEqual(self.client.delete("/api/challenges/html-085").status_code, 200)
        with patch.object(seed_data, "SessionLocal", self.sessions):
            seed_data.seed_database()
        with self.sessions() as session:
            row = session.get(db.ChallengeModel, cid)
            self.assertIn(".content.querySelector", row.test_cases[0].assertion_code)
            self.assertNotEqual(row.starter_css, "obsolete")
            self.assertIsNotNone(session.get(db.AttemptModel, "history"))
            self.assertIsNone(session.get(db.ChallengeModel, "html-085"))
            self.assertEqual(len(row.test_cases), 1)

    def test_blueprint_selection_respects_exact_id(self):
        found = find_matching_curriculum_challenge("unrelated", "css", "html-033")
        self.assertEqual(found["id"], "html-033")
        self.assertIsNone(find_matching_curriculum_challenge("anything", "html", "no-such-blueprint"))
        response = self.client.post("/api/challenges/generate", json={"topic": "test", "blueprint_id": "no-such-blueprint"})
        self.assertEqual(response.status_code, 422)
