"""TrialMatch FastAPI application entrypoint.

Phase 0 scope: application skeleton + infrastructure health checks only.
Agent orchestration, RAG, MCP gateway, and eligibility endpoints are added
in later phases.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("trialmatch_startup", app_env=settings.app_env)
    yield


app = FastAPI(
    title="TrialMatch",
    description=(
        "Multi-Agent Clinical Trial Eligibility Matcher. "
        "Research/decision-support prototype using synthetic patient data only. "
        "This system does not provide medical advice and does not make clinical decisions."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": "TrialMatch",
        "status": "phase-0-scaffolding",
        "disclaimer": (
            "Research/decision-support prototype — not a clinical decision-making system. "
            "Synthetic patient data only."
        ),
    }
