#!/usr/bin/env python3
"""Build/check a pinned independent follow-up; run only when input paths are given."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def invoke(name, command, output):
    receipt = {"name": name, "command": list(map(str, command)), "status": "started"}
    path = output / (name + ".json")
    write(path, receipt)
    started = time.perf_counter()
    with (output / (name + ".stdout")).open("w") as out, (output / (name + ".stderr")).open("w") as err:
        try:
            result = subprocess.run(command, cwd=ROOT, stdout=out, stderr=err, check=False)
        except OSError as failure:
            receipt.update(status="failed_to_start", error=str(failure))
            write(path, receipt)
            raise
    receipt.update(status="completed", returncode=result.returncode, wall_seconds=time.perf_counter() - started)
    write(path, receipt)
    if result.returncode:
        raise RuntimeError(f"{name} failed; see {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rustc", default="rustc")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--initializer", type=Path)
    parser.add_argument("--fit", type=Path)
    parser.add_argument("--development", type=Path)
    args = parser.parse_args()
    inputs = [args.initializer, args.fit, args.development]
    if any(inputs) and not all(inputs):
        parser.error("provide all three scientific input files, or none for build/tests only")
    identity = json.loads((HERE / "SOURCES.json").read_text())
    for name, expected in identity["sha256"].items():
        if sha(ROOT / name) != expected:
            raise RuntimeError(f"pinned dependency changed: {name}")
    verified_inputs = {}
    if all(inputs):
        for key, path in zip(("initializer", "fit", "development"), inputs):
            actual = sha(path)
            if actual != identity["inputs"][key]:
                raise RuntimeError(f"input differs from original comparison: {key}")
            verified_inputs[key] = {"path": str(path.resolve()), "sha256": actual}
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    write(output / "IDENTITY.json", {
        "parent_commit": identity["parent_commit"], "dependencies": identity["sha256"],
        "new_sources": {path.name: sha(path) for path in HERE.iterdir() if path.is_file()},
        "inputs": verified_inputs, "method": "normalized_bp_search", "scientific_run_requested": bool(all(inputs)),
    })
    invoke("compiler", [args.rustc, "--version", "--verbose"], output)
    original = output / "comparison"
    normalized = output / "normalized"
    tests = output / "normalization_tests"
    common = [args.rustc, "--edition=2024", "-O"]
    invoke("build_original", [*common, ROOT / "tools/hcsn/reflected_comparison_20261221/comparison.rs", "-o", original], output)
    invoke("build_normalized", [*common, HERE / "normalized.rs", "-o", normalized], output)
    invoke("build_tests", [*common, "--test", HERE / "normalized.rs", "-o", tests], output)
    invoke("tests", [tests, "--test-threads=1"], output)
    write(output / "BUILD_RECEIPT.json", {"status": "passed", "binary_sha256": sha(normalized), "original_binary_sha256": sha(original), "test_binary_sha256": sha(tests)})
    if all(inputs):
        initial, fit, development = [str(path.resolve()) for path in inputs]
        preflight = output / "preflight"
        invoke("preflight_process", [original, "preflight", initial, fit, preflight], output)
        summary = json.loads((preflight / "SUMMARY.json").read_text())
        work = json.loads((preflight / "WORK.json").read_text())
        if not summary.get("complete") or not summary.get("passed") or work.get("in_flight") is not None:
            raise RuntimeError("original-gradient preflight did not complete successfully")
        invoke("normalized_process", [normalized, "arm", initial, fit, development, preflight, output / "normalized_bp_search"], output)


if __name__ == "__main__":
    main()
