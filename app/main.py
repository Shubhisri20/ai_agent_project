"""ASGI application. Run: python -m uvicorn app.main:app --reload"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import checker, health, policies
from app.services.policies import PolicyStore

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_app(policy_dir: Path | None = None) -> FastAPI:
    application = FastAPI(
        title="Reference Answer Checker",
        version="1.0.0",
        description=(
            "Check sentence-level claims against a reference document. "
            "This is a conservative rule-based baseline, not semantic fact checking."
        ),
    )
    application.include_router(health.router)
    application.include_router(checker.router, prefix="/api/v1")
    application.state.policy_store = PolicyStore(policy_dir or PROJECT_ROOT / "policies")
    application.include_router(policies.router, prefix="/api/v1")
    application.mount("/static", StaticFiles(directory=PROJECT_ROOT / "static"), name="static")

    @application.get("/", include_in_schema=False)
    def frontend() -> FileResponse:
        return FileResponse(PROJECT_ROOT / "static" / "index.html")

    return application


app = create_app()
