"""Standard-library supervisor for exactly one frozen qualification process."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


SOURCE_COMMIT = "9ee3c96ff5904a0eb5193ba62563c4c5b58f9445"
RELATIVE = Path("research/pft_boundary_solver_20261214/continuation_20261227_c1ae/protected_matrix_free")
EXPECTED = {
    "PROTOCOL.json": "9dfd10681d08b4a4ff32efe0f923e27e44b96aeacd5aa4ffb2b5380ff86b45b9",
    "adapter.py": "b60e62ffa1d9b08eb85aeaefebe82c57ab0b9b7bf0576ac7cb4df7d3515134a4",
    "audit.py": "abc4cfe356783c8b27e510fea8e9f8fc7b7f8cf24acbcc28304bfa8834ee1c3e",
    "qualify.py": "523623946d76adc233f443b1940879f4071f1dca48ff9e4fb09cf3a223f6f2e7",
    "solver.py": "5cbfd2705a46a503061c786703c105a7204a53aeb12949293d230d83a6fe5e86",
}
FIXTURE_RELATIVE = RELATIVE.parent / "nonlinear/NONLINEAR_FIXTURES.json"
FIXTURE_HASH = "edb00004d83088a5d86f6d4fce25ee28952848c04842421ab5af69825cef6297"


def utc():
    return datetime.now(timezone.utc).isoformat()


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def write_new(path, raw):
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo_root.resolve()
    root = repo / RELATIVE
    output = root / "execution_v2"
    # This exclusive directory creation is also the single-launch guard.
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    receipt = {
        "schema": "hepta.pft.protected-matrix-free-external-supervisor.v1",
        "execution_version": "v2",
        "scientific_attempt_sequence_index": 2,
        "predecessor_execution": "execution_v1",
        "predecessor_source_commit": "c44d85c5fbc85df8d17e4d86fff071e0f9d00b48",
        "predecessor_status": "failed final JSON serialization; no persisted scientific result",
        "same_case_replay_after_encoding_repair": True,
        "source_commit": SOURCE_COMMIT,
        "started_utc": utc(),
        "launch_count": 0,
        "runtime": "local Linux",
        "staging": {},
        "source_files": {},
        "error": None,
    }
    staged_sources = output / "staged_sources"
    staged_inputs = output / "staged_inputs"
    staged_sources.mkdir()
    staged_inputs.mkdir()
    staging_started = time.perf_counter()
    components = {"git_blob_reads": 0.0, "working_reads": 0.0, "sha256": 0.0, "write_fsync": 0.0}
    files = dict(EXPECTED)
    try:
        for name, expected in files.items():
            t0 = time.perf_counter()
            committed = subprocess.check_output(
                ["git", "show", SOURCE_COMMIT + ":" + (RELATIVE / name).as_posix()],
                cwd=repo,
            )
            components["git_blob_reads"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            current = (root / name).read_bytes()
            components["working_reads"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            actual = hashlib.sha256(committed).hexdigest()
            components["sha256"] += time.perf_counter() - t0
            if current != committed or actual != expected:
                raise ValueError("frozen source-byte mismatch: " + name)
            t0 = time.perf_counter()
            write_new(staged_sources / name, committed)
            (staged_sources / name).chmod(0o444)
            components["write_fsync"] += time.perf_counter() - t0
            receipt["source_files"][name] = {"bytes": len(committed), "sha256": actual}

        t0 = time.perf_counter()
        fixture = subprocess.check_output(
            ["git", "show", SOURCE_COMMIT + ":" + FIXTURE_RELATIVE.as_posix()],
            cwd=repo,
        )
        components["git_blob_reads"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        current_fixture = (repo / FIXTURE_RELATIVE).read_bytes()
        components["working_reads"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        fixture_hash = hashlib.sha256(fixture).hexdigest()
        components["sha256"] += time.perf_counter() - t0
        if fixture != current_fixture or fixture_hash != FIXTURE_HASH:
            raise ValueError("frozen inherited fixture mismatch")
        t0 = time.perf_counter()
        write_new(staged_inputs / "NONLINEAR_FIXTURES.json", fixture)
        (staged_inputs / "NONLINEAR_FIXTURES.json").chmod(0o444)
        components["write_fsync"] += time.perf_counter() - t0
        receipt["fixture"] = {"bytes": len(fixture), "sha256": fixture_hash}
        manifest = {
            "authorization": "GO_PROTECTED_MATRIX_FREE_V1",
            "execution_version": "v2",
            "explicit_go": "GO_PROTECTED_MATRIX_FREE_V2",
            "gate_note": "The unchanged scientific protocol requires the V1 gate literal; explicit parent authorization is GO v2 for this repaired source commit.",
            "predecessor_execution": "execution_v1",
            "same_case_replay_after_encoding_repair": True,
            "source_commit": SOURCE_COMMIT,
            "protocol_sha256": EXPECTED["PROTOCOL.json"],
            "files": EXPECTED,
        }
        write_new(output / "GO_MANIFEST.json", encode(manifest))
        supervisor_bytes = Path(__file__).read_bytes()
        write_new(output / "SUPERVISOR.py", supervisor_bytes)
        receipt["supervisor_sha256"] = hashlib.sha256(supervisor_bytes).hexdigest()
        receipt["staging"] = {
            "total_wall_seconds": time.perf_counter() - staging_started,
            "component_wall_seconds": components,
            "source_and_input_bytes": sum(row["bytes"] for row in receipt["source_files"].values()) + len(fixture),
            "note": "Total is inclusive of the separately listed components and metadata writes.",
        }
        command = [
            sys.executable, "staged_sources/qualify.py",
            "--authorization-manifest", "GO_MANIFEST.json",
            "--output-dir", "outputs",
            "--fixture", "staged_inputs/NONLINEAR_FIXTURES.json",
            "--runtime-label", "local",
        ]
        thread_environment = {
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "VECLIB_MAXIMUM_THREADS": "1",
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        environment = os.environ.copy()
        environment.update(thread_environment)
        receipt["relative_arguments"] = command[1:]
        receipt["launcher_python_version"] = sys.version
        receipt["thread_environment"] = thread_environment
        child_usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        child_started = time.perf_counter()
        receipt["process_started_utc"] = utc()
        with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=output, env=environment, stdout=stdout, stderr=stderr)
            receipt["launch_count"] = 1
            receipt["child_pid"] = child.pid
            return_code = child.wait()
        child_finished = time.perf_counter()
        child_usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["process_finished_utc"] = utc()
        receipt["process_start_to_exit_wall_seconds"] = child_finished - child_started
        receipt["return_code"] = return_code
        receipt["child_user_cpu_seconds"] = child_usage_after.ru_utime - child_usage_before.ru_utime
        receipt["child_system_cpu_seconds"] = child_usage_after.ru_stime - child_usage_before.ru_stime
        receipt["children_peak_rss_kib_after_run"] = child_usage_after.ru_maxrss
        receipt["children_rss_scope"] = "Cumulative children maximum includes staging git processes; the child's own internal MEASURE reports its process peak."
        post_hash_started = time.perf_counter()
        artifacts = {}
        for path in sorted(output.rglob("*")):
            if path.is_file():
                raw = path.read_bytes()
                artifacts[path.relative_to(output).as_posix()] = {
                    "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()
                }
        receipt["artifacts"] = artifacts
        receipt["postrun_artifact_hash_wall_seconds"] = time.perf_counter() - post_hash_started
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        receipt.setdefault("return_code", None)
    finally:
        receipt["supervisor_wall_through_receipt_preparation_seconds"] = time.perf_counter() - started
        receipt["finished_utc"] = utc()
        receipt["scope"] = {
            "included": "Frozen source/input Git reads, working-byte comparisons, hashing, staging, GO creation, one child launch-to-exit, stdout/stderr and postrun artifact hashing.",
            "excluded": "Supervisor interpreter startup and this receipt's own final serialization/write. Preliminary interactive source review was separate and not timed by this supervisor.",
            "rerun_policy": "No automatic retry or source/target/threshold modification.",
        }
        write_new(output / "SUPERVISOR_RECEIPT.json", encode(receipt))
        print(json.dumps({
            "launch_count": receipt["launch_count"],
            "return_code": receipt.get("return_code"),
            "error": receipt["error"],
            "source_commit": SOURCE_COMMIT,
        }, sort_keys=True))
    return 0 if receipt["error"] is None and receipt.get("return_code") == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
