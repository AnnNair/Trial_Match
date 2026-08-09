"""Guardrails AI schema validation (Phase 5).

Validates the final eligibility verdict against a strict Pydantic/Guardrails
schema before it is allowed to reach the clinician review UI or audit log;
rejects and retries malformed agent output.

Not implemented in Phase 0.
"""
