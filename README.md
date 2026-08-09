# TrialMatch — A Multi-Agent Clinical Trial Eligibility Matcher

> **Research / decision-support prototype.** Uses only synthetic patient
> data. This system never provides medical advice and never makes clinical
> decisions — all output is intended to be reviewed by a qualified clinician
> or research coordinator.

## Status

This project is being built incrementally, phase by phase, with tests and
documentation at each step. See [PROJECT_LOG.md](./PROJECT_LOG.md) for the
running implementation log. **Phase 0 (project scaffolding) is complete.**
Phases 1–7 are not yet implemented.

## Problem statement

Matching a patient to a clinical trial requires checking dozens of
inclusion/exclusion criteria — age, lab values, prior diagnoses, current
medications, contraindications — against a real medical record. Doing this
by hand is slow and error-prone; doing it with a single opaque LLM call that
outputs "Eligible: 87%" is worse, because a clinician cannot verify *why*
the system reached that conclusion, and an LLM is not a trustworthy source
of truth for safety-critical facts like drug-drug interactions.

TrialMatch instead produces a fully-explained verdict: every criterion is
individually evaluated as PASS / FAIL / UNKNOWN, backed by a specific piece
of patient evidence (a FHIR resource, its value, and its date), with a
separate, deterministic safety check for drug interactions. Aggregation to
a final eligibility status is rule-based, not model-guessed.

## Why a multi-agent architecture

Three genuinely different jobs, with different failure modes, are involved:

- **Criteria Specialist** — an information-retrieval and structuring problem
  (what does this trial actually require?). Failure mode: retrieving the
  wrong or incomplete criteria.
- **EHR Auditor** — a data-comparison problem (does this patient meet each
  requirement?). Failure mode: misreading a lab value, using stale data, or
  guessing when data is missing.
