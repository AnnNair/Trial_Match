"""MCP FHIR Gateway (Phase 3).

The sole boundary between the agent system and patient data. Implements an
MCP server (official Python MCP SDK) exposing tools such as
`get_patient_labs`, `get_patient_vitals`, `get_active_medications`, and
`get_conditions`, each of which wraps a real FHIR REST call to the HAPI FHIR
server and returns normalized, validated results.

Agents MUST NOT access PostgreSQL or the FHIR server directly — only through
this gateway.

Not implemented in Phase 0.
"""
