from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from .models.database import init_db
from .models.credential_storage import CredentialStorageError
from .security_headers import SecurityHeadersMiddleware
from .seed_data import seed_database
from .api import challenges, submissions, llm, progress
from . import request_guard


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize SQLite database schema
    init_db()
    # Seed default challenges if empty
    seed_database()
    yield


app = FastAPI(
    title="RenderLab AI Practice Suite API",
    description="Backend API for AI-powered frontend coding practice with Local LLMs and Cloud API Keys",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default validation response includes the rejected input.
    # Returning only the error metadata avoids echoing large fields and credentials.
    detail = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})

# Enable CORS for local Vite development
app.middleware("http")(request_guard.guard_browser_mutations)
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(request_guard.ALLOWED_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-RenderLab-Token"],
)

# Mount API Routers
app.include_router(challenges.router)
app.include_router(submissions.router)
app.include_router(llm.router)
app.include_router(progress.router)

app.add_middleware(SecurityHeadersMiddleware)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "RenderLab AI Practice Suite API"}


@app.exception_handler(CredentialStorageError)
async def credential_storage_error(_request, error: CredentialStorageError):
    return JSONResponse(status_code=503, content={"detail": str(error)})
