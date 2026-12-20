"""Record one explicitly authorized HOLD stage without chaining later stages."""

import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HELPERS = Path("research/seven_cell_audit_20261220_continuation/calibrated_owner")
RESULTS = {
    "prepare": "INDEX.json",
    "evaluate": "EVALUATION.json",
    "admit": "ADMISSION.json",
    "cold": "COLD_REQUESTS.json",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path, pin):
    if len(pin) != 64 or any(c not in "0123456789abcdef" for c in pin):
        raise ValueError("canonical external SHA256 required")
    if sha(path) != pin:
        raise ValueError("external pin mismatch: " + str(path))
    return json.loads(path.read_text())


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def check_sources(frozen, source):
    if type(source) is not dict or not source:
        raise ValueError("nonempty source mapping required")
    paths = {
        str(p.relative_to(frozen))
        for name in ("hepta_cells", "hepta_pred1")
        for p in (frozen / "scripts" / name).glob("*.py")
    }
    paths |= {str(p.relative_to(frozen)) for p in (frozen / HELPERS).glob("*.py")}
    paths |= {str(HELPERS / name) for name in ("protocol.json", "CONTRACT.md")}
    if set(source) != paths:
        raise ValueError("freeze does not cover the exact owner source closure")
    actual = {}
    for name, expected in source.items():
        path = (frozen / name).resolve()
        if not path.is_relative_to(frozen) or sha(path) != expected:
            raise ValueError("frozen source changed: " + name)
        actual[name] = expected
    return hashlib.sha256(
        json.dumps(actual, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def launch(args):
    frozen, output, folder = (
        p.resolve() for p in (args.frozen, args.output, args.launch_dir)
    )
    if output.is_relative_to(frozen):
        raise ValueError("stage output must be outside the frozen source tree")
    if folder.is_relative_to(frozen) or folder.is_relative_to(output):
        raise ValueError(
            "launch evidence must be outside frozen source and stage output"
        )
    folder.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    script = Path(__file__).resolve()
    record = {
        "schema": "hepta.independent-hold-stage-launch.v1",
        "stage": args.stage,
        "mode": "fixture-hold",
        "started_utc": datetime.now(UTC).isoformat(),
        "launcher_path": str(script),
        "launcher_sha256": sha(script),
        "source_freeze_path": str(args.freeze.resolve()),
        "source_freeze_sha256": args.freeze_sha256,
        "frozen_tree": str(frozen),
        "output": str(output),
        "external_inputs": {
            "index_sha256": args.index_sha256,
            "evaluation_sha256": args.evaluation_sha256,
            "admission_sha256": args.admission_sha256,
        },
        "child_pid": None,
        "exit_code": None,
        "timed_out": False,
        "source_unchanged_after": False,
        "result_sha256": None,
    }
    write(folder / "LAUNCH_ATTEMPT.json", record)
    source, process, cpu_before = None, None, None
    try:
        freeze = read(args.freeze, args.freeze_sha256)
        source = freeze["source"]
        record["source_commit"] = freeze["source_commit"]
        record["source_files"] = len(source)
        record["source_mapping_digest_before"] = check_sources(frozen, source)
        expected = {
            "prepare": (False, False, False),
            "evaluate": (True, False, False),
            "admit": (True, True, False),
            "cold": (True, False, True),
        }[args.stage]
        pins = (args.index_sha256, args.evaluation_sha256, args.admission_sha256)
        if tuple(pin is not None for pin in pins) != expected:
            raise ValueError("this stage requires its exact independent input pins")
        if args.stage == "prepare":
            if output.exists():
                raise ValueError("prepare requires a new output directory")
        elif not output.is_dir():
            raise ValueError("retained prepared output is required")
        if (output / RESULTS[args.stage]).exists():
            raise ValueError(
                "stage already has a result; use no overwrite or automatic retry"
            )
        for name, pin in zip(("INDEX.json", "EVALUATION.json", "ADMISSION.json"), pins):
            if pin is not None:
                item = read(output / name, pin)
                if name == "INDEX.json" and item["mode"] != "fixture-hold":
                    raise ValueError(
                        "this recorder only executes the fixed HOLD fixture"
                    )
        argv = [
            sys.executable,
            "-B",
            str(frozen / HELPERS / "run.py"),
            args.stage,
            "--output",
            str(output),
        ]
        if args.stage == "prepare":
            argv += ["--mode", "fixture-hold"]
        for flag, pin in zip(
            ("--index-sha256", "--evaluation-sha256", "--admission-sha256"), pins
        ):
            if pin is not None:
                argv += [flag, pin]
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(frozen / "scripts")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        threads = {
            name: "1"
            for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
        }
        environment.update(threads)
        record.update(
            argv=argv,
            cwd=str(frozen),
            pythonpath=environment["PYTHONPATH"],
            timeout_seconds=args.timeout_seconds,
            thread_environment=threads,
        )
        with (
            (folder / "stdout.log").open("xb") as stdout,
            (folder / "stderr.log").open("xb") as stderr,
        ):
            cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN)
            process = subprocess.Popen(
                argv, cwd=frozen, env=environment, stdout=stdout, stderr=stderr
            )
            record["child_pid"] = process.pid
            try:
                record["exit_code"] = process.wait(timeout=args.timeout_seconds)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                process.kill()
                record["exit_code"] = process.wait()
                raise TimeoutError(
                    "single HOLD stage exceeded its recorded timeout"
                ) from None
        if record["exit_code"] != 0:
            raise RuntimeError(
                "stage exited with nonzero status; output and logs retained"
            )
        path = output / RESULTS[args.stage]
        record["result_sha256"] = sha(path)
        record["result_file"] = str(path)
        if (
            args.stage == "prepare"
            and read(path, record["result_sha256"])["mode"] != "fixture-hold"
        ):
            raise ValueError("prepared output has a different fixture mode")
        record["status"] = "PASS"
    except BaseException as error:  # noqa: BLE001 -- retain failure and interrupt receipts.
        record["status"] = "FAIL"
        record["error"] = f"{type(error).__name__}: {error}"
        if process is not None and process.poll() is None:
            process.kill()
            record["exit_code"] = process.wait()
    finally:
        if cpu_before is not None:
            cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
            record["child_cpu_user_seconds"] = cpu_after.ru_utime - cpu_before.ru_utime
            record["child_cpu_system_seconds"] = (
                cpu_after.ru_stime - cpu_before.ru_stime
            )
            record["child_cpu_seconds"] = (
                record["child_cpu_user_seconds"] + record["child_cpu_system_seconds"]
            )
            record["child_cpu_method"] = (
                "single child RUSAGE_CHILDREN delta, sampled before Popen and after wait"
            )
        try:
            read(args.freeze, args.freeze_sha256)
            for name, pin in zip(
                ("INDEX.json", "EVALUATION.json", "ADMISSION.json"),
                record["external_inputs"].values(),
            ):
                if pin is not None:
                    read(output / name, pin)
            record["inputs_unchanged_after"] = True
            if source is not None:
                record["source_mapping_digest_after"] = check_sources(frozen, source)
                record["source_unchanged_after"] = record[
                    "source_mapping_digest_after"
                ] == record.get("source_mapping_digest_before")
            record["launcher_sha256_after"] = sha(script)
            if (
                not record["source_unchanged_after"]
                or sha(script) != record["launcher_sha256"]
            ):
                raise ValueError(
                    "source freeze or launch recorder changed during the stage"
                )
        except Exception as error:  # noqa: BLE001 -- preserve the original launch result.
            record["status"] = "FAIL"
            record["postcheck_error"] = f"{type(error).__name__}: {error}"
        for name in ("stdout", "stderr"):
            path = folder / (name + ".log")
            record[name + "_sha256"] = sha(path) if path.exists() else None
        record["ended_utc"] = datetime.now(UTC).isoformat()
        record["wall_seconds"] = time.perf_counter() - started
        write(folder / "LAUNCH.json", record)
    print(
        json.dumps(
            {
                "status": record["status"],
                "stage": args.stage,
                "launch_sha256": sha(folder / "LAUNCH.json"),
                "result_sha256": record["result_sha256"],
                "error": record.get("error"),
                "postcheck_error": record.get("postcheck_error"),
            },
            sort_keys=True,
        )
    )
    return int(record["status"] != "PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=tuple(RESULTS))
    for flag in ("frozen", "freeze", "output", "launch-dir"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--index-sha256")
    parser.add_argument("--evaluation-sha256")
    parser.add_argument("--admission-sha256")
    parser.add_argument("--timeout-seconds", type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.timeout_seconds <= 600:
        parser.error("bounded timeout between 1 and 600 seconds required")
    return launch(args)


if __name__ == "__main__":
    raise SystemExit(main())
