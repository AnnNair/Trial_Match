# FHIR Resource Relationships (Phase 1)

This documents the actual shape of the Synthea-generated FHIR R4 data
loaded into HAPI FHIR, based on inspecting the generated bundles — not
assumed from the spec. All resources conform to the US Core profile.

## Bundle structure

Each Synthea patient is exported as a single `Bundle` of type
`transaction`, containing one entry per resource. Every entry has:

- `fullUrl`: a `urn:uuid:<uuid>` identifying the resource *within this
  bundle* (not yet a server-assigned FHIR id).
- `resource`: the resource body.
- `request`: `{"method": "POST", "url": "<ResourceType>"}`.

Because the bundle is POSTed as a single FHIR transaction, HAPI FHIR
resolves internal `urn:uuid:` cross-references (e.g. an Observation's
`subject` pointing at the Patient in the same bundle) and rewrites them to
real server-assigned references (`Patient/<server-id>`) atomically. This is
why bundles must be loaded via the FHIR transaction endpoint (`POST
{fhir_base_url}/`) rather than resource-by-resource.

## Key resource types present

Per-patient bundles typically include (not exhaustive):
`Patient`, `Encounter`, `Condition`, `Observation`, `MedicationRequest`,
`MedicationAdministration`, `Medication`, `Procedure`, `Immunization`,
`DiagnosticReport`, `CarePlan`, `CareTeam`, `Claim`,
`ExplanationOfBenefit`, `Device`, `ImagingStudy`, `SupplyDelivery`,
`DocumentReference`, `Provenance`.

TrialMatch's eligibility matching only reads `Patient`, `Observation`,
`MedicationRequest`, and `Condition` (per Phase 1/3 scope); the others are
present in the data because they're part of the realistic record, but are
not queried by the MCP gateway tools built in Phase 3.

## Referencing

- All clinical resources reference their subject as
  `{"subject": {"reference": "urn:uuid:<patient-uuid>"}}` inside the
  original bundle; after transaction load this becomes
  `{"reference": "Patient/<server-id>"}`.
- Downstream queries use FHIR search parameters (e.g.
  `Observation?patient=<id>`, `MedicationRequest?patient=<id>`,
  `Condition?patient=<id>`) rather than manual reference chasing.

## Coded values

- **Observations** (labs, vitals) use **LOINC** in `code.coding[].system =
  http://loinc.org`, e.g. `8302-2` = Body Height. Values are
  `valueQuantity` with a UCUM `unit`/`code` (e.g. `cm`, `mg/dL`, `mmHg`).
- **Conditions** use **SNOMED CT** in `code.coding[].system =
  http://snomed.info/sct`. Clinical status (`active`, `resolved`, etc.) is
  a separate `clinicalStatus.coding` using
  `http://terminology.hl7.org/CodeSystem/condition-clinical`.
- **MedicationRequest** uses **RxNorm** in
  `medicationCodeableConcept.coding[].system =
  http://www.nlm.nih.gov/research/umls/rxnorm`.
- **Patient** race/ethnicity are US Core extensions using OMB category
  codes, not part of FHIR core `Patient` fields.

## Dates

- Clinical timestamps (`effectiveDateTime`, `onsetDateTime`, `authoredOn`,
  etc.) are ISO 8601 with timezone offset, e.g.
  `"2023-05-18T11:36:27+00:00"`. The EHR Auditor (Phase 4) must treat these
  as the basis for "stale observation" checks (e.g. a lab drawn years
  before the assessment date should not be treated as current).

## Units

- Observation values carry explicit UCUM units (`valueQuantity.unit` /
  `.code`, system `http://unitsofmeasure.org`). Numeric criterion checks
  (e.g. "HbA1c <= 8.0%") must compare against the coded unit, not assume a
  unit.

## Practical implications for later phases

- The MCP gateway (Phase 3) must resolve a patient by server-assigned FHIR
  `id` (obtained via `Patient?_id=...` or search), then use
  `?patient=<id>` search parameters for Observation/Condition/
  MedicationRequest — not raw `urn:uuid:` values, which only exist inside
  the original transaction bundle.
- The EHR Auditor (Phase 4) must compare LOINC/SNOMED/RxNorm codes
  explicitly rather than matching on free-text `display` strings, since
  display text is not guaranteed stable across data sources.
