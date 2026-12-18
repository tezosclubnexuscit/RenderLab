from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from .models.database import init_db
from .seed_data import seed_database
from .api import challenges, submissions, llm, progress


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
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(challenges.router)
app.include_router(submissions.router)
app.include_router(llm.router)
app.include_router(progress.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "RenderLab AI Practice Suite API"}
