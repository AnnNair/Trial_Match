# TrialMatch — Project Log

This log tracks what has actually been implemented, tested, and verified,
phase by phase. Each entry is written after the phase's tests pass and the
implementation has been manually verified — not before.

---

## Phase 0 — Project Scaffolding

**Date:** 2026-08-09
**Status:** COMPLETE

### What was implemented

- Repository structure with dedicated modules for every planned subsystem:
  `app/api`, `app/agents`, `app/mcp_gateway`, `app/rag`, `app/fhir`,
  `app/interactions`, `app/evaluation`, `app/guardrails`, `app/audit`,
  `app/core`, `ui/`, `tests/{unit,integration}`, `scripts/`, `data/`,
  `docker/`. Each non-`core`/`api` module currently contains only an
  `__init__.py` documenting its Phase-N responsibility — no agent, RAG, MCP,
  or FHIR logic yet, as instructed.
- `app/core/config.py` — centralized `pydantic-settings` configuration
  (Postgres, Qdrant, Redis, HAPI FHIR, MCP gateway, Ollama, openFDA,
  ClinicalTrials.gov, Guardrails/Ragas settings), read once via
  `get_settings()`.
- `app/core/logging.py` — structured JSON logging via `structlog`.
- `app/main.py` — FastAPI app skeleton: root endpoint (returns the
  "research/decision-support prototype" disclaimer required by the spec)
  and the health router.
- `app/api/health.py` — `/health/live` (pure liveness) and `/health/ready`
  (checks PostgreSQL, Qdrant, HAPI FHIR, and Redis are actually reachable;
  returns a per-dependency report rather than a single boolean, so a
  partially-up stack is diagnosable).
- `docker-compose.yml` — five services: `postgres` (app decision-log DB),
  `qdrant`, `redis`, `hapi-fhir-db` (HAPI's own Postgres, kept separate from
  the app DB), `hapi-fhir` (HAPI JPA server, R4), plus the `app` service
  itself. All services have Docker healthchecks; `app` and `hapi-fhir`
  declare `depends_on: condition: service_healthy` so the stack comes up in
  the correct order.
- `docker/Dockerfile.app` — app container image.
- `.env.example`, `.gitignore`, `pyproject.toml`, `requirements.txt`.
- `README.md` — problem statement, multi-agent justification, architecture
  diagram, FHIR/MCP/Qdrant rationale, repo layout, local run instructions
  (filled in further as later phases land).
- `tests/unit/test_app_skeleton.py` — verifies the FastAPI app boots, the
  disclaimer is present, `/health/live` responds, and `/health/ready`
  reports all four expected dependency names.

### Explicitly NOT implemented in this phase (by design)

- Any agent logic, LangGraph graph, MCP tools, RAG ingestion/retrieval,
  FHIR client calls, interaction checking, guardrails schemas, evaluation
  harness, audit persistence, or the Streamlit UI. Every module for these
  exists only as a directory + docstring stub.

### Tests run

```
$ pytest -q
```

3 passed (`test_root_endpoint_returns_disclaimer`,
`test_liveness_endpoint`, `test_readiness_endpoint_reports_all_dependencies`).
These unit tests do not require the Docker stack to be running.

### Infrastructure verification

```
$ docker compose config -q   # validates the compose file itself
$ docker compose up -d --build
```

`docker compose config -q` passes — the compose file is syntactically valid
and all five services (`postgres`, `qdrant`, `redis`, `hapi-fhir-db`,
`hapi-fhir`) plus `app` resolve correctly with healthchecks and
`depends_on: condition: service_healthy` ordering.

**`docker compose up` itself could NOT be verified end-to-end in this
sandbox**: the sandbox's outbound network policy rejects Docker image blob
pulls (`production.cloudfront.docker.com` → 403 at the proxy), which blocks
pulling *any* image, including plain `alpine`. This is an environment
restriction, not a project defect — confirmed by testing `docker pull
alpine:latest` directly, which fails the same way. `docker compose up -d
--build` should work normally on a developer machine or CI runner without
this outbound restriction; the compose file and healthcheck design have
been reviewed but not run to green in this session.

### Known limitations / issues at end of Phase 0

- **Full `docker compose up` was not verified in this session** due to a
  sandbox network policy blocking Docker Hub image pulls (see above). The
  compose config itself validates successfully. This should be re-verified
  in an environment with normal Docker registry access before relying on
  it.
- HAPI FHIR's first boot takes up to ~60-90s (Flyway schema migration)
  before `/health/ready` reports it healthy; this is expected, not a bug,
  but is untested in this session for the reason above.
- No real data flows through the system yet — Phase 1 (Synthea generation +
  FHIR load) is required before any FHIR queries return patient data.
- `requirements.txt` versions are floor-pinned (`>=`), not exact-pinned;
  will be tightened once integration code depending on each library lands
  and can be tested against a specific version.

---
