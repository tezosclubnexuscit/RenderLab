import uuid
import time
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload, load_only
from ..models.database import (
    get_db,
    ChallengeModel,
    AttemptModel,
    AttemptResultModel,
)
from ..schemas.challenge import (
    SubmissionRequest,
    SubmissionResponse,
    SubmissionResultItem,
)

router = APIRouter(prefix="/api/submissions", tags=["submissions"])


@router.post("", response_model=SubmissionResponse)
def submit_solution(
    payload: SubmissionRequest,
    db: Session = Depends(get_db),
):
    start_time = time.time()
    ch = db.query(ChallengeModel).filter(ChallengeModel.id == payload.challenge_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail=f"Challenge '{payload.challenge_id}' not found")

    attempt_id = str(uuid.uuid4())[:12]

    tests = sorted(ch.test_cases, key=lambda test: test.order_index)
    total_count = len(tests)
    evaluated_results: List[SubmissionResultItem] = []

    # The preview reports practice feedback. These flags are client-asserted.
    if payload.results_override is not None:
        # The browser supplies outcomes. The challenge defines coverage and metadata.
        expected_ids = {test.test_id for test in tests}
        if len(expected_ids) != total_count:
            raise HTTPException(status_code=409, detail="Challenge has duplicate test IDs.")
        results = {result.test_id: result for result in payload.results_override}
        if len(payload.results_override) != total_count or results.keys() != expected_ids:
            raise HTTPException(
                status_code=422,
                detail="Provide exactly one result for each challenge test.",
            )
        evaluated_results = [
            results[test.test_id].model_copy(update={"description": test.description})
            for test in tests
        ]
    else:
        # Sandbox was unavailable — mark all tests as unevaluated rather than
        # using unreliable heuristics that produce false positives.
        for t in tests:
            evaluated_results.append(
                SubmissionResultItem(
                    test_id=t.test_id,
                    description=t.description,
                    passed=False,
                    message=(
                        "Test could not be evaluated: browser sandbox unavailable. "
                        "Please refresh and resubmit."
                    ),
                )
            )

    passed_count = sum(1 for r in evaluated_results if r.passed)
    status = "passed" if (total_count > 0 and passed_count == total_count) else "failed"
    elapsed_ms = round((time.time() - start_time) * 1000, 2)

    # Persist attempt
    attempt = AttemptModel(
        id=attempt_id,
        challenge_id=ch.id,
        code_html=payload.code_html,
        code_css=payload.code_css,
        code_js=payload.code_js,
        status=status,
        passed_count=passed_count,
        total_count=total_count,
        execution_time_ms=elapsed_ms,
    )
    db.add(attempt)
    db.flush()

    for r in evaluated_results:
        ar = AttemptResultModel(
            attempt_id=attempt.id,
            test_id=r.test_id,
            description=r.description,
            passed=r.passed,
            message=r.message,
        )
        db.add(ar)

    db.commit()
    db.refresh(attempt)

    return SubmissionResponse(
        attempt_id=attempt.id,
        challenge_id=attempt.challenge_id,
        status=attempt.status,  # type: ignore
        passed_count=passed_count,
        total_count=total_count,
        execution_time_ms=elapsed_ms,
        results=evaluated_results,
        created_at=attempt.created_at,
    )


@router.get("/attempts", response_model=List[SubmissionResponse])
def list_attempts(
    challenge_id: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(AttemptModel).options(
        load_only(AttemptModel.id, AttemptModel.challenge_id, AttemptModel.status,
                  AttemptModel.passed_count, AttemptModel.total_count,
                  AttemptModel.execution_time_ms, AttemptModel.created_at),
        selectinload(AttemptModel.results),
    ).order_by(AttemptModel.created_at.desc(), AttemptModel.id.desc())
    if challenge_id:
        q = q.filter(AttemptModel.challenge_id == challenge_id)
    attempts = q.limit(limit).all()

    resp = []
    for att in attempts:
        resp.append(
            SubmissionResponse(
                attempt_id=att.id,
                challenge_id=att.challenge_id,
                status=att.status,  # type: ignore
                passed_count=att.passed_count,
                total_count=att.total_count,
                execution_time_ms=att.execution_time_ms,
                results=[
                    SubmissionResultItem(
                        test_id=r.test_id,
                        description=r.description,
                        passed=r.passed,
                        message=r.message,
                    )
                    for r in att.results
                ],
                created_at=att.created_at,
            )
        )
    return resp
