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

## Phase 1 — Synthetic Patient Population

**Date:** 2026-08-09
**Status:** COMPLETE

### What was implemented

- `scripts/generate_synthea_patients.sh` — downloads the Synthea
  "with-dependencies" jar (if not already present) and runs it to produce
  a synthetic population, exporting FHIR R4 transaction Bundles (one per
  patient) plus hospital/practitioner reference bundles.
- `scripts/load_fhir_bundles.py` — loads those Bundles into a HAPI FHIR
  server via the FHIR transaction endpoint (`POST {base}/`), in the
  correct order (hospital/practitioner reference bundles first, since
  patient bundles conditionally reference `Practitioner` by NPI
  identifier), with progress reporting and a `--wait` flag to block until
  the server's `/metadata` responds.
- `docs/fhir_resource_relationships.md` — documents the actual bundle
  structure, coding systems, referencing, date, and unit handling observed
  in the generated data (see below for the substance of these findings).
- `tests/integration/test_hapi_fhir_rest.py` — 9 tests against a **live**
  HAPI FHIR server verifying real REST behavior: capability statement,
  population size, resource read, 404 on unknown id, LOINC/SNOMED/RxNorm
  coding on Observation/Condition/MedicationRequest, `?patient=` scoping,
  and well-formed empty search results. Skips cleanly (not an error) if no
  FHIR server is reachable at `$FHIR_BASE_URL`.

### Data generated

Ran Synthea (seed `20260809`, Massachusetts) to generate **333 patients
(299 alive, 34 deceased)**, exported as **331 FHIR bundle files** (329
patient bundles + 1 hospital-information + 1 practitioner-information
bundle) — within the requested 200–500 range. Verified varied resource
types per patient (Condition, Observation, MedicationRequest,
MedicationAdministration, Procedure, Immunization, DiagnosticReport,
CarePlan, Encounter, etc.).

### How the HAPI FHIR server was actually run in this session

**`docker compose up` for `hapi-fhir` could not be exercised in this
sandbox** — as recorded in the Phase 0 log, the sandbox's outbound network
policy blocks all Docker image blob pulls, regardless of registry
(confirmed against Docker Hub, GHCR, GCR, ECR Public — all fail identically
at the CDN layer). This is unchanged from Phase 0 and is an environment
restriction, not a project defect.

To still meet Phase 1's requirement of exercising *real* FHIR REST
functionality (not reading Synthea JSON files directly), a HAPI FHIR JPA
server (v8.10.0, R4) was built from source
(`hapifhir/hapi-fhir-jpaserver-starter`, cloned read-only via git — Maven
Central is reachable from this sandbox even though Docker registries are
not) as an executable Spring Boot WAR, and run directly on the JVM with an
in-memory H2 database (`java -jar target/ROOT.war --server.port=8080`).
This is a **development-only substitute for the `docker compose`-managed
`hapi-fhir` service** used to unblock verification in this sandbox; the
project's actual deployment path remains the Dockerized HAPI FHIR +
dedicated Postgres defined in `docker-compose.yml`, which should be used
for anything beyond this kind of constrained verification. The H2-backed
run is not persisted anywhere in the repo (it's an ephemeral local
process); nothing about the application code depends on it.

One real bug was found and fixed via this process: the first load attempt
(with hospital/practitioner FHIR export disabled) failed 100% — every
patient transaction 404'd on a conditional `Practitioner?identifier=...`
reference, because the referenced Practitioner resources didn't exist yet.
Fixed by enabling `--exporter.hospital.fhir.export` /
`--exporter.practitioner.fhir.export` in the generation script and loading
those bundles before patient bundles in the loader. A second issue —
the JVM running the H2-backed server hit `OutOfMemoryError` partway
through a 331-bundle load with default heap sizing — was resolved by
restarting with `-Xmx8g`; this is specific to running the whole JPA server
in-process on the JVM's default heap and does not apply to the
Docker-Compose-managed deployment (which runs in its own container with
its own memory limits, not the default JVM heap fraction of the host).

### Tests run

```
$ FHIR_BASE_URL=http://localhost:8080/fhir pytest -v
```

**12 passed** (3 Phase-0 unit tests + 9 Phase-1 FHIR integration tests).
Verified directly against the live server:

- `Patient` count: 330
- `Observation` count: 138,564
- `Condition` count: 11,085
- `MedicationRequest` count: 13,779
- Coding systems confirmed: LOINC (`http://loinc.org`) on Observations
  (with UCUM units, e.g. HbA1c `4548-4` = `7.04 %`), SNOMED CT
  (`http://snomed.info/sct`) on Conditions, RxNorm
  (`http://www.nlm.nih.gov/research/umls/rxnorm`) on MedicationRequest.
- `Patient/{id}` read for a known id → 200; unknown id → 404.
- `Observation?patient={id}&code=http://loinc.org|...` and
  `Condition?patient={id}` correctly scope results to that patient.
- A deliberately implausible search (`code=http://loinc.org|99999-9`)
  returns a well-formed empty `searchset` Bundle, not an error — important
  because the EHR Auditor (Phase 4) needs to distinguish "no data" from "a
  broken query."

### FHIR resource relationships (see docs/fhir_resource_relationships.md for full detail)

