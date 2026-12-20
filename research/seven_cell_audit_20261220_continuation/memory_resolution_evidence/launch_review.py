"""Execute the pinned read-only checker once and retain its complete launch."""

import datetime
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def main():
    task = Path(__file__).resolve().parent
    science = task.parent / "memory_resolution"
    output = task / "review-v1"
    source = output / "checker_source/verify_retained.py"
    freeze_path = output / "CHECKER_FREEZE.json"
    freeze_pin = "e8db77b02c2ab729f071649868d7490252da14c85033959a5845617705d95189"
    if digest(freeze_path) != freeze_pin:
        raise ValueError("external checker freeze differs")
    freeze = json.loads(freeze_path.read_bytes())
    manifest = science / "source-v1/SOURCE_MANIFEST.json"
    pins = science / "ROOT_RESULT_PINS.json"
    expected = {
        source: freeze["checker_sha256"],
        freeze_path: freeze_pin,
        manifest: freeze["source_manifest_sha256"],
        pins: freeze["external_root_result_pins_sha256"],
    }
    if any(digest(path) != pin for path, pin in expected.items()):
        raise ValueError("source or external inputs differ before review")
    command = [
        sys.executable,
        "-B",
        str(source),
        "--root",
        str(science / "result-v1"),
        "--source-root",
        str(science / "source-v1/source"),
        "--manifest",
        str(manifest),
        "--source-pin",
        expected[manifest],
        "--pins",
        str(pins),
        "--pins-sha256",
        expected[pins],
        "--output",
        str(output / "result"),
    ]
    record = {
        "schema": "hepta.memory-resolution.readonly-launch.v1",
        "status": "STARTED",
        "argv": command,
        "utc_start": datetime.datetime.now(datetime.UTC).isoformat(),
        "launcher_sha256": digest(Path(__file__).resolve()),
        "pinned_inputs": {str(path): pin for path, pin in expected.items()},
        "automatic_retry": False,
        "new_native_calls": 0,
        "new_labels": 0,
    }
    save(output / "LAUNCH_STARTED.json", record)
    started = time.perf_counter_ns()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    environment = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
    )
    with (
        (output / "stdout.txt").open("x") as stdout,
        (output / "stderr.txt").open("x") as stderr,
    ):
        result = subprocess.run(
            command, stdout=stdout, stderr=stderr, env=environment, check=False
        )
    final_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    unchanged = {str(path): digest(path) == pin for path, pin in expected.items()}
    record.update(
        status="PASS" if result.returncode == 0 and all(unchanged.values()) else "FAIL",
        returncode=result.returncode,
        utc_end=datetime.datetime.now(datetime.UTC).isoformat(),
        wall_ns=time.perf_counter_ns() - started,
        child_user_cpu_seconds=final_usage.ru_utime - usage.ru_utime,
        child_system_cpu_seconds=final_usage.ru_stime - usage.ru_stime,
        pinned_inputs_unchanged=unchanged,
    )
    save(output / "LAUNCH.json", record)
    if record["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
