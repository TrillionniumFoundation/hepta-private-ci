"""A single root-frozen Colab-compatible four-head run; never installs or retries."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import time
import traceback

PYTHON = "/usr/bin/python3.13"
PROTOCOL_SHA256 = "73a547868ab00cb90ae4309c3fedfe05248fc506e9369dc6c90c7dedac6c4881"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def execute(source_commit):
    if re.fullmatch("[0-9a-f]{40}", source_commit) is None:
        raise ValueError("Immutable root source commit required")
    base = Path(__file__).resolve().parent
    execution, output = base / "execution_v1", base / "results_v1"
    execution.mkdir(exist_ok=False)
    now = lambda: datetime.now(timezone.utc).isoformat()
    clock, usage = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    save(
        execution / "CLAIM.json",
        {
            "utc": now(),
            "pid": os.getpid(),
            "source_commit": source_commit,
            "automatic_retry": False,
        },
    )
    result = {
        "complete": False,
        "source_commit": source_commit,
        "started_utc": now(),
        "child_exit_code": None,
        "fatal": None,
        "timed_out": False,
    }
    child, bindings = None, {}
    try:
        if output.exists():
            raise ValueError("Fixed scientific results namespace already exists")
        protocol_path = base / "PROTOCOL.json"
        if sha(protocol_path) != PROTOCOL_SHA256:
            raise ValueError("Protocol identity differs")
        protocol = json.loads(protocol_path.read_text())
        bindings = {
            base / name: info["sha256"]
            for name, info in protocol["source_files"].items()
        }
        bindings[protocol_path] = PROTOCOL_SHA256
        bindings[Path(__file__).resolve()] = sha(Path(__file__).resolve())
        if any(sha(path) != digest for path, digest in bindings.items()):
            raise ValueError("Frozen scientific bytes differ")
        if (
            platform.python_version() != "3.13.18"
            or Path(sys.executable).resolve() != Path(PYTHON).resolve()
        ):
            raise ValueError("Registered Python executable/version unavailable")
        inherited = {
            "cpu": resource.getrlimit(resource.RLIMIT_CPU),
            "address_space": resource.getrlimit(resource.RLIMIT_AS),
        }
        for name, target in (("cpu", 60), ("address_space", 536870912)):
            if any(
                value != resource.RLIM_INFINITY and value < target
                for value in inherited[name]
            ):
                raise ValueError("Cannot relax inherited " + name + " limit")
        binding_path = execution / "EXECUTION_BINDING.json"
        save(
            binding_path,
            {
                "source_commit": source_commit,
                "protocol_sha256": PROTOCOL_SHA256,
                "python": "3.13.18",
                "package_policy": protocol["runtime"],
            },
        )
        command = [
            PYTHON,
            "-B",
            "-u",
            str(base / "verify.py"),
            "--source-commit",
            source_commit,
            "--execution-binding",
            str(binding_path),
            "--output",
            str(output),
        ]
        environment = dict(os.environ)
        for key in (
            "OMP_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS",
            "NUMEXPR_NUM_THREADS",
            "BLIS_NUM_THREADS",
        ):
            environment[key] = "1"
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        environment.pop("PYTHONPATH", None)
        save(
            execution / "START.json",
            {
                "utc": now(),
                "command": command,
                "source_sha256": {
                    str(path): digest for path, digest in bindings.items()
                },
                "inherited_limits": inherited,
                "limits": {
                    "wall_seconds": 90,
                    "cpu_seconds": 60,
                    "address_space_bytes": 536870912,
                    "blas_threads": 1,
                },
            },
        )

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
            resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))

        with (
            (execution / "STDOUT.raw.txt").open("x") as out,
            (execution / "STDERR.raw.txt").open("x") as err,
        ):
            child = subprocess.Popen(
                command, env=environment, stdout=out, stderr=err, preexec_fn=limits
            )
            save(execution / "DISPATCH.json", {"utc": now(), "pid": child.pid})
            try:
                result["child_exit_code"] = child.wait(
                    timeout=max(0.01, 90 - (time.perf_counter() - clock))
                )
            except subprocess.TimeoutExpired:
                child.kill()
                result["child_exit_code"] = child.wait(timeout=5)
                result["timed_out"] = True
            for handle in (out, err):
                handle.flush()
                os.fsync(handle.fileno())
        result_path = output / "RESULT.json"
        scientific = json.loads(result_path.read_text()) if result_path.exists() else {}
        result["result_sha256"] = sha(result_path) if result_path.exists() else None
        result["complete"] = bool(
            scientific.get("passed") is True
            and scientific.get("observed") == protocol["expected"]
            and len(scientific.get("completed_fits", [])) == 4
            and result["child_exit_code"] == 0
            and not result["timed_out"]
            and time.perf_counter() - clock <= 90
        )
    except BaseException:
        result["fatal"] = traceback.format_exc()
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            result["cleanup_exit_code"] = child.wait(timeout=5)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        unchanged = bool(bindings) and all(
            path.is_file() and sha(path) == digest for path, digest in bindings.items()
        )
        result.update(
            source_unchanged=unchanged,
            ended_utc=now(),
            wall_seconds=time.perf_counter() - clock,
            child_user_cpu_seconds=after.ru_utime - usage.ru_utime,
            child_system_cpu_seconds=after.ru_stime - usage.ru_stime,
            child_peak_rss_kib=after.ru_maxrss,
        )
        if not unchanged:
            result["complete"] = False
        result["artifacts"] = (
            [
                {
                    "path": str(path.relative_to(base)),
                    "bytes": path.stat().st_size,
                    "sha256": sha(path),
                }
                for path in sorted(output.rglob("*"))
                if path.is_file()
            ]
            if output.exists()
            else []
        )
        result.update(ended_utc=now(), wall_seconds=time.perf_counter() - clock)
        result["complete"] = bool(
            result["complete"]
            and result["fatal"] is None
            and result["source_unchanged"]
            and result["child_exit_code"] == 0
            and not result["timed_out"]
            and result["wall_seconds"] <= 90
        )
        save(execution / "END.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    raise SystemExit(execute(parser.parse_args().source_commit))
