"""Retain the finite policy-version suite only from committed exact inputs."""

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

import test_policy_owner
from source_pin import verify_source


def sources(package, repository, commit):
    paths = [*package.glob("*.py"), package / "README.md"]
    paths += [package.parent / name / file for name, files in (
        ("cell-joint-adoption", ("joint_owner.py", "joint_consumer.py", "source_pin.py", "fixture.py")),
        ("cell-hia-state-integration", ("hia_state.py",))) for file in files]
    records = []
    for path in sorted(paths):
        relative, raw = path.relative_to(repository).as_posix(), path.read_bytes()
        committed = subprocess.check_output(["git", "show", commit + ":" + relative], cwd=repository)
        if raw != committed:
            raise ValueError("qualification input is not committed: " + relative)
        records.append({"path": relative, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    package, repository = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    pinned, original = sources(package, repository, commit), verify_source()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    test_policy_owner.EVIDENCE_ROOT = root / "cases"
    test_policy_owner.EVIDENCE_ROOT.mkdir()
    log = io.StringIO()
    started, cpu, children = time.perf_counter(), time.process_time(), os.times()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(test_policy_owner.PolicyOwnerTests))
    child_end = os.times()
    unchanged = sources(package, repository, commit) == pinned
    verify_source()
    summary = {"schema": "hepta.policy-version-qualification.v1", "source_commit": commit,
        "source_files": pinned, "original_source": original, "source_unchanged": unchanged,
        "python": platform.python_version(), "numpy": np.__version__,
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "skipped": len(result.skipped), "passed": result.wasSuccessful() and unchanged,
        "wall_seconds": time.perf_counter() - started, "parent_cpu_seconds": time.process_time() - cpu,
        "child_cpu_seconds": child_end.children_user + child_end.children_system - children.children_user - children.children_system,
        "scope": "finite trusted-host policy version, transaction, restart and actual numeric inference qualification",
        "actual_configuration_change": True, "new_learning_algorithm_tested": False,
        "new_learning_quality_confirmation": False, "independent_evaluator_credentials": False,
        "native_owner": False, "rsi_claim": False}
    (root / "SUMMARY.json").write_text(json.dumps(summary, sort_keys=True, indent=2))
    (root / "TESTS.log").write_text(log.getvalue())
    files = [{"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size,
              "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(root.rglob("*")) if p.is_file()]
    (root / "MANIFEST.json").write_text(json.dumps({"schema": "hepta.policy-version-artifacts.v1", "files": files}, sort_keys=True, indent=2))
    print(log.getvalue(), end="")
    print(json.dumps({key: summary[key] for key in ("source_commit", "tests_run", "passed", "wall_seconds")}))
    raise SystemExit(0 if summary["passed"] else 1)


if __name__ == "__main__":
    main()
