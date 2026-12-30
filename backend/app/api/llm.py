import os
import subprocess
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..request_guard import require_host_action
from ..models.database import get_db, ChallengeModel
from ..schemas.challenge import (
    LLMConfigSchema,
    LLMConfigResponse,
    TestConnectionRequest,
    AIHintRequest,
    AIHintResponse,
    PullModelRequest,
)
from ..services.llm_service import (
    get_current_llm_config,
    update_current_llm_config,
    LLMService,
    safe_llm_error,
)
from ..services.llm_urls import LLMEndpointError

router = APIRouter(prefix="/api", tags=["llm"])


def public_llm_config(cfg):
    return LLMConfigResponse(
        provider=cfg.get("provider", "ollama"),
        base_url=cfg.get("base_url", "http://localhost:11434"),
        model=cfg.get("model", "deepseek-coder:6.7b"),
        has_api_key=bool(cfg.get("api_key")),
        temperature=cfg.get("temperature", 0.3),
    )


@router.get("/config/llm", response_model=LLMConfigResponse)
def get_llm_configuration():
    return public_llm_config(get_current_llm_config())


@router.put("/config/llm", response_model=LLMConfigResponse)
def update_llm_configuration(payload: LLMConfigSchema):
    try:
        updated = update_current_llm_config(payload.model_dump(exclude_unset=True))
    except LLMEndpointError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return public_llm_config(updated)


@router.post("/llm/test-connection")
async def test_llm_connection(payload: TestConnectionRequest):
    test_dict = {}
    if payload.provider:
        test_dict["provider"] = payload.provider
    if payload.base_url is not None:
        test_dict["base_url"] = payload.base_url
    if payload.model:
        test_dict["model"] = payload.model
    if payload.api_key is not None:
        test_dict["api_key"] = payload.api_key

    result = await LLMService.test_connection(test_dict if test_dict else None)
    return result


@router.post("/llm/hint", response_model=AIHintResponse)
async def request_ai_hint(payload: AIHintRequest, db: Session = Depends(get_db)):
    ch = db.query(ChallengeModel).filter(ChallengeModel.id == payload.challenge_id).first()
    if not ch:
        raise HTTPException(status_code=404, detail="Challenge not found")

    try:
        hint_result = await LLMService.get_hint(
            challenge_title=ch.title,
            challenge_description=ch.description,
            requirements=ch.requirements,
            current_html=payload.code_html,
            current_css=payload.code_css,
            current_js=payload.code_js,
            failed_tests=payload.failed_tests,
            user_question=payload.user_question,
        )
        return AIHintResponse(
            hint=hint_result.get("hint", "Review the failed test assertions carefully."),
            explanation=hint_result.get("explanation"),
        )
    except Exception as e:
        fallback = LLMService.generate_fallback_hint(
            challenge_title=ch.title,
            requirements=ch.requirements,
            current_html=payload.code_html,
            current_css=payload.code_css,
            current_js=payload.code_js,
            failed_tests=payload.failed_tests,
            cause=safe_llm_error(e),
            user_question=payload.user_question,
        )
        return AIHintResponse(
            hint=fallback["hint"],
            explanation=fallback.get("explanation"),
        )


@router.get("/llm/local-models")
async def get_local_models(base_url: Optional[str] = "http://localhost:11434"):
    res = await LLMService.list_local_models(base_url)
    return res


@router.post("/llm/pull-model", dependencies=[Depends(require_host_action)])
async def pull_local_model(payload: PullModelRequest):
    return StreamingResponse(
        LLMService.pull_model_stream(payload.model, payload.base_url),
        media_type="text/event-stream",
    )


@router.post("/llm/start-ollama", dependencies=[Depends(require_host_action)])
async def start_local_ollama():
    # Check if already running
    status = await LLMService.list_local_models("http://localhost:11434")
    if status.get("online"):
        return {"status": "already_running", "message": "Ollama service is already active"}

    # Attempt to launch ollama on Windows
    ollama_path = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
    started = False
    if os.path.exists(ollama_path):
        try:
            subprocess.Popen([ollama_path, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            started = True
        except OSError:
            raise HTTPException(status_code=500, detail="Failed to start the local Ollama executable.") from None
    else:
        # Try generic 'ollama' in PATH
        try:
            subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            started = True
        except Exception:
            raise HTTPException(
                status_code=404,
                detail="Ollama executable not found. Please install Ollama from https://ollama.com",
            )

    return {
        "status": "launching" if started else "failed",
        "message": "Ollama service command sent. Waiting for daemon to initialize...",
    }
