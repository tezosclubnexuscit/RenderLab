import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, select
from ..models.database import get_db, ChallengeModel, TestCaseModel, AttemptModel, DeletedCurriculumChallenge
from ..schemas.challenge import (
    ChallengeListItem,
    ChallengeResponse,
    ChallengeCreate,
    GenerateChallengeRequest,
    TestCaseSchema,
    StarterCode,
)
from ..services.challenge_validator import ChallengeValidator
from ..services.llm_service import (
    LLMService,
    find_matching_curriculum_challenge,
    adapt_curriculum_challenge,
)

router = APIRouter(prefix="/api/challenges", tags=["challenges"])


@router.get("", response_model=List[ChallengeListItem])
def list_challenges(
    difficulty: Optional[str] = Query(None),
    mode: Optional[str] = Query(None),
    topic: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    counts = select(TestCaseModel.challenge_id, func.count(TestCaseModel.id).label("count")).group_by(TestCaseModel.challenge_id).subquery()
    query = db.query(
        ChallengeModel.id, ChallengeModel.title, ChallengeModel.description,
        ChallengeModel.difficulty, ChallengeModel.topics_json, ChallengeModel.mode,
        ChallengeModel.estimated_minutes, ChallengeModel.is_approved,
        func.coalesce(counts.c.count, 0).label("tests_count"),
    ).outerjoin(counts, counts.c.challenge_id == ChallengeModel.id).filter(ChallengeModel.is_approved == True)

    if difficulty:
        query = query.filter(ChallengeModel.difficulty == difficulty.lower())
    if mode:
        query = query.filter(ChallengeModel.mode == mode.lower())
    challenges = query.all()
    solved_ids = set(db.execute(
        select(AttemptModel.challenge_id).where(AttemptModel.status == "passed").distinct()
    ).scalars())

    results = []
    for ch in challenges:
        try:
            topics = json.loads(ch.topics_json)
        except (TypeError, ValueError):
            topics = []
        # Topic filter
        if topic and topic.lower() not in [t.lower() for t in topics]:
            continue
        # Search filter
        if search:
            s = search.lower()
            if s not in ch.title.lower() and s not in ch.description.lower():
                continue

        results.append(
            ChallengeListItem(
                id=ch.id,
                title=ch.title,
                description=ch.description,
                difficulty=ch.difficulty,
                topics=topics,
                mode=ch.mode,
                estimated_minutes=ch.estimated_minutes,
                is_approved=ch.is_approved,
                is_solved=ch.id in solved_ids,
                tests_count=ch.tests_count,
            )
        )

    return results


@router.get("/{challenge_id}", response_model=ChallengeResponse)
def get_challenge(challenge_id: str, db: Session = Depends(get_db)):
    ch = db.query(ChallengeModel).filter(ChallengeModel.id == challenge_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail=f"Challenge '{challenge_id}' not found")

    tests = [
        TestCaseSchema(
            test_id=t.test_id,
            description=t.description,
            test_type=t.test_type,  # type: ignore
            selector=t.selector,
            property_name=t.property_name,
            expected_value=t.expected_value,
            assertion_code=t.assertion_code,
            order_index=t.order_index,
        )
        for t in ch.test_cases
    ]

    sol_code = None
    if ch.solution_html or ch.solution_css or ch.solution_js:
        sol_code = StarterCode(
            html=ch.solution_html or ch.starter_html,
            css=ch.solution_css or ch.starter_css,
            javascript=ch.solution_js or ch.starter_js,
        )

    return ChallengeResponse(
        id=ch.id,
        title=ch.title,
        description=ch.description,
        difficulty=ch.difficulty,  # type: ignore
        topics=ch.topics,
        mode=ch.mode,  # type: ignore
        starter_code=StarterCode(
            html=ch.starter_html,
            css=ch.starter_css,
            javascript=ch.starter_js,
        ),
        solution_code=sol_code,
        requirements=ch.requirements,
        hints=ch.hints,
        estimated_minutes=ch.estimated_minutes,
        is_approved=ch.is_approved,
        tests=tests,
        created_at=ch.created_at,
    )


@router.post("", response_model=ChallengeResponse)
def create_challenge(payload: ChallengeCreate, db: Session = Depends(get_db)):
    is_valid, errors, _ = ChallengeValidator.validate_challenge_payload(payload.model_dump())
    if not is_valid:
        raise HTTPException(status_code=422, detail={"errors": errors})

    existing = db.query(ChallengeModel).filter(ChallengeModel.id == payload.id).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Challenge ID '{payload.id}' already exists")

    ch = ChallengeModel(
        id=payload.id,
        title=payload.title,
        description=payload.description,
        difficulty=payload.difficulty,
        mode=payload.mode,
        starter_html=payload.starter_code.html,
        starter_css=payload.starter_code.css,
        starter_js=payload.starter_code.javascript,
        solution_html=payload.solution_code.html if payload.solution_code else "",
        solution_css=payload.solution_code.css if payload.solution_code else "",
        solution_js=payload.solution_code.javascript if payload.solution_code else "",
        estimated_minutes=payload.estimated_minutes,
        is_approved=payload.is_approved,
    )
    ch.topics = payload.topics
    ch.requirements = payload.requirements
    ch.hints = payload.hints

    db.add(ch)
    db.flush()

    for idx, t in enumerate(payload.tests):
        tc = TestCaseModel(
            challenge_id=ch.id,
            test_id=t.test_id,
            description=t.description,
            test_type=t.test_type,
            selector=t.selector,
            property_name=t.property_name,
            expected_value=t.expected_value,
            assertion_code=t.assertion_code,
            order_index=idx,
        )
        db.add(tc)

    db.commit()
    db.refresh(ch)
    return get_challenge(ch.id, db)


@router.post("/generate", response_model=ChallengeResponse)
async def generate_challenge(request: GenerateChallengeRequest, db: Session = Depends(get_db)):
    # An explicit blueprint must exist; never silently replace an invalid ID.
    if request.blueprint_id and not find_matching_curriculum_challenge(
        request.topic, request.category, request.blueprint_id
    ):
        raise HTTPException(status_code=422, detail="Unknown curriculum blueprint.")
    try:
        raw_challenge = await LLMService.generate_challenge_prompt(
            topic=request.topic,
            difficulty=request.difficulty,
            mode=request.mode,
            learning_objective=request.learning_objective,
            custom_prompt=request.custom_prompt,
            category=request.category,
            blueprint_id=request.blueprint_id,
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Challenge generation failed. Check your AI settings.",
        ) from None

    # Validate generated challenge
    is_valid, errors, validated_data = ChallengeValidator.validate_challenge_payload(raw_challenge)
    if not is_valid:
        print("[API] Generated challenge failed validation. Trying a curriculum fallback.")
        base = find_matching_curriculum_challenge(request.topic, request.category, request.blueprint_id)
        if base:
            fallback_raw = adapt_curriculum_challenge(base, request.topic, request.difficulty, request.mode, request.learning_objective)
        else:
            fallback_raw = LLMService.generate_fallback_challenge(
                request.topic, request.difficulty, request.mode, request.learning_objective, request.custom_prompt
            )
        is_valid, errors, validated_data = ChallengeValidator.validate_challenge_payload(fallback_raw)
        if not is_valid:
            raise HTTPException(
                status_code=422,
                detail={"message": "LLM produced challenge that failed validation", "errors": errors},
            )

    # Make ID unique if needed
    challenge_id = validated_data["id"]
    counter = 1
    base_id = challenge_id
    while db.query(ChallengeModel).filter(ChallengeModel.id == challenge_id).first():
        challenge_id = f"{base_id}-{counter}"
        counter += 1
    validated_data["id"] = challenge_id

    # Create and save
    ch = ChallengeModel(
        id=validated_data["id"],
        title=validated_data["title"],
        description=validated_data["description"],
        difficulty=validated_data["difficulty"],
        mode=validated_data["mode"],
        starter_html=validated_data["starter_code"]["html"],
        starter_css=validated_data["starter_code"]["css"],
        starter_js=validated_data["starter_code"]["javascript"],
        solution_html=validated_data.get("solution_code", {}).get("html", "") if validated_data.get("solution_code") else "",
        solution_css=validated_data.get("solution_code", {}).get("css", "") if validated_data.get("solution_code") else "",
        solution_js=validated_data.get("solution_code", {}).get("javascript", "") if validated_data.get("solution_code") else "",
        estimated_minutes=validated_data.get("estimated_minutes", 15),
        is_approved=True,
    )
    ch.topics = validated_data.get("topics", [])
    ch.requirements = validated_data.get("requirements", [])
    ch.hints = validated_data.get("hints", [])

    db.add(ch)
    db.flush()

    for idx, t in enumerate(validated_data.get("tests", [])):
        tc = TestCaseModel(
            challenge_id=ch.id,
            test_id=t["test_id"],
            description=t["description"],
            test_type=t.get("test_type", "dom"),
            selector=t.get("selector"),
            property_name=t.get("property_name"),
            expected_value=t.get("expected_value"),
            assertion_code=t.get("assertion_code"),
            order_index=idx,
        )
        db.add(tc)

    db.commit()
    db.refresh(ch)
    return get_challenge(ch.id, db)


@router.delete("/{challenge_id}")
def delete_challenge(challenge_id: str, db: Session = Depends(get_db)):
    ch = db.query(ChallengeModel).filter(ChallengeModel.id == challenge_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail=f"Challenge '{challenge_id}' not found")
    
    # Persist built-in deletion across curriculum syncs. Custom IDs are harmless
    # but do not need tombstones.
    from ..services.llm_service import get_curriculum_challenges
    from ..seed_data import SEED_CHALLENGES
    if any(item["id"] == challenge_id for item in get_curriculum_challenges() + SEED_CHALLENGES):
        if not db.get(DeletedCurriculumChallenge, challenge_id):
            db.add(DeletedCurriculumChallenge(challenge_id=challenge_id))
    db.delete(ch)
    db.commit()
    return {"status": "success", "message": f"Challenge '{challenge_id}' deleted successfully", "id": challenge_id}

