"""Audit logging / decision trace persistence (Phase 7).

Persists the complete, reconstructable decision trace for every eligibility
assessment (retrieved criteria, MCP calls, FHIR evidence, per-criterion
results, safety findings, final verdict, reviewer action) to PostgreSQL.

Not implemented in Phase 0.
"""
