"""Retain development or exact-commit qualification without hiding failed cases."""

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

import test_trial_owner
from source_pin import verify_source


def inventory(package, repository, commit):
    paths = [*package.glob("*.py"), package / "README.md"]
    paths += [package.parent / name / file for name, files in (
        ("cell-policy-evolution", ("policy_owner.py", "study.py")),
        ("cell-joint-adoption", ("joint_owner.py", "joint_consumer.py", "source_pin.py", "fixture.py")),
        ("cell-hia-state-integration", ("hia_state.py",))) for file in files]
    records = []
    for path in sorted(paths):
        raw, relative = path.read_bytes(), path.relative_to(repository).as_posix()
        if commit and subprocess.check_output(["git", "show", commit + ":" + relative], cwd=repository) != raw:
            raise ValueError("qualification input differs from frozen commit: " + relative)
        records.append({"path": relative, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    boundary = parser.add_mutually_exclusive_group(required=True)
    boundary.add_argument("--development", action="store_true")
    boundary.add_argument("--source-commit")
    args = parser.parse_args()
    package, repository = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
    commit = args.source_commit
    source, original = inventory(package, repository, commit), verify_source()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    os.environ["HEPTA_TRIAL_CASES"] = str(root / "cases")
    write = lambda name, value: (root / name).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")
    write("START.json", {"source_commit": commit, "development_only": args.development, "source_files": source})
    log = io.StringIO()
    started, cpu, child_before = time.perf_counter(), time.process_time(), os.times()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(test_trial_owner.TrialOwnerTests))
    child_after = os.times()
    unchanged = inventory(package, repository, commit) == source
    verify_source()
    summary = {"schema": "hepta.learning-trial-ledger-qualification.v1", "source_commit": commit,
        "development_only": args.development, "source_files": source, "original_source": original,
        "source_unchanged": unchanged, "python": platform.python_version(), "numpy": np.__version__,
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "skipped": len(result.skipped), "passed": result.wasSuccessful() and unchanged,
        "wall_seconds": time.perf_counter() - started, "parent_cpu_seconds": time.process_time() - cpu,
        "child_cpu_seconds": child_after.children_user + child_after.children_system - child_before.children_user - child_before.children_system,
        "scope": "bounded trusted-host accounting on the original owner; original candidate producer and actual native primitives",
        "independent_evaluator_credentials": False, "total_compute_metered": False,
        "production_installed": False, "native_owner": False, "rsi_claim": False}
    write("SUMMARY.json", summary)
    (root / "TESTS.log").write_text(log.getvalue())
    files = [{"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in sorted(root.rglob("*")) if path.is_file()]
    write("MANIFEST.json", {"schema": "hepta.learning-trial-ledger-artifacts.v1", "files": files})
    print(log.getvalue(), end="")
    print(json.dumps({key: summary[key] for key in ("source_commit", "development_only", "tests_run", "passed", "wall_seconds")}))
    raise SystemExit(0 if summary["passed"] else 1)


if __name__ == "__main__":
    main()
