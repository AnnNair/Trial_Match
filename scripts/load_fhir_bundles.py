"""Load Synthea-generated FHIR transaction Bundles into a HAPI FHIR server.

Synthea's FHIR exporter produces one Bundle per patient, already typed as a
`transaction` Bundle with per-entry `request` (method/url) elements — so
each file can be POSTed directly to the FHIR server base URL and the server
will resolve internal `urn:uuid:` references between resources in the same
transaction.

Usage:
    python scripts/load_fhir_bundles.py \
        --fhir-base-url http://localhost:8080/fhir \
        --bundles-dir data/synthea/output/fhir

This is used only during Phase 1 setup, to populate the HAPI FHIR server
with synthetic patient data. The application itself never reads these JSON
files directly at runtime — all FHIR access goes through the FHIR REST API
(and, from Phase 3 onward, through the MCP gateway).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import httpx


def _sort_key(path: Path) -> tuple[int, str]:
    # hospitalInformation*/practitionerInformation* bundles contain the
    # Organization/Practitioner resources that patient bundles conditionally
    # reference (e.g. "Practitioner?identifier=...|<npi>"). They must be
    # loaded first, or every patient bundle load 404s on that reference.
    name = path.name
    if "hospitalInformation" in name or "practitionerInformation" in name:
        return (0, name)
    return (1, name)


def load_bundles(fhir_base_url: str, bundles_dir: Path, timeout: float = 60.0) -> tuple[int, int]:
    bundle_files = sorted(bundles_dir.glob("*.json"), key=_sort_key)
    if not bundle_files:
        print(f"No bundle files found in {bundles_dir}", file=sys.stderr)
        return 0, 0

    succeeded = 0
    failed = 0
    client = httpx.Client(base_url=fhir_base_url, timeout=timeout)

    for i, path in enumerate(bundle_files, start=1):
        bundle_bytes = path.read_bytes()
        try:
            resp = client.post(
                "/",
                content=bundle_bytes,
                headers={"Content-Type": "application/fhir+json"},
            )
            if resp.status_code in (200, 201):
                succeeded += 1
            else:
                failed += 1
                print(f"[{i}/{len(bundle_files)}] FAILED {path.name}: {resp.status_code} {resp.text[:300]}")
        except httpx.HTTPError as exc:
            failed += 1
            print(f"[{i}/{len(bundle_files)}] ERROR {path.name}: {exc}")

        if i % 25 == 0 or i == len(bundle_files):
            print(f"Progress: {i}/{len(bundle_files)} (ok={succeeded}, failed={failed})")

    client.close()
    return succeeded, failed


def wait_for_fhir_server(fhir_base_url: str, timeout_seconds: int = 120) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(f"{fhir_base_url}/metadata", timeout=5.0)
            if resp.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(3)
    raise RuntimeError(f"FHIR server at {fhir_base_url} did not become ready within {timeout_seconds}s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fhir-base-url", default="http://localhost:8080/fhir")
    parser.add_argument(
        "--bundles-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data" / "synthea" / "output" / "fhir",
    )
    parser.add_argument("--wait", action="store_true", help="Wait for the FHIR server to be ready before loading")
    args = parser.parse_args()

    if args.wait:
        print(f"Waiting for {args.fhir_base_url} to be ready...")
        wait_for_fhir_server(args.fhir_base_url)

    succeeded, failed = load_bundles(args.fhir_base_url, args.bundles_dir)
    print(f"\nLoad complete: {succeeded} succeeded, {failed} failed out of {succeeded + failed}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
