"""Exclusive, bounded execution wrapper for the already published critic source."""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    execution = Path(__file__).resolve().parent
    binding_bytes = (execution / "WRAPPER_BINDING.json").read_bytes()
    binding = json.loads(binding_bytes)
    claimed = datetime.now(timezone.utc).isoformat()
    write_json(execution / "CLAIM.json", {
        "source_commit": binding["source_commit"], "created_utc": claimed,
        "wrapper_binding_sha256": hashlib.sha256(binding_bytes).hexdigest(),
        "rule": "This claim is never cleared or reused, including preflight failure.",
    })
    source, output = Path(binding["source_directory"]), Path(binding["result_directory"])
    started = time.perf_counter()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    actual_exit, timed_out, child_started, fatal, science = None, False, False, None, {}
    before, after, source_unchanged = {}, {}, False
    process = None
    command = [binding["python_executable"], "-B", str(source / "verify.py"),
               "--output", str(output), "--source-commit", binding["source_commit"]]
    code = 126
    try:
        if binding["source_commit"] != "164420a1b78105d4c13db4848cb69c7a817e48fb":
            raise ValueError("The exact reviewed scientific commit is required")
        if digest(Path(__file__)) != binding["wrapper_sha256"]:
            raise ValueError("The reviewed execution wrapper differs")
        if (Path(sys.executable).resolve() != Path(binding["python_executable"]).resolve()
                or platform.python_version() != "3.12.16"
                or importlib.metadata.version("numpy") != "2.3.5"):
            raise ValueError("The exact local Python/NumPy environment is required")
        if output.exists():
            raise FileExistsError("Scientific output already exists; no retry or overwrite")
        for name, identity in binding["source_files"].items():
            data = (source / name).read_bytes()
            actual = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                      "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}
            before[name] = actual
            if actual != identity:
                raise ValueError("Published source/dependency identity differs: " + name)
        limits = binding["limits"]
        if limits != {"wall_seconds": 90, "cpu_seconds": 60, "address_space_bytes": 1073741824}:
            raise ValueError("The registered outer resource limits differ")
        environment = os.environ.copy()
        environment.update(binding["thread_environment"])
        environment["PYTHONDONTWRITEBYTECODE"] = "1"

        def restrict():
            resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
            resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))

        write_json(execution / "START.json", {
            "source_commit": binding["source_commit"], "started_utc": datetime.now(timezone.utc).isoformat(),
            "command": command, "cwd": str(source), "source_before": before,
            "limits": limits, "thread_environment": binding["thread_environment"],
            "python": platform.python_version(), "numpy": importlib.metadata.version("numpy"),
            "peer_review_blob": binding["peer_review_blob"],
        })
        with (execution / "STDOUT.raw.txt").open("xb") as stdout, (execution / "STDERR.raw.txt").open("xb") as stderr:
            process = subprocess.Popen(command, cwd=source, env=environment,
                                       stdout=stdout, stderr=stderr, preexec_fn=restrict)
            child_started = True
            try:
                actual_exit = process.wait(timeout=90)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                actual_exit = process.wait()
        code = 124 if timed_out else (128 - actual_exit if actual_exit < 0 else actual_exit)
        if (output / "RESULT.json").is_file():
            science = json.loads((output / "RESULT.json").read_text())
        if code == 0 and not (science.get("complete") is True and science.get("checks") == 1048
                              and science.get("source_commit") == binding["source_commit"]):
            code = 125
    except BaseException:
        fatal = traceback.format_exc()
        if process is not None and process.poll() is None:
            process.kill()
            actual_exit = process.wait()
        code = 126
    finally:
        for name in binding["source_files"]:
            path = source / name
            after[name] = digest(path) if path.is_file() else None
        source_unchanged = after == {name: row["sha256"] for name, row in binding["source_files"].items()}
        wrapper_unchanged = (digest(Path(__file__)) == binding["wrapper_sha256"]
                             and (execution / "WRAPPER_BINDING.json").read_bytes() == binding_bytes)
        if not source_unchanged or not wrapper_unchanged:
            code = 125
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        end = {
            "source_commit": binding["source_commit"], "claimed_utc": claimed,
            "completed_utc": datetime.now(timezone.utc).isoformat(), "command": command,
            "child_started": child_started, "actual_child_exit_code": actual_exit,
            "wrapper_exit_code": code, "timed_out": timed_out, "fatal": fatal,
            "wall_seconds": time.perf_counter() - started,
            "child_user_cpu_seconds": child_after.ru_utime - child_before.ru_utime,
            "child_system_cpu_seconds": child_after.ru_stime - child_before.ru_stime,
            "child_peak_rss_kib": child_after.ru_maxrss,
            "source_unchanged": source_unchanged, "wrapper_unchanged": wrapper_unchanged,
            "source_after_sha256": after, "scientific_complete": science.get("complete"),
            "scientific_checks": science.get("checks"),
        }
        write_json(execution / "END.json", end)
        files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": digest(p)}
                 for p in sorted(execution.iterdir()) if p.is_file()]
        write_json(execution / "artifact-manifest.json", {"wrapper_exit_code": code, "files": files})
        print(json.dumps(end, allow_nan=False), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