- **Safety & Interaction Agent** — a safety-critical lookup problem (are any
  of this patient's medications dangerous together, or with the trial drug?).
  Failure mode: hallucinating an interaction that isn't real, or missing one
  that is.

Splitting these into separate LangGraph nodes with typed inputs/outputs
keeps each agent's prompt small and its responsibility narrow, and — most
importantly — lets the safety-critical path be deterministic (openFDA data
+ rule matching) rather than another LLM guess. This is not "three agents to
look impressive"; each one is load-bearing and independently testable.

## Architecture

```
Patient Record + Candidate Trial Protocol
                 |
                 v
          FastAPI Gateway
                 |
                 v
       LangGraph Multi-Agent Team
                 |
       +---------+----------+
       |         |          |
       v         v          v
Criteria      EHR        Safety &
Specialist    Auditor    Interaction
       |         |          |
       v         v          v
    Qdrant    MCP/FHIR   Interaction
    Trial     Gateway      Rules DB
    RAG          |         (openFDA)
                 v
          HAPI FHIR Server
                 |
              PostgreSQL

                 |
                 v
       Eligibility Verdict
       + Confidence
       + Per-Criterion Evidence
                 |
                 v
       Guardrails + Evaluation
                 |
                 v
        Clinician Review UI
                 |
                 v
           Decision Log
             PostgreSQL
```

(Full narrative sections on FHIR/MCP/RAG design rationale, evaluation
methodology, interaction test results, example assessments, and limitations
will be filled in as those phases are implemented — see PROJECT_LOG.md for
current status.)

### Why FHIR

Patient data is sourced from a real HAPI FHIR JPA server rather than flat
files, so the system has to deal with the same referencing, coding
(SNOMED/LOINC), and unit/date handling that a real clinical data
integration would — closer to how this would actually be built.

### Why MCP

The MCP FHIR Gateway is the single, enforced boundary between the agent
system and patient data. Agents never talk to PostgreSQL or the FHIR server
directly; they call typed, validated MCP tools. This makes the privacy
boundary structural rather than a convention agents could bypass.

### Why patient data never enters Qdrant

Trial criteria are public, static knowledge and are safe to embed and index
for retrieval. Patient data is private and must be retrieved live, per
request, through the MCP/FHIR boundary — never persisted into a vector
store, which would create an unnecessary, hard-to-audit copy of PHI-like
data (even though this project only uses synthetic data, the architecture
is built as if it mattered).

## Tech stack

Python, FastAPI, LangGraph, official Python MCP SDK, HAPI FHIR JPA Server,
Synthea, PostgreSQL, Qdrant, Redis, Docker Compose, Unstructured OSS,
PyMuPDF, Ollama (Qwen2.5-7B / Llama-3.1-8B), openFDA, Ragas, Guardrails AI,
Streamlit. No paid cloud services are required to run this project.

## Repository layout

```
app/
  api/            FastAPI routers
  agents/         LangGraph multi-agent team (Phase 4)
  mcp_gateway/     MCP server wrapping HAPI FHIR (Phase 3)
  rag/            Trial criteria ingestion + hybrid Qdrant retrieval (Phase 2)
  fhir/           FHIR REST client (Phase 1/3)
  interactions/   Deterministic openFDA-backed interaction checking (Phase 4/5)
  evaluation/     Ragas + safety-agent evaluation harness (Phase 5)
  guardrails/     Output schema validation (Phase 5)
  audit/          Decision trace persistence (Phase 7)
  core/           Config, logging
ui/               Streamlit clinician review dashboard (Phase 6)
tests/            unit/ and integration/ tests
scripts/          Synthea generation, FHIR loading, trial ingestion, eval runs
data/             synthea/, trials/, eval/ (gitignored large artifacts)
docker/           Dockerfiles
docker-compose.yml  Postgres, Qdrant, HAPI FHIR (+ its own Postgres), Redis, app
```

## Running locally (Phase 0)

```bash
cp .env.example .env

# Bring up infrastructure (Postgres, Qdrant, HAPI FHIR, Redis) + the app
docker compose up -d --build

# Check readiness — should report ok:true once HAPI FHIR finishes booting
# (HAPI FHIR's first boot can take ~60-90s to run its schema migrations)
curl -s http://localhost:8000/health/ready | python3 -m json.tool
```

For local (non-Docker) development of the FastAPI app itself:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest
```

## Generating synthetic patients and loading them into HAPI FHIR (Phase 1)

```bash
# Generate ~300 Synthea patients (FHIR R4 bundles, incl. hospital/practitioner
# reference bundles the patient bundles conditionally depend on)
./scripts/generate_synthea_patients.sh 300 20260809 Massachusetts

# Load them into a running HAPI FHIR server (via docker compose, or any
# HAPI FHIR R4 server reachable at --fhir-base-url)
python scripts/load_fhir_bundles.py \
  --fhir-base-url http://localhost:8080/fhir \
  --bundles-dir data/synthea/output/fhir \
  --wait

# Verify real FHIR REST functionality
FHIR_BASE_URL=http://localhost:8080/fhir pytest tests/integration/test_hapi_fhir_rest.py -v
```

See `docs/fhir_resource_relationships.md` for how the generated data is
structured (coding systems, referencing, bundle load order).

## Running the demo

Not yet available — the demo workflow (patient/trial selection, per-criterion
evidence, safety flags, decision log) ships in Phase 6/7. This section will
be filled in at that point.

## Limitations (current, through Phase 1)

- No agents, RAG pipeline, or MCP gateway are implemented yet.
- `/health/ready` will report `hapi_fhir: false` until the HAPI FHIR
  container finishes its first-boot schema migration (up to ~90s).
- `docker compose up` has been validated for config correctness
  (`docker compose config -q`) but has not been run end-to-end in the
  development sandbox used to build this project, because that sandbox
  blocks all Docker image pulls outbound (confirmed against Docker Hub,
  GHCR, GCR, and ECR Public). Phase 1's FHIR REST functionality was
  instead verified against a HAPI FHIR server built from source and run
  directly on the JVM — see PROJECT_LOG.md Phase 1 for the full story.
  Please verify `docker compose up -d --build` on your machine before
  relying on it.
- The synthetic patient data used during development is not committed to
  the repo (regenerable via `scripts/generate_synthea_patients.sh`) and
  was loaded into an ephemeral, non-persistent H2-backed FHIR server for
  verification — it does not currently live in the Postgres-backed
  `hapi-fhir` service from `docker-compose.yml`. Loading it there is just
  `scripts/load_fhir_bundles.py` pointed at that server once Docker access
  is available.

## Privacy / safety considerations

- All patient data used by this project is synthetic (Synthea-generated).
- Patient data is never embedded or stored in Qdrant.
- Patient data is only ever accessed live, through the MCP/FHIR boundary.
- This system is a technical research/decision-support prototype. It does
  not provide medical advice and its output must be reviewed by a qualified
  clinician or research coordinator before any real-world action is taken.
