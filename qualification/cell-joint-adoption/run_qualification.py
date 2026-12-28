"""Run the finite fault suite from committed inputs and preserve its raw cases."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import time
import unittest

import numpy as np

from source_pin import verify_source
import test_joint_owner


def source_records(package, repository, commit):
    records = []
    dependencies = [package.parent / "cell-hia-state-integration" / "hia_state.py"]
    for path in sorted([*package.glob("*.py"), package / "README.md", *dependencies]):
        relative = path.relative_to(repository).as_posix()
        raw = path.read_bytes()
        committed = subprocess.check_output(["git", "show", f"{commit}:{relative}"], cwd=repository, stderr=subprocess.PIPE)
        if raw != committed:
            raise ValueError(f"qualification source differs from the committed input: {relative}")
        records.append({"path": relative, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    package = Path(__file__).resolve().parent
    repository = package.parents[1]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    sources = source_records(package, repository, commit)
    original = verify_source()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    test_joint_owner.EVIDENCE_ROOT = root / "cases"
    test_joint_owner.EVIDENCE_ROOT.mkdir()
    log = io.StringIO()
    wall, cpu, children = time.perf_counter(), time.process_time(), os.times()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(test_joint_owner.JointOwnerTests))
    child_end = os.times()
    unchanged = source_records(package, repository, commit) == sources
    verify_source()
    summary = {
        "schema": "hepta.joint-owner-qualification.v1",
        "source_commit": commit,
        "source_files": sources,
        "original_source": original,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "source_unchanged": unchanged,
        "passed": result.wasSuccessful() and unchanged,
        "wall_seconds": time.perf_counter() - wall,
        "parent_cpu_seconds": time.process_time() - cpu,
        "child_cpu_seconds": child_end.children_user + child_end.children_system - children.children_user - children.children_system,
        "scope": "trusted Python original-owner extension, retained original numeric models, finite same-host transaction/inference/crash matrix",
        "native_owner": False,
        "native_state_artifact_reused": True,
        "independent_evaluator_credentials": False,
        "new_learning_quality_experiment": False,
        "rsi_claim": False,
    }
    (root / "TESTS.log").write_text(log.getvalue())
    (root / "SUMMARY.json").write_text(json.dumps(summary, sort_keys=True, indent=2, allow_nan=False))
    files = [{"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in sorted(root.rglob("*")) if path.is_file()]
    (root / "MANIFEST.json").write_text(json.dumps({"schema": "hepta.joint-owner-artifacts.v1", "files": files}, sort_keys=True, indent=2))
    print(log.getvalue(), end="")
    print(json.dumps({key: summary[key] for key in ("source_commit", "tests_run", "passed", "wall_seconds")}))
    raise SystemExit(0 if summary["passed"] else 1)


if __name__ == "__main__":
    main()
