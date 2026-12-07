#!/usr/bin/env python3
"""Strict publication check around the unchanged sealed algebra verifier."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

PROOF_SHA = "509733f640a96024b0379a8b8edd5615a97af79e5634ac66004099f05a65d738"
SEAL_SHA = "5e8d7fe218193ebdd5ca35da5c2f88dc4e33800d04b50fb9f589c23503259891"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    require(not sys.flags.optimize, "run without Python -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "PUBLICATION_MANIFEST.json").read_bytes())
    for name, pin in manifest["files"].items():
        data = (root / name).read_bytes()
        require(len(data) == pin["bytes"], "publication byte length mismatch")
        require(hashlib.sha256(data).hexdigest() == pin["sha256"], "publication hash mismatch")
    require(hashlib.sha256((root / "PROOF.json").read_bytes()).hexdigest() == PROOF_SHA, "proof changed")
    require(hashlib.sha256((root / "SEAL.json").read_bytes()).hexdigest() == SEAL_SHA, "seal changed")
    process = subprocess.run(
        [sys.executable, "-B", str(root / "verify_certificate.py"),
         "--archive", str(args.archive.resolve(strict=True)), "--self-test"],
        check=True, capture_output=True, text=True, timeout=60,
    )
    result = json.loads(process.stdout)
    require(set(result["cases"]) == {"trained_b", "compiled_b"}, "both cases required")
    for case in result["cases"].values():
        require(case["status"] == "PASS_IDEAL_REAL_AFFINE_OBSTRUCTION", "case not proved")
        require(case["exact_zero_coordinates"] == 49, "exact nullspace dimension")
        require(len(case["rejected_corruptions"]) == 4, "corruption controls incomplete")
    require(result["proof_sha256"] == PROOF_SHA and result["seal_sha256"] == SEAL_SHA, "checked identity")
    print(json.dumps({"status": "PASS_BOTH_PUBLISHED_REAL_AFFINE_CERTIFICATES",
                      "proof_sha256": PROOF_SHA, "seal_sha256": SEAL_SHA,
                      "files_verified": len(manifest["files"]),
                      "exact_linear_solves": 0, "native_calls": 0, "new_worlds": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
