"""Pin actual input Grams and measure deterministic proofless PSD admission."""

import argparse
import hashlib
import json
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

from charpoly_psd import analyze_psd


MANIFEST_SHA256 = "2804fae32da5db685e13fd815d251558051445adf5ed5c40a8fd1181cb03010b"


def file_record(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def determinant(matrix):
    """Independent exact Bareiss determinant, with row pivoting and sign."""
    a = [row[:] for row in matrix]
    n, previous, sign = len(a), 1, 1
    for k in range(n - 1):
        pivot = next((i for i in range(k, n) if a[i][k]), None)
        if pivot is None:
            return 0
        if pivot != k:
            a[k], a[pivot] = a[pivot], a[k]
            sign = -sign
        value = a[k][k]
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                numerator = value * a[i][j] - a[i][k] * a[k][j]
                quotient, remainder = divmod(numerator, previous)
                if remainder:
                    raise ArithmeticError("independent determinant exact division failed")
                a[i][j] = quotient
            a[i][k] = 0
        previous = value
    return sign * a[-1][-1]


def evaluate(coefficients, point):
    total = 0
    for coefficient in reversed(coefficients):
        total = total * point + coefficient
    return total


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh qualification output")
    manifest_path = args.inputs / "INPUT_MANIFEST.json"
    if hashlib.sha256(manifest_path.read_bytes()).hexdigest() != MANIFEST_SHA256:
        raise ValueError("native input manifest identity differs")
    manifest = json.loads(manifest_path.read_text())
    here = Path(__file__).resolve().parent
    test_start = time.perf_counter()
    tests = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_charpoly_psd"],
                           cwd=here, capture_output=True, text=True, check=False)
    if tests.returncode:
        raise RuntimeError(tests.stdout + tests.stderr)
    test_elapsed = time.perf_counter() - test_start
    cases = []
    largest = None
    for item in manifest["inputs"]:
        if item["expected_exit"]:
            continue
        path = args.inputs / item["file"]
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("native input bytes differ")
        packet = json.loads(raw)
        shard = packet["shards"][0]
        width = packet["contract"]["feature_width"] + 1
        words = list(map(int, shard["gram_q48_decimal"]))
        gram = [words[i:i + width] for i in range(0, len(words), width)]
        started = time.perf_counter()
        result = analyze_psd(gram)
        elapsed = time.perf_counter() - started
        if not result["is_psd"] or result["rank_if_psd"] != width:
            raise AssertionError("archived full-rank Gram rejected")
        checks = []
        for point in (0, 1, -1):
            shifted = [[gram[i][j] + (point if i == j else 0)
                        for j in range(width)] for i in range(width)]
            expected = determinant(shifted)
            actual = evaluate(result["coefficients_ascending"], point)
            if expected != actual:
                raise AssertionError("independent shifted determinant does not match polynomial")
            checks.append({"point": point, "value_sha256": hashlib.sha256(str(expected).encode()).hexdigest()})
        if result["coefficients_ascending"][-2] != sum(gram[i][i] for i in range(width)):
            raise AssertionError("trace coefficient does not match original Gram")
        reduced = {k: v for k, v in shard.items() if k != "exact_psd"}
        json_without_witness = len(json.dumps(reduced, sort_keys=True, separators=(",", ":")).encode())
        cases.append({"input": item["file"], "input_sha256": item["sha256"],
                      "result": result, "admission_elapsed_seconds": elapsed,
                      "independent_shifted_determinants": checks,
                      "trace_coefficient_matches": True,
                      "moments_only_numeric_bytes": item["communication_costs"]["moments_i128_numeric_bytes"],
                      "original_canonical_witness_bytes": item["communication_costs"]["canonical_witness_bytes"],
                      "same_shard_json_with_exact_psd_field_removed_bytes": json_without_witness,
                      "wire_measurement_scope": "same original shard object with exact_psd field removed; native protocol not changed by this diagnostic"})
        largest = gram
        print(json.dumps({"input": item["file"], "seconds": elapsed, "primes": result["prime_count"]}), flush=True)
    repeats = []
    for _ in range(3):
        started = time.perf_counter()
        answer = analyze_psd(largest)
        elapsed = time.perf_counter() - started
        if answer != cases[-1]["result"]:
            raise AssertionError("repeat changed exact arithmetic result")
        repeats.append(elapsed)
    output = {"schema": "hepta.pft.proofless-charpoly.archive-qualification.v1",
              "python": platform.python_version(), "platform": platform.platform(),
              "input_manifest_sha256": MANIFEST_SHA256,
              "new_model_forward": False, "physical_network_timing": False,
              "native_execution": False, "standalone_proofless_witness_bytes": 0,
              "tests": {"count": 8, "exhaustive_symmetric_matrices": 15625,
                        "nonsymmetric_newton_comparisons": 120, "primes_each_comparison": 5,
                        "exit_code": tests.returncode, "elapsed_seconds": test_elapsed,
                        "stdout": tests.stdout, "stderr": tests.stderr},
              "cases": cases,
              "width65_repeated_admission_seconds": repeats,
              "width65_median_admission_seconds": statistics.median(repeats),
              "source_files": [file_record(here / name) for name in (
                  "charpoly_psd.py", "test_charpoly_psd.py", "native_primes.json", "qualify_charpoly_psd.py")]}
    args.output.write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"all_checks_passed": True, "positive_archived_grams": len(cases),
                      "repeated_seconds": repeats, "median_seconds": statistics.median(repeats)}))


if __name__ == "__main__":
    run()
