"""Multi-agent team (Phase 4).

Houses three narrowly-scoped agents plus the LangGraph orchestration graph:

- criteria_specialist: retrieves and structures trial criteria from Qdrant.
  Does NOT decide eligibility.
- ehr_auditor: calls the MCP/FHIR gateway and evaluates patient data against
  each structured criterion (PASS / FAIL / UNKNOWN), with evidence.
- safety_agent: deterministic drug-drug interaction / safety checking backed
  by openFDA data. Never invents interactions.
- graph: LangGraph StateGraph wiring the above agents plus deterministic
  eligibility aggregation, guardrails validation, and audit logging.

Not implemented in Phase 0.
"""
