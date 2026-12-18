"""BE-03 submission API regressions using a disposable SQLite database."""
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api import submissions
from backend.app.models import database as db


def result(test_id, passed=True):
    return {"test_id": test_id, "description": "client label", "passed": passed}


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        self.addCleanup(engine.dispose)
        db.Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine)
        with self.sessions.begin() as session:
            for name, ids in [("normal", ["a", "b"]), ("empty", []), ("duplicate", ["a", "a"])]:
                session.add(db.ChallengeModel(
                    id=name, title=name, description=name,
                    test_cases=[
                        db.TestCaseModel(test_id=key, description=key.upper(), order_index=i)
                        for i, key in enumerate(ids)
                    ],
                ))

        def get_session():
            with self.sessions() as session:
                yield session

        app = FastAPI()
        app.include_router(submissions.router)
        app.dependency_overrides[db.get_db] = get_session
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def submit(self, challenge_id="normal", **fields):
        return self.client.post("/api/submissions", json={"challenge_id": challenge_id, **fields})

    def test_invalid_coverage_never_persists(self):
        for ids in [[], ["x"], ["a"], ["a", "x"], ["a", "a"], ["a", "b", "a"], ["a", "b", "x"]]:
            with self.subTest(ids=ids):
                response = self.submit(results_override=[result(key) for key in ids])
                self.assertEqual(response.status_code, 422)
                with self.sessions() as session:
                    self.assertEqual(session.query(db.AttemptModel).count(), 0)
                    self.assertEqual(session.query(db.AttemptResultModel).count(), 0)

    def test_complete_reordered_results_use_challenge_metadata(self):
        response = self.submit(results_override=[result("b"), result("a")])
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "passed")
        self.assertEqual([r["description"] for r in data["results"]], ["A", "B"])
        with self.sessions() as session:
            attempt = session.query(db.AttemptModel).one()
            self.assertEqual((attempt.status, attempt.passed_count, attempt.total_count), ("passed", 2, 2))
            rows = session.query(db.AttemptResultModel).all()
            self.assertCountEqual([(r.test_id, r.description) for r in rows], [("a", "A"), ("b", "B")])

    def test_one_failure_fails_challenge(self):
        data = self.submit(results_override=[result("a"), result("b", False)]).json()
        self.assertEqual((data["status"], data["passed_count"], data["total_count"]), ("failed", 1, 2))

    def test_missing_sandbox_cannot_pass(self):
        for fields in ({}, {"results_override": None}):
            data = self.submit(**fields).json()
            self.assertEqual((data["status"], data["passed_count"], data["total_count"]), ("failed", 0, 2))

    def test_no_tests_cannot_pass(self):
        self.assertEqual(self.submit("empty", results_override=[]).json()["status"], "failed")
        self.assertEqual(self.submit("empty", results_override=[result("x")]).status_code, 422)

    def test_ambiguous_challenge_cannot_pass(self):
        response = self.submit("duplicate", results_override=[result("a"), result("a")])
        self.assertEqual(response.status_code, 409)

    def test_unknown_challenge(self):
        self.assertEqual(self.submit("missing").status_code, 404)
