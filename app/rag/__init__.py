"""Trial criteria RAG pipeline (Phase 2).

Ingests real ClinicalTrials.gov protocols (and associated PDFs), performs
structure-aware chunking (table-aware, via Unstructured OSS + PyMuPDF), and
builds a hybrid (dense + sparse, RRF-fused) Qdrant index.

Contains ONLY public trial/protocol knowledge. Patient data must never be
written to this store.

Not implemented in Phase 0.
"""
