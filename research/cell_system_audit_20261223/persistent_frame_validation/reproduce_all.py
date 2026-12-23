"""Reproduce the regression and real-library lifecycle qualification in new output."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

BASE = "cbae9bf26407225452148539dc1cacf6b4ceea1c"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repository, build, output = (
        p.resolve() for p in (args.repository, args.build, args.output)
    )
    output.mkdir(parents=True, exist_ok=False)
    fixture = (
        repository
        / "research/cell_biomimetic_20261221/continuation_v2/persistent_memory"
    )
    records = []

    def execute(name, command, expected=0, cwd=repository, pythonpath=None):
        env = dict(os.environ)
        if pythonpath is not None:
            env["PYTHONPATH"] = str(pythonpath)
        started = time.perf_counter_ns()
        process = subprocess.run(
            command, cwd=cwd, env=env, text=True, capture_output=True
        )
        (output / (name + ".stdout")).write_text(process.stdout)
        (output / (name + ".stderr")).write_text(process.stderr)
        records.append(
            dict(
                name=name,
                argv=[str(p) for p in command],
                exit_code=process.returncode,
                expected_exit_code=expected,
                wall_ns=time.perf_counter_ns() - started,
            )
        )
        (output / "EXECUTION.json").write_text(json.dumps(records, indent=2) + "\n")
        if process.returncode != expected:
            raise AssertionError(name + " returned an unexpected exit status")
        return process

    baseline = output / "baseline" / "hepta_cells"
    baseline.mkdir(parents=True)
    for name in (
        "__init__.py",
        "component_types.py",
        "test_native_persistent_semantics.py",
    ):
        shutil.copyfile(repository / "scripts/hepta_cells" / name, baseline / name)
    old_runtime = subprocess.check_output(
        ["git", "show", BASE + ":scripts/hepta_cells/native_persistent_runtime.py"],
        cwd=repository,
    )
    (baseline / "native_persistent_runtime.py").write_bytes(old_runtime)
    old = execute(
        "baseline_expected_failure",
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "hepta_cells.test_native_persistent_semantics",
        ],
        expected=1,
        cwd=baseline.parent,
        pythonpath=baseline.parent,
    )
    assert "Ran 3 tests" in old.stderr and "FAILED (failures=16)" in old.stderr
    execute(
        "patched_unittests",
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "hepta_cells.test_native_persistent_semantics",
            "hepta_cells.test_native_persistent_contract",
        ],
        pythonpath=repository / "scripts",
    )
    execute(
        "native_qualification",
        [
            sys.executable,
            "-B",
            fixture / "verify_native.py",
            "--build",
            build,
            "--output",
            output / "native",
        ],
    )
    for phase, expected in (
        ("live", 0),
        ("cold", 0),
        ("pending-kill", 79),
        ("pending-cold", 0),
    ):
        execute(
            "owner_" + phase,
            [
                sys.executable,
                "-B",
                fixture / "verify_owner.py",
                "--phase",
                phase,
                "--build",
                build,
                "--numeric-evidence",
                output / "native",
                "--evidence",
                output / "owner",
            ],
            expected=expected,
        )
    execute(
        "independent_owner_check",
        [
            sys.executable,
            "-B",
            fixture / "check_owner_evidence.py",
            "--evidence",
            output / "owner",
            "--output",
            output / "INDEPENDENT_OWNER_CHECK.json",
        ],
    )
    execute(
        "fault_owner",
        [
            sys.executable,
            "-B",
            Path(__file__).with_name("reproduce_fault_owner.py"),
            "--repository",
            repository,
            "--build",
            build,
            "--output",
            output / "fault_owner",
        ],
    )
    report = dict(
        status="PASS",
        source_commit=BASE,
        runtime_before_sha256=hashlib.sha256(old_runtime).hexdigest(),
        runtime_after_sha256=hashlib.sha256(
            (
                repository / "scripts/hepta_cells/native_persistent_runtime.py"
            ).read_bytes()
        ).hexdigest(),
        test_sha256=hashlib.sha256(
            (
                repository / "scripts/hepta_cells/test_native_persistent_semantics.py"
            ).read_bytes()
        ).hexdigest(),
        library_sha256=hashlib.sha256(
            (build / "libcell_persistent_register_q24.so").read_bytes()
        ).hexdigest(),
        baseline_failing_subtests=16,
        patched_unit_tests=7,
        owner_process_exits=[0, 0, 79, 0],
        scope="bounded native memory and research SQLite lifecycle only; no production/learning/RSI claim",
    )
    (output / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
