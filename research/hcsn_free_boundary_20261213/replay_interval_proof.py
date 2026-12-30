"""Replay a pinned existing HCSN interval proof, without altering its source.

This checks byte-identical output of the original GMP verifier. It does not
prove compiler/library correctness or qualify a floating-point neural flow.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import time

SOURCE_COMMIT = "1936e7e39c4f7ad82e2cb064086b5a04b290747d"
RELATIVE = Path("experiments/hcsn_rollover_flow/theory")
PINS = {
    "proof.cpp": "2a5f2935f387b19431f247185e5f19892ad1537271499d84b2973ee553f63ad6",
    "proof.jsonl": "526e7bada7b17558f98d879003e390a3417e7aa3623970e24f888210db50d196",
    "PROOF.md": "65aee484ad4542ceff57ec35fb6f7a1b3d182593cb2cced48df56a8658e20951",
    "DERIVATION.md": "566da1246d91d5acea22d5ba91952f17f58e4a7ce5a6242066a31c1dbda99847",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source = args.source_root.resolve() / RELATIVE
    output = args.output_dir.resolve()
    if output.exists():
        raise FileExistsError("choose a fresh output directory")
    actual = {name: sha(source/name) for name in PINS}
    if actual != PINS:
        raise ValueError("pinned proof source/expected output mismatch")
    compiler = shutil.which("g++")
    if compiler is None:
        raise RuntimeError("g++ and GMP development libraries are required")
    output.mkdir(parents=True)
    started = time.monotonic()
    report = {
        "schema": "hcsn-pinned-interval-proof-replay-v1",
        "status": "running",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": SOURCE_COMMIT,
        "source_directory": str(RELATIVE),
        "source_sha256": actual,
        "scope": "replay of existing fixed-parameter integer-interval verifier; not a new theorem or floating-point implementation certificate",
        "platform": {"system": platform.system(), "machine": platform.machine()},
        "compiler": subprocess.check_output([compiler, "--version"], text=True).splitlines()[0],
        "compile_flags": ["-std=c++17", "-O3", "-lgmpxx", "-lgmp"],
        "helper_sha256": sha(Path(__file__).resolve()),
        "training_executed": False,
        "cuda_used": False,
    }
    try:
        binary = output/"proof"
        built = subprocess.run([compiler, "-std=c++17", "-O3", str(source/"proof.cpp"),
                                "-lgmpxx", "-lgmp", "-o", str(binary)],
                               capture_output=True, timeout=180)
        (output/"compile.stdout").write_bytes(built.stdout)
        (output/"compile.stderr").write_bytes(built.stderr)
        report["compile_returncode"] = built.returncode
        if built.returncode:
            raise RuntimeError("pinned interval verifier failed to compile")
        report["binary_sha256"] = sha(binary)
        print(json.dumps({"stage": "compiled", "binary_sha256": report["binary_sha256"]}), flush=True)
        with (output/"proof.jsonl").open("wb") as stdout, (output/"proof.stderr").open("wb") as stderr:
            ran = subprocess.run([str(binary)], stdout=stdout, stderr=stderr, timeout=1200)
        report["proof_returncode"] = ran.returncode
        report["output_sha256"] = sha(output/"proof.jsonl")
        report["output_matches_pinned_bytes"] = (output/"proof.jsonl").read_bytes() == (source/"proof.jsonl").read_bytes()
        if ran.returncode or not report["output_matches_pinned_bytes"]:
            raise RuntimeError("verifier failed or output differs from the pinned proof")
        rows = [json.loads(line) for line in (output/"proof.jsonl").read_text().splitlines()]
        outer = next(row for row in rows if row.get("row") == 6)
        report["output_rows"] = len(rows)
        report["outer_orbit_fixed_point_tube"] = outer
        report["decimal_endpoint_scale"] = "1e-15; exact integer endpoints retained"
        report["outer_tube_inside_native_margin_box"] = (
            outer["lowest_x_box"][0] >= -100000000000000
            and outer["highest_x_box"][1] <= 300000000000000)
        report["native_comparison_scope"] = (
            "only coordinate/parameter compatibility: native model uses the same default physical parameters and x in [-.1,.3]; "
            "this replay does not transport the exact interval theorem to numerical integration with the native kernel")
        report["source_unchanged"] = {name: sha(source/name) == PINS[name] for name in PINS}
        if not all(report["source_unchanged"].values()):
            raise RuntimeError("source changed during proof replay")
        report["status"] = "pass"
    except Exception as exc:
        report["status"] = "fail"
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        report["elapsed_wall_seconds"] = time.monotonic()-started
        report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        (output/"receipt.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
        print(json.dumps({"status": report["status"], "elapsed_wall_seconds": report["elapsed_wall_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
