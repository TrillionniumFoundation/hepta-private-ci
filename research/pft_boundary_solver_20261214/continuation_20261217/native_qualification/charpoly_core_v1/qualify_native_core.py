#!/usr/bin/env python3
"""Qualify the standalone native arithmetic harness; no crate claim."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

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
    outcomes = []
    for polarity in ("positive", "negative"):
        for case in manifest[polarity]:
            path = args.inputs / case["path"]
            data = path.read_bytes()
            if sha256(data).hexdigest() != case["sha256"]:
                raise AssertionError("fixture hash mismatch: " + case["path"])
            begin = time.perf_counter()
            process = subprocess.run([str(binary)], input=data, capture_output=True, timeout=120)
            elapsed = time.perf_counter() - begin
            stdout = process.stdout.decode()
            stderr = process.stderr.decode()
            if polarity == "positive":
                if process.returncode != 0 or stderr:
                    raise AssertionError((case["path"], process.returncode, stderr))
                result = json.loads(stdout)
                if result["rank"] != case["expected_rank"]:
                    raise AssertionError("rank mismatch: " + case["path"])
                if not (1 <= result["verification_primes"] <= 162):
                    raise AssertionError("prime count out of range")
                if result["transmitted_witness_bytes"] != 0 or result["crate_integration_claimed"]:
                    raise AssertionError("unexpected scope claim")
            else:
                if process.returncode != 1 or stdout or not stderr.startswith(case["expected_error_prefix"]):
                    raise AssertionError((case["path"], process.returncode, stdout, stderr))
                result = None
            outcome = {"fixture": case["path"], "polarity": polarity, "input_sha256": case["sha256"],
                       "returncode": process.returncode, "stdout": stdout, "stderr": stderr,
                       "result": result, "process_elapsed_seconds": elapsed}
            outcomes.append(outcome)
            print(json.dumps({"fixture": case["path"], "passed": True, "result": result}), flush=True)
    after = digest(binary)
    if before != after:
        raise AssertionError("binary changed during qualification")
    receipt = {"schema": "hepta.pft.charpoly-native-core-qualification.v1",
               "standalone_core_only": True, "crate_integration_claimed": False,
               "new_model_forward": False, "binary_before": before, "binary_after": after,
               "input_manifest": digest(manifest_path), "python": sys.version,
               "sources": [digest(Path(__file__))], "outcomes": outcomes,
               "positive_passed": sum(o["polarity"] == "positive" for o in outcomes),
               "negative_passed": sum(o["polarity"] == "negative" for o in outcomes)}
    (args.output / "NATIVE_CORE_QUALIFICATION.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()

