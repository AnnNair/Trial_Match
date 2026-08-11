"""Deterministic drug interaction / safety checking (Phase 4 / Phase 5).

Wraps openFDA structured drug label data. This module is the sole source of
truth for drug-drug interaction findings used by the Safety & Interaction
Agent — the LLM must not be treated as an authority on interactions here.

Not implemented in Phase 0.
"""
