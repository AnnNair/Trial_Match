"""Phase 0 tests: verify the FastAPI skeleton starts and exposes expected routes.

These tests do NOT require the Docker Compose infrastructure to be running —
they only check the application wiring itself. Readiness against live
dependencies is a separate, manual/integration concern (see
tests/integration).
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint_returns_disclaimer():
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "TrialMatch"
    assert "not a clinical decision-making system" in body["disclaimer"]


def test_liveness_endpoint():
    resp = client.get("/health/live")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_readiness_endpoint_reports_all_dependencies():
    # Infra is not expected to be running in this unit test environment;
    # we only assert the endpoint responds with a well-formed report that
    # names every expected dependency, not that they are all healthy.
    resp = client.get("/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    dep_names = {dep["name"] for dep in body["dependencies"]}
    assert dep_names == {"postgres", "qdrant", "hapi_fhir", "redis"}
    assert isinstance(body["ok"], bool)
