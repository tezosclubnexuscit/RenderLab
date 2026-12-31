from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..models.database import get_db, ChallengeModel, AttemptModel

router = APIRouter(prefix="/api/progress", tags=["progress"])


@router.get("")
def get_user_progress(db: Session = Depends(get_db)):
    # Aggregate metadata in the database rather than loading every code submission.
    totals = dict(db.query(ChallengeModel.difficulty, func.count(ChallengeModel.id))
                  .filter(ChallengeModel.is_approved == True).group_by(ChallengeModel.difficulty).all())
    solved_rows = db.query(ChallengeModel.id, ChallengeModel.difficulty).join(
        AttemptModel, AttemptModel.challenge_id == ChallengeModel.id
    ).filter(ChallengeModel.is_approved == True, AttemptModel.status == "passed").distinct().all()
    attempt_totals = dict(db.query(AttemptModel.status, func.count(AttemptModel.id))
                          .group_by(AttemptModel.status).all())
    total_challenges = sum(totals.values())
    solved_count = len(solved_rows)
    total_attempts = sum(attempt_totals.values())
    return {
        "total_challenges": total_challenges,
        "solved_count": solved_count,
        "completion_rate": round(solved_count / total_challenges * 100, 1) if total_challenges else 0.0,
        "total_attempts": total_attempts,
        "accuracy_percent": round(attempt_totals.get("passed", 0) / total_attempts * 100, 1) if total_attempts else 0.0,
        "difficulty": {difficulty: {
            "solved": sum(row.difficulty == difficulty for row in solved_rows),
            "total": totals.get(difficulty, 0),
        } for difficulty in ("easy", "medium", "hard")},
        "solved_challenge_ids": [row.id for row in solved_rows],
    }
