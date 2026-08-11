#!/usr/bin/env bash
# Generate synthetic patients with Synthea and export FHIR R4 bundles.
#
# Downloads the Synthea "with dependencies" jar (if not already present)
# and runs it to produce ~200-500 synthetic patients with varied
# conditions, medications, observations, vitals, and labs. Output is
# written to data/synthea/output/fhir/ as one Bundle JSON file per patient.
#
# Usage:
#   ./scripts/generate_synthea_patients.sh [population] [seed] [state]
#
# Defaults: population=300, seed=20260809, state="Massachusetts"

set -euo pipefail

POPULATION="${1:-300}"
SEED="${2:-20260809}"
STATE="${3:-Massachusetts}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SYNTHEA_DIR="$REPO_ROOT/data/synthea"
JAR_PATH="$SYNTHEA_DIR/bin/synthea-with-dependencies.jar"
SYNTHEA_RELEASE_URL="https://github.com/synthetichealth/synthea/releases/download/master-branch-latest/synthea-with-dependencies.jar"

mkdir -p "$SYNTHEA_DIR/bin"

if [ ! -f "$JAR_PATH" ]; then
  echo "Downloading Synthea jar..."
  curl -sS -L -o "$JAR_PATH" "$SYNTHEA_RELEASE_URL"
fi

echo "Generating $POPULATION synthetic patients (seed=$SEED, state=$STATE)..."
java -jar "$JAR_PATH" \
  -s "$SEED" -p "$POPULATION" \
  --exporter.baseDirectory="$SYNTHEA_DIR/output/" \
  --exporter.fhir.export=true \
  --exporter.hospital.fhir.export=true \
  --exporter.practitioner.fhir.export=true \
  --generate.append_numbers_to_person_names=false \
  "$STATE"

# hospitalInformation*/practitionerInformation* bundles contain the
# Organization/Practitioner resources that patient bundles conditionally
# reference (e.g. "Practitioner?identifier=...|<npi>"); they must be loaded
# into the FHIR server BEFORE the patient bundles or every patient load
# fails with a 404 on the conditional reference.

echo "Done. FHIR bundles written to $SYNTHEA_DIR/output/fhir/"
