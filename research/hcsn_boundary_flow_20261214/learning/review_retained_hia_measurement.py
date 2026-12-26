"""Independent retained-byte integrity supplement to the prior native review.

Decompresses original retained measurement bytes, binds them to the official
terminal receipt, and compares the native runs with the earlier audited extract.
No native code is executed and no raw machine artifact is available here.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    here = Path(__file__).resolve().parent
    hia = here.parent / "hia"
    compressed_path = hia / "measurements.retained.json.gz"
    compressed = compressed_path.read_bytes()
    raw = gzip.decompress(compressed)
    complete = json.loads(raw)
    extract_path, terminal_path = hia / "native_measurements.json", hia / "evaluation_receipt.json"
    extract_bytes, terminal_bytes = extract_path.read_bytes(), terminal_path.read_bytes()
    extract, terminal = json.loads(extract_bytes), json.loads(terminal_bytes)
    prior_path = here / "native_causal_independent_review_v2.json"
    prior = json.loads(prior_path.read_text())
    expected_sha = terminal["measurements"]["sha256"]
    checks = {"decompressed_full_sha_matches_official_receipt": digest(raw) == expected_sha,
              "native_runs_equal_previously_audited_extract": complete["native_runs"] == extract["native_runs"],
              "extract_bytes_unchanged_since_independent_v2": digest(extract_bytes) == prior["hia"]["source_sha256"]["native_measurements.json"],
              "terminal_receipt_unchanged_since_independent_v2": digest(terminal_bytes) == prior["hia_identity"]["source_sha256"]["evaluation_receipt.json"],
              "prior_artifact_identity_agrees": expected_sha == prior["hia_identity"]["measurement_artifact_sha256"],
              "baseline_native_identity_agrees": complete["baseline_artifact"] == terminal["baseline_artifact"],
              "candidate_native_identity_agrees": complete["candidate_artifact"] == terminal["candidate_artifact"],
              "planned_workload_complete": complete["planned_workload_complete"] is True,
              "no_universal_native_refinement_claim": complete["universal_equivalence_or_native_refinement_proved"] is False}
    result = {"schema": "hcsn-independent-retained-native-review-v3", "pass": all(checks.values()),
              "checks": checks, "full_measurement_bytes_rehashed_here": True,
              "raw_machine_bytes_rehashed_here": False, "native_execution_rerun_here": False,
              "retained_gzip_bytes": len(compressed), "retained_gzip_sha256": digest(compressed),
              "full_measurement_bytes": len(raw), "full_measurement_sha256": digest(raw),
              "expected_official_measurement_sha256": expected_sha,
              "source_sha256": {"review_script": digest(Path(__file__).read_bytes()),
                                 "prior_independent_v2": digest(prior_path.read_bytes()),
                                 "native_extract": digest(extract_bytes), "official_terminal": digest(terminal_bytes)},
              "scope": "Completes the prior missing full measurement byte identity. Retains the independent integer-oracle result via unchanged audited native-run bytes; it adds no new execution, Core-to-ISA refinement, native optimization benefit, or raw machine-byte check."}
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