- Synthea exports one `transaction`-type Bundle per patient, with
  `urn:uuid:` fullUrls and per-entry `request: {method: POST, url:
  <ResourceType>}` — designed to be POSTed as a single FHIR transaction so
  the server resolves internal cross-references atomically.
- Patient bundles conditionally reference `Practitioner` (by NPI
  identifier) and `Organization` — these must be loaded from the separate
  hospital/practitioner-information bundles first.
- Clinical resources reference `Patient` via `subject.reference`; after
  transaction load this becomes a real `Patient/{server-id}` reference,
  queryable via `?patient={id}` search parameters.
- Coding systems: LOINC (Observation), SNOMED CT (Condition, with a
  separate `clinicalStatus` using the HL7 condition-clinical CodeSystem),
  RxNorm (MedicationRequest). Dates are ISO 8601 with timezone. Observation
  values carry explicit UCUM units.

### Known limitations / issues at end of Phase 1

- The HAPI FHIR server used for verification in this session was built
  from source and run standalone (H2 in-memory) rather than via
  `docker compose up`, for the sandbox-network reasons above. **The
  Docker-Compose path (Postgres-backed HAPI FHIR) is still unverified
  end-to-end** and should be checked in an environment with normal
  registry access before relying on it for later phases or a demo.
- Data loaded into the standalone H2-backed server is **not persisted** —
  it will be lost when that process is stopped. Re-running
  `scripts/generate_synthea_patients.sh` + `scripts/load_fhir_bundles.py`
  regenerates and reloads it deterministically (fixed seed).
- 1 of 331 bundle loads hit a transient timeout on first attempt and
  succeeded on retry; the loader does not currently auto-retry failed
  bundles, so a full-batch load should have its exit code / failure count
  checked and failures retried manually (or the loader extended with
  retry logic) before treating a load as complete.
- Practitioner/Organization resources are loaded but not used by any
  application logic yet (out of scope for the MCP gateway tools planned in
  Phase 3, which only need Patient/Observation/Condition/
  MedicationRequest).

---

## Interlude — `docker compose up` verification attempt on developer's machine

**Date:** 2026-08-10
**Status:** BLOCKED (environment issue, not a project defect); pivoting to native installs

Per the Phase 0/1 limitations above, `docker compose up` had only been
config-validated (`docker compose config -q`), never actually run, because
the development sandbox used to build this project blocks all Docker image
pulls outbound. The project owner attempted to verify it independently on
their own Windows machine, to close that gap for real.

### What was attempted

- `docker` was not installed / not on PATH at all initially.
- Attempted to install Docker Desktop, which requires WSL2 on Windows.
- `wsl --install` failed immediately with a generic `Catastrophic failure`.
- Manually enabled the two required Windows optional features via an
  elevated PowerShell — **`dism.exe /online /enable-feature
  /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart`** and
  **`...featurename:VirtualMachinePlatform...`** — both confirmed
  `The operation completed successfully.` after being re-run correctly
  elevated (the first attempt, in a non-elevated window, failed with
  `Error 740`).
- Rebooted, then attempted the standalone WSL2 kernel update package
  (`wsl_update_x64.msi`, from `https://aka.ms/wsl2kernel`) via `msiexec`
  with verbose logging. It failed with **exit code 1603**; the log showed
  the installer's `LaunchConditions` check explicitly rejecting the
  install: `"This update only applies to machines with the Windows
  Subsystem for Linux"` — i.e. it could not find a registered
  `LxssManager` service, even though the optional feature had reported
  success and a reboot had occurred.
- Re-tried after confirming the reboot had actually happened: same result.
- Tried the more modern `wsl --update` and `wsl --install -d Ubuntu`
  (which no longer depend on the legacy standalone MSI) as a second path:
  both hit the identical `Catastrophic failure` seen at the very start.

### Conclusion

This is a **real, reproducible break in this specific machine's WSL2/Windows
Installer subsystem** — not a fluke, not a missed reboot, not a project
configuration issue. Two independent WSL install mechanisms (the legacy
kernel MSI and the modern `wsl --update`/`wsl --install` self-updating
path) both failed the same way after the prerequisite Windows features
were confirmed successfully enabled. Diagnosing *why* Windows Installer /
WSL is broken at that depth on that machine (corrupted system files,
policy restriction, OS build quirk, etc.) is outside the scope of this
project and was not pursued further.

**Decision:** stop attempting to get Docker/WSL2 working on this machine
for now. `docker-compose.yml` remains the project's intended deployment
path and is unchanged. For the project owner to actually run and see the
application on this machine, we're pivoting to a **native-install path**:
installing PostgreSQL, Qdrant, and HAPI FHIR directly on Windows (no
containers, no WSL), the same approach already used to unblock Phase 1
verification in the development sandbox (HAPI FHIR run as a plain
Spring Boot `.war` on the JVM). Redis is deferred — nothing in the
codebase depends on it yet (it's reserved for the Phase 6 clinician-review
session state), so it can be skipped until it's actually needed.

This does **not** change anything about the application code, the FastAPI
service, or the Docker Compose file itself — only how the four
infrastructure dependencies are run on this particular development
machine, for the purpose of hands-on verification. `docker compose up`
remains untested end-to-end on any machine as of this entry, and should
still be verified on a machine/CI runner with working Docker before being
relied upon.

---
