"""Execute the root-frozen direct CE/logmoment profile once with external process limits."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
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

PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"
PROTOCOL_SHA256 = "482a63e46b53fe3a3660971c809698535d64ebfefc0f357408535c509f47bcac"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(obj, indent=2, allow_nan=False)+"\n")
        stream.flush()
        os.fsync(stream.fileno())


def execute(source_commit):
    if re.fullmatch("[0-9a-f]{40}", source_commit) is None:
        raise ValueError("An immutable root source commit is required")
    base = Path(__file__).resolve().parent
    receipts, output = base/"execution_v1", base/"results_v1"
    receipts.mkdir(exist_ok=False)
    clock, usage = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    now = lambda: datetime.now(timezone.utc).isoformat()
    save(receipts/"CLAIM.json", {"utc": now(), "pid": os.getpid(),
                               "source_commit": source_commit, "automatic_retry": False})
    result = {"complete": False, "source_commit": source_commit, "started_utc": now(),
              "child_exit_code": None, "fatal": None, "timed_out": False,
              "model_calls": 0, "fit_calls": 0, "content_reads": 0}
    child, bindings = None, {}
    try:
        if output.exists():
            raise ValueError("The fixed results namespace already exists")
        protocol_path = base/"PROTOCOL.json"
        if sha(protocol_path) != PROTOCOL_SHA256:
            raise ValueError("Protocol identity changed")
        protocol = json.loads(protocol_path.read_text())
        bindings = {base/name: digest for name, digest in protocol["source_sha256"].items()}
        bindings[protocol_path] = PROTOCOL_SHA256
        bindings[Path(__file__).resolve()] = sha(Path(__file__).resolve())
        if any(sha(path) != digest for path, digest in bindings.items()):
            raise ValueError("Science source readback differs")
        if (platform.python_version() != "3.12.16" or
                importlib.metadata.version("mpmath") != "1.3.0" or
                Path(sys.executable).resolve() != Path(PYTHON).resolve()):
            raise ValueError("Pinned numerical environment unavailable")
        command = [PYTHON, "-B", str(base/"verify.py"), "--protocol", str(protocol_path),
                   "--protocol-sha256", PROTOCOL_SHA256, "--source-commit", source_commit,
                   "--output", str(output)]
        environment = dict(os.environ)
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            environment[key] = "1"
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        save(receipts/"START.json",
             {"utc": now(), "command": command, "source_commit": source_commit,
              "source_sha256": {str(p): d for p, d in bindings.items()},
              "limits": {"wall_seconds": 90, "cpu_seconds": 60,
                         "address_space_bytes": 536870912, "blas_threads": 1}})
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
            resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        with (receipts/"STDOUT.raw.txt").open("x") as out, (receipts/"STDERR.raw.txt").open("x") as err:
            child = subprocess.Popen(command, env=environment, stdout=out, stderr=err,
                                     preexec_fn=limits)
            save(receipts/"DISPATCH.json", {"utc": now(), "pid": child.pid})
            try:
                result["child_exit_code"] = child.wait(timeout=max(0.01, 90-(time.perf_counter()-clock)))
            except subprocess.TimeoutExpired:
                child.kill()
                result["child_exit_code"] = child.wait(timeout=5)
                result["timed_out"] = True
        result_path = output/"RESULT.json"
        scientific = json.loads(result_path.read_text()) if result_path.exists() else {}
        result.update(result_sha256=sha(result_path) if result_path.exists() else None,
                      complete=(scientific.get("complete") is True and
                                scientific.get("passed") is True and
                                scientific.get("record_count") == 872 and
                                result["child_exit_code"] == 0 and
                                not result["timed_out"] and time.perf_counter()-clock <= 90))
    except BaseException:
        result["fatal"] = traceback.format_exc()
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            result["cleanup_exit_code"] = child.wait(timeout=5)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        unchanged = bool(bindings) and all(p.is_file() and sha(p) == d for p, d in bindings.items())
        result.update(source_unchanged=unchanged, ended_utc=now(),
                      wall_seconds=time.perf_counter()-clock,
                      child_user_cpu_seconds=after.ru_utime-usage.ru_utime,
                      child_system_cpu_seconds=after.ru_stime-usage.ru_stime,
                      child_peak_rss_kib=after.ru_maxrss)
        if not unchanged:
            result["complete"] = False
        save(receipts/"END.json", result)
    print(json.dumps(result, allow_nan=False), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    raise SystemExit(execute(parser.parse_args().source_commit))
