"""Outer costs for the already frozen stored-fresh audit; no model execution."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PINNED = {"audit_fresh_01.py": "12ba16f0b8ac5ad48cb9247bfb9c889c76617d747d59b670eb5189c24601ff42",
          "audit_fit_01.py": "8c9feead28d61836c39fc5fcbba56fa7d8f3ba700630d8900e443ea62ba9f498"}


def hashes():
    actual = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in PINNED}
    if actual != PINNED:
        raise ValueError("frozen stored-array audit source differs")
    return actual


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh-seal", required=True)
    parser.add_argument("--fit-commit", required=True)
    args = parser.parse_args()
    if (re.fullmatch("[0-9a-f]{64}", args.fresh_seal) is None
            or args.fit_commit != "b977d75a3483ea57641b266db36f11fc7eb02b5c"):
        raise ValueError("actual published input binding differs")
    before_sources = hashes()
    directory = ROOT / "fresh-audit-01-outer"
    directory.mkdir(exist_ok=False)
    parent_fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    command = [sys.executable, str(ROOT / "audit_fresh_01.py"),
               "--fit", str(ROOT / "fit-attempt-01"), "--fresh", str(ROOT / "fresh-attempt-01"),
               "--helper", str(ROOT / "audit_fit_01.py"), "--output", str(ROOT / "fresh-audit-01"),
               "--fresh-seal", args.fresh_seal, "--fit-commit", args.fit_commit]
    environment = os.environ.copy()
    thread_env = {name: "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
                                       "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
    thread_env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0")
    environment.update(thread_env)
    started, wall = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with (directory / "STDOUT.log").open("xb") as stdout, (directory / "STDERR.log").open("xb") as stderr:
        child = subprocess.run(command, env=environment, stdout=stdout, stderr=stderr, check=False)
        for stream in (stdout, stderr):
            stream.flush()
            os.fsync(stream.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    source_error = None
    try:
        hashes()
    except BaseException as error:
        source_error = str(error)
    audit = ROOT / "fresh-audit-01/AUDIT.json"
    if audit.is_file():
        with audit.open("rb") as stream:
            os.fsync(stream.fileno())
        descriptor = os.open(audit.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    receipt = {"command": command, "started_utc": started,
               "ended_utc": datetime.now(timezone.utc).isoformat(),
               "child_exit_code": child.returncode, "source_postcheck_error": source_error,
               "wall_seconds_including_child_imports": time.perf_counter() - wall,
               "user_seconds": after.ru_utime - before.ru_utime, "system_seconds": after.ru_stime - before.ru_stime,
               "max_rss_platform_units": after.ru_maxrss, "environment": thread_env,
               "source_sha256": before_sources,
               "time_scope": "child launch through log/audit fsync; excludes wrapper setup and final outer receipt write",
               "fits": 0, "network_forwards": 0}
    with (directory / "OUTER_EXECUTION.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    print(json.dumps(receipt), flush=True)
    raise SystemExit(child.returncode if source_error is None else 70)


if __name__ == "__main__":
    main()
