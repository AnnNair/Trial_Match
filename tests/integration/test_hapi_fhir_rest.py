"""Phase 1 integration tests: verify actual FHIR REST functionality against
a running HAPI FHIR server loaded with Synthea-generated synthetic patients.

These tests are NOT run as part of the default `pytest` unit suite — they
require a live HAPI FHIR server (see README "Running locally" for how to
bring one up, either via `docker compose up` or the standalone
`hapi-fhir-jpaserver-starter` WAR used during development) with the
Synthea bundles loaded via `scripts/load_fhir_bundles.py`.

Run explicitly with:
    FHIR_BASE_URL=http://localhost:8080/fhir pytest tests/integration/test_hapi_fhir_rest.py -v
"""

from __future__ import annotations

import os

import httpx
import pytest

FHIR_BASE_URL = os.environ.get("FHIR_BASE_URL", "http://localhost:8080/fhir")


def _fhir_available() -> bool:
    try:
        resp = httpx.get(f"{FHIR_BASE_URL}/metadata", timeout=5.0)
        return resp.status_code == 200
    except httpx.HTTPError:
        return False


pytestmark = pytest.mark.skipif(
    not _fhir_available(),
    reason=f"No live HAPI FHIR server reachable at {FHIR_BASE_URL}",
)


@pytest.fixture(scope="module")
def client() -> httpx.Client:
    with httpx.Client(base_url=FHIR_BASE_URL, timeout=30.0) as c:
        yield c


def test_capability_statement_reports_r4(client: httpx.Client):
    resp = client.get("/metadata", headers={"Accept": "application/fhir+json"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["fhirVersion"] == "4.0.1"


def test_patient_population_loaded(client: httpx.Client):
    resp = client.get("/Patient", params={"_summary": "count"})
    assert resp.status_code == 200
    total = resp.json()["total"]
    assert 200 <= total <= 500, f"expected 200-500 synthetic patients, found {total}"


def test_patient_read_by_id(client: httpx.Client):
    search = client.get("/Patient", params={"_count": 1}).json()
    patient_id = search["entry"][0]["resource"]["id"]

    resp = client.get(f"/Patient/{patient_id}")
    assert resp.status_code == 200
    patient = resp.json()
    assert patient["resourceType"] == "Patient"
    assert patient["id"] == patient_id


def test_patient_read_unknown_id_returns_404(client: httpx.Client):
    resp = client.get("/Patient/does-not-exist-99999999")
    assert resp.status_code == 404


def test_conditions_use_snomed_coding(client: httpx.Client):
    resp = client.get("/Condition", params={"_count": 5})
    assert resp.status_code == 200
    entries = resp.json().get("entry", [])
    assert entries, "expected at least one Condition in the loaded data"
    for entry in entries:
        coding = entry["resource"]["code"]["coding"][0]
        assert coding["system"] == "http://snomed.info/sct"


def test_medication_requests_use_rxnorm_coding(client: httpx.Client):
    resp = client.get("/MedicationRequest", params={"_count": 5})
    assert resp.status_code == 200
    entries = resp.json().get("entry", [])
    assert entries, "expected at least one MedicationRequest in the loaded data"
    coded = [
        e["resource"]["medicationCodeableConcept"]["coding"][0]
        for e in entries
        if "medicationCodeableConcept" in e["resource"]
        and e["resource"]["medicationCodeableConcept"].get("coding")
    ]
    assert coded, "expected at least one coded medicationCodeableConcept"
    for coding in coded:
        assert coding["system"] == "http://www.nlm.nih.gov/research/umls/rxnorm"


def test_observations_use_loinc_coding_with_units(client: httpx.Client):
    resp = client.get(
        "/Observation",
        params={"code": "http://loinc.org|4548-4", "_count": 1},
    )
    assert resp.status_code == 200
    entries = resp.json().get("entry", [])
    assert entries, "expected at least one HbA1c (LOINC 4548-4) Observation"
    obs = entries[0]["resource"]
    assert obs["code"]["coding"][0]["system"] == "http://loinc.org"
    assert obs["valueQuantity"]["unit"] == "%"
    assert obs["subject"]["reference"].startswith("Patient/")


def test_search_by_patient_reference_scopes_results(client: httpx.Client):
    patient_id = client.get("/Patient", params={"_count": 1}).json()["entry"][0]["resource"]["id"]

    resp = client.get("/Condition", params={"patient": patient_id})
    assert resp.status_code == 200
    for entry in resp.json().get("entry", []):
        assert entry["resource"]["subject"]["reference"] == f"Patient/{patient_id}"


def test_search_with_no_matches_returns_empty_bundle_not_error(client: httpx.Client):
    patient_id = client.get("/Patient", params={"_count": 1}).json()["entry"][0]["resource"]["id"]

    # An implausible LOINC code for this patient should return an empty,
    # well-formed searchset rather than an error.
    resp = client.get(
        "/Observation",
        params={"patient": patient_id, "code": "http://loinc.org|99999-9"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["resourceType"] == "Bundle"
    assert body["type"] == "searchset"
    assert body.get("entry", []) == []
