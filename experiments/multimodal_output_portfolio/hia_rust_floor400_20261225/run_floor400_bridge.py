"""First finite Rust/HIA integration matrix. No NumPy or training import exists."""
import argparse
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import time
import traceback
import zipfile
from bridge_case import execute_case
from compare_floor400 import check_negative, check_positive
from floor400_io import (ELF_SHA, MODEL_ID, POLICY_ID, PROFILE, checked, check_manifest,
                         json_bytes, read_bounded, sha, source_identity, write_new)


def run(options, result):
    here = Path(__file__).resolve().parent
    result["source_before"] = source_identity(here, options.source_manifest_sha256)
    publication_raw = read_bounded(options.publication_receipt, 65536)
    publication = json.loads(publication_raw)
    if (publication.get("publication_verified") is not True
            or publication.get("source_manifest_sha256") != options.source_manifest_sha256
            or not isinstance(publication.get("git_commit"), str)
            or re.fullmatch("[0-9a-f]{40}", publication["git_commit"]) is None):
        raise ValueError("this exact complete source must be published before execution")
    write_new(options.output / "PUBLICATION_RECEIPT.original.json", publication_raw)
    package = options.package.resolve()
    check_manifest(package, options.payload_manifest_sha256)
    binary_receipt_raw = read_bounded(options.binary_receipt, 1048576)
    binary_receipt = json.loads(binary_receipt_raw)
    if (binary_receipt.get("source_manifest_sha256") != options.source_manifest_sha256
            or binary_receipt.get("git_commit") != publication["git_commit"]
            or any(type(binary_receipt.get(k)) is not int for k in
                   ("test_exit_code", "build_exit_code", "new_tests_passed", "new_tests_failed", "new_tests_skipped", "binary_bytes"))
            or binary_receipt["test_exit_code"] != 0 or binary_receipt["new_tests_failed"] != 0
            or binary_receipt["build_exit_code"] != 0 or binary_receipt["binary_bytes"] <= 0
            or binary_receipt.get("test_selector") != "test(floor400_)"
            or binary_receipt.get("build_profile") != "release"
            or binary_receipt.get("new_tests_passed") != 9 or binary_receipt.get("new_tests_skipped") != 0):
        raise ValueError("the nine new tests and this exact native build must precede execution")
    raw_binary = checked(read_bounded(options.binary, 32*1024**2), binary_receipt["binary_sha256"], binary_receipt["binary_bytes"])
    binary = (options.output / "RUST_BINARY.original").resolve()
    write_new(binary, raw_binary)
    binary.chmod(0o500)
    write_new(options.output / "BINARY_RECEIPT.original.json", binary_receipt_raw)
    if (platform.system() != "Linux" or platform.machine() != "x86_64" or sys.byteorder != "little"
            or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
            or any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))):
        raise ValueError("the frozen Linux scalar execution environment differs")
    affinity = sorted(os.sched_getaffinity(0))
    if len(affinity) != 1:
        raise ValueError("one explicit inherited CPU affinity is required")
    result["environment"] = {"python": platform.python_version(), "platform": platform.platform(),
        "machine": platform.machine(), "byteorder": sys.byteorder, "affinity": affinity,
        "logical_cpu_count": os.cpu_count(), "numpy_imported": "numpy" in sys.modules,
        "public_cloud_execution_claim": False}
    if "numpy" in sys.modules:
        raise ValueError("this bridge must not import a NumPy physical runtime")
    cases = json.loads((package / "CASES.json").read_bytes())["cases"]
    if len(cases) != 180 or sum(row["kind"] == "positive" for row in cases) != 172:
        raise ValueError("fixed finite workload differs")
    old_result = json.loads((package / "reference/QUALIFICATION.json").read_bytes())
    prior = {(r["context"], r["case_index"]): r for r in old_result["actual_paths"]}
    positive, negative = [], []
    session_identities = set()
    result["positive"], result["negative"] = positive, negative
    deadline = time.monotonic() + 540.0
    from native_binding import FrozenNativeActor
    with zipfile.ZipFile(package / "reference/ACTUAL_ARRAYS.npz") as reference:
        with FrozenNativeActor(package / "native.so") as native:
            result["native_binding"] = native.receipt
            result["actual_native_returns"] = native.calls
            for row in cases:
                records, receipt = execute_case(binary, package, row, native, options.output / "cases" / row["name"], deadline)
                identities = {r["value"]["session_identity"] for r in records if r.get("kind") == "challenge"}
                if len(identities) > 1 or session_identities.intersection(identities):
                    raise AssertionError("exec-created Rust requests reused a session identity")
                session_identities.update(identities)
                if row["kind"] == "positive":
                    case = row["old_case"]
                    check = check_positive(row, records, receipt, reference, prior[case["context"], case["case_index"]], (package / row["request"]).read_bytes())
                    positive.append(check)
                else:
                    check = check_negative(row, records, receipt)
                    negative.append(check)
                write_new(options.output / "cases" / row["name"] / "COMPARISON.json", json_bytes(check))
    totals = {
        "positive_cases": len(positive), "negative_cases": len(negative),
        "distinct_challenged_session_identities": len(session_identities),
        "compared_primary_coordinates": sum(r["coordinates"] for r in positive),
        "maximum_scaled_error": max(r["maximum_scaled_error"] for r in positive),
        "positive_native_calls": sum(r["actual_native_calls"] for r in positive),
        "negative_native_calls": sum(r["actual_native_calls"] for r in negative),
        "positive_work": sum(r["work"] for r in positive),
        "negative_work": sum(r["work"] for r in negative),
        "actual_qvi_ticks": sum(16*r["depth"] for r in positive) + sum(r["committed_ticks"] for r in negative),
        "context_mass": [math.fsum(r["mass"] for r in positive if r["context"] == c) for c in (0, 1)],
        "mean_work": math.fsum(r["mass"]*r["work"] for r in positive) / 2,
        "minimum_innovation_cdf_margin": min(r["minimum_innovation_cdf_margin"] for r in positive),
    }
    if (totals["positive_cases"] != 172 or totals["negative_cases"] != 8
            or totals["distinct_challenged_session_identities"] != 176
            or totals["compared_primary_coordinates"] != 146424
            or totals["positive_native_calls"] != 348 or totals["negative_native_calls"] != 4
            or totals["positive_work"] != 3856 or totals["negative_work"] != 28
            or totals["actual_qvi_ticks"] != 2832
            or any(abs(m-1) > 2e-12 for m in totals["context_mass"])
            or abs(totals["mean_work"]-209/32) > 2e-12):
        raise AssertionError("finite matrix, cost or full-law support is incomplete")
    result.update(passed=True, totals=totals, source_after=source_identity(here, options.source_manifest_sha256))
    check_manifest(package, options.payload_manifest_sha256)
    checked(binary.read_bytes(), binary_receipt["binary_sha256"], binary_receipt["binary_bytes"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--payload-manifest-sha256", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--publication-receipt", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--binary-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = {"schema": "hepta.rust-floor400.first-qualification.v1", "passed": False,
              "profile": PROFILE, "model_id": MODEL_ID, "original_floor_policy_id": POLICY_ID,
              "actual_native_artifact_sha256": ELF_SHA, "physical_backend": "Rust full400",
              "native_float_executed_inside_hia": False, "learned_policy": False,
              "new_contexts": 0, "training_updates": 0, "confirmation_rows": 0,
              "old_numpy_physics_reexecuted": False, "hardware_acceleration_claim": False}
    try:
        run(options, result)
    except Exception as error:
        result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
    result["wall_seconds"] = time.monotonic() - started
    write_new(options.output / "QUALIFICATION.json", json_bytes(result))
    files = []
    for path in sorted(options.output.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            files.append({"path": str(path.relative_to(options.output)), "bytes": len(data), "sha256": sha(data)})
    write_new(options.output / "RESULT_MANIFEST.json", json_bytes({"files": files, "manifest_self_excluded": True}))
    print(json.dumps({"passed": result["passed"], "reason": result.get("reason"),
                      "totals": result.get("totals"), "wall_seconds": result["wall_seconds"]}), flush=True)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
