# Scripts

Operational scripts, added as each phase requires them:

- `generate_synthea_patients.sh` (Phase 1) — run Synthea to generate synthetic patients.
- `load_fhir_bundles.py` (Phase 1) — POST Synthea bundles into HAPI FHIR.
- `ingest_trials.py` (Phase 2) — pull ClinicalTrials.gov protocols and index into Qdrant.
- `run_evaluation.py` (Phase 5) — run the Ragas + safety-agent evaluation suite.

Not implemented in Phase 0.
