"""Health check endpoints.

`/health/live` is a pure liveness probe (process is up, no dependency calls).
`/health/ready` checks that each infrastructure dependency (PostgreSQL,
Qdrant, HAPI FHIR, Redis) is actually reachable, so Phase 0 can be verified
by confirming `docker compose up` produces a fully green readiness report.
"""

from __future__ import annotations

import httpx
import redis.asyncio as redis
import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.core.logging import get_logger

router = APIRouter(prefix="/health", tags=["health"])
logger = get_logger(__name__)


class DependencyStatus(BaseModel):
    name: str
    ok: bool
    detail: str


class ReadinessReport(BaseModel):
    ok: bool
    dependencies: list[DependencyStatus]


@router.get("/live")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


async def _check_postgres() -> DependencyStatus:
    settings = get_settings()
    async_url = settings.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    try:
        engine = create_async_engine(async_url, pool_pre_ping=True)
        async with engine.connect() as conn:
            await conn.execute(sa.text("SELECT 1"))
        await engine.dispose()
        return DependencyStatus(name="postgres", ok=True, detail="connected")
    except Exception as exc:  # noqa: BLE001 - health check must not raise
        return DependencyStatus(name="postgres", ok=False, detail=str(exc))


async def _check_qdrant() -> DependencyStatus:
    settings = get_settings()
    url = f"http://{settings.qdrant_host}:{settings.qdrant_port}/healthz"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
        return DependencyStatus(name="qdrant", ok=True, detail="connected")
    except Exception as exc:  # noqa: BLE001
        return DependencyStatus(name="qdrant", ok=False, detail=str(exc))


async def _check_fhir() -> DependencyStatus:
    settings = get_settings()
    url = f"{settings.fhir_base_url}/metadata"
    try:
        async with httpx.AsyncClient(timeout=settings.fhir_timeout_seconds) as client:
            resp = await client.get(url, headers={"Accept": "application/fhir+json"})
            resp.raise_for_status()
        return DependencyStatus(name="hapi_fhir", ok=True, detail="connected")
    except Exception as exc:  # noqa: BLE001
        return DependencyStatus(name="hapi_fhir", ok=False, detail=str(exc))


async def _check_redis() -> DependencyStatus:
    settings = get_settings()
    try:
        client = redis.Redis(
            host=settings.redis_host, port=settings.redis_port, db=settings.redis_db
        )
        await client.ping()
        await client.aclose()
        return DependencyStatus(name="redis", ok=True, detail="connected")
    except Exception as exc:  # noqa: BLE001
        return DependencyStatus(name="redis", ok=False, detail=str(exc))


@router.get("/ready", response_model=ReadinessReport)
async def readiness() -> ReadinessReport:
    checks = [
        await _check_postgres(),
        await _check_qdrant(),
        await _check_fhir(),
        await _check_redis(),
    ]
    overall_ok = all(c.ok for c in checks)
    if not overall_ok:
        logger.warning("readiness_check_failed", dependencies=[c.model_dump() for c in checks])
    return ReadinessReport(ok=overall_ok, dependencies=checks)
