#!/usr/bin/env python3
"""Run three alternating pairs of the two frozen native PSD cores per archive Gram."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys

def digest(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": sha256(data).hexdigest()}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("output already exists")
    args.output.mkdir(parents=True)
    binary = args.binary.resolve(strict=True)
    before = digest(binary)
    manifest_path = args.inputs / "INPUT_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text())
    cases = []
    for case in manifest["cases"]:
        path = args.inputs / case["path"]
        data = path.read_bytes()
        if sha256(data).hexdigest() != case["sha256"]:
            raise AssertionError("input digest mismatch")
        process = subprocess.run([str(binary)], input=data, capture_output=True, timeout=120)
        stdout, stderr = process.stdout.decode(), process.stderr.decode()
        (args.output / (case["path"] + ".stdout.jsonl")).write_text(stdout)
        (args.output / (case["path"] + ".stderr.txt")).write_text(stderr)
        if process.returncode != 0 or stderr:
            raise AssertionError((case["path"], process.returncode, stderr))
        rows = [json.loads(line) for line in stdout.splitlines()]
        measurements, summary = rows[:-1], rows[-1]
        if len(measurements) != 6 or [m["algorithm"] for m in measurements] != ["exact_congruence", "characteristic_polynomial"] * 3:
            raise AssertionError("unexpected measurement order")
        if [m["repetition"] for m in measurements] != [1, 1, 2, 2, 3, 3]:
            raise AssertionError("unexpected pair numbers")
        if any(m["rank"] != case["expected_rank"] for m in measurements):
            raise AssertionError("exact rank disagreement")
        if summary["canonical_congruence_witness_bytes"] != case["canonical_witness_bytes"]:
            raise AssertionError("canonical byte count disagreement")
        if summary["charpoly_transmitted_witness_bytes"] != 0 or not summary["standalone_core_only"] or summary["training_benchmark"]:
            raise AssertionError("incorrect measurement scope")
        grouped = {name: [m["core_elapsed_seconds"] for m in measurements if m["algorithm"] == name]
                   for name in ("exact_congruence", "characteristic_polynomial")}
        if any(value <= 0 for values in grouped.values() for value in values):
            raise AssertionError("nonpositive timing")
        medians = {name: statistics.median(values) for name, values in grouped.items()}
        item = {"input": case, "measurements": measurements, "summary": summary,
                "median_core_seconds": medians,
                "congruence_over_charpoly_median_ratio": medians["exact_congruence"] / medians["characteristic_polynomial"]}
        cases.append(item)
        print(json.dumps({"feature_width": case["feature_width"], "median_core_seconds": medians,
                          "congruence_over_charpoly_median_ratio": item["congruence_over_charpoly_median_ratio"]}), flush=True)
    after = digest(binary)
    if before != after:
        raise AssertionError("binary changed")
    receipt = {"schema": "hepta.pft.native-psd-core-paired-measurement.v1",
               "binary_before": before, "binary_after": after, "input_manifest": digest(manifest_path),
               "runner": digest(Path(__file__)), "python": sys.version, "platform": platform.platform(),
               "scope": "same native binary, original Gram and three alternating core calls per algorithm; no parsing/encoding/transport/solver/LLM cost in timings",
               "limited_repetitions": 3, "new_model_forward": False, "crate_integration_claimed": False,
               "cases": cases}
    (args.output / "NATIVE_PAIRED_MEASUREMENT.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()
