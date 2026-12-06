"""Execute one frozen development qualification; preserve raw original output."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import time

ROOT = Path("/home/qian-qi/hepta-streaming-readout-dcd208d0bfcd")
SOURCE = ROOT / "source-01c1d4be"
FIT = Path("/home/qian-qi/hepta-receiver-information-dcd208d0bfcd/fit-attempt-01")
PYTHON = "/home/qian-qi/hepta-receiver-information-dcd208d0bfcd/venv/bin/python"
SOURCE_COMMIT = "01c1d4be55e28a650f022e1b23b4a0170e42ea6a"
FIT_SEAL = "8b403bf9d62bf8dc7186c587a47ee0727970c9fb0cd1b5ce52221b31ac787f1e"
FILES = {
    "source-01c1d4be/stream_readout.py": "d90c1fa5c4ddb3f1fef289365129c16660fc6d3b",
    "source-01c1d4be/qualify_stream.py": "a76e2de0c0add8543a3adf0f3c66a3b74e80795c",
    "source-01c1d4be/PROTOCOL.json": "33fb294ed12568015791bbc197db554b4c61c9d8",
    "source-01c1d4be/DESIGN.zh-CN.md": "0517becb118db37cbe0f3c6414800ffeb0e10aa1",
    "references/receiver.py": "a89ac7430d2bc5ce720962efc8c91a613ef556a4",
    "references/stored_fit_audit.py": "e86e9c676eee635389ea24491d05b4bee87fe4ee",
}


def write(path, data):
    with path.open("x") as stream:
        stream.write(json.dumps(data, indent=2, allow_nan=False) + "\n")


def checked_sources():
    rows = []
    for name, expected in FILES.items():
        path = ROOT / name
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_nlink != 1 or info.st_mode & 0o077):
            raise AssertionError("source owner/type/mode differs: " + name)
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != expected:
            raise AssertionError("source bytes differ: " + name)
        rows.append(dict(path=str(path), git_blob=blob, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw)))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit-commit", required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.fit_commit):
        raise ValueError("actual remotely verified fit publication is required")
    os.umask(0o077)
    sources = checked_sources()
    if hashlib.sha256((FIT / "CANDIDATES.json").read_bytes()).hexdigest() != FIT_SEAL:
        raise AssertionError("original fit seal differs")
    output = ROOT / "attempt-01"
    output.mkdir(mode=0o700, exist_ok=False)
    command = [
        PYTHON, str(SOURCE / "qualify_stream.py"),
        "--fit", str(FIT), "--receiver", str(ROOT / "references/receiver.py"),
        "--helper", str(ROOT / "references/stored_fit_audit.py"),
        "--output", str(output / "data"), "--source-commit", SOURCE_COMMIT,
        "--fit-commit", args.fit_commit,
    ]
    env = os.environ.copy()
    declared = {name: "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
    declared["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update(declared)
    write(output / "OUTER_INTENT.json", dict(command=command, declared_environment=declared, sources=sources,
                                           created_utc=datetime.now(timezone.utc).isoformat(),
                                           fit_commit=args.fit_commit, fit_seal=FIT_SEAL,
                                           source_commit=SOURCE_COMMIT, timeout_seconds=600, planned_retries=0))
    started = time.perf_counter()
    exit_code, error, timed_out = None, None, False
    try:
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            try:
                result = subprocess.run(command, cwd=SOURCE, env=env, stdout=stdout, stderr=stderr, timeout=600, check=False)
                exit_code = result.returncode
            except subprocess.TimeoutExpired as exc:
                timed_out, error = True, str(exc)
        if checked_sources() != sources:
            raise AssertionError("source identity changed after original command")
    except BaseException as exc:
        error = repr(exc)
        raise
    finally:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = dict(exit_code=exit_code, timed_out=timed_out, error=error,
                       wall_seconds=time.perf_counter() - started, child_user_seconds=usage.ru_utime,
                       child_system_seconds=usage.ru_stime, child_max_rss_platform_units=usage.ru_maxrss,
                       fit_commit=args.fit_commit, source_commit=SOURCE_COMMIT, data_dir=str(output / "data"),
                       automatic_retry=False)
        write(output / "OUTER_EXECUTION.json", receipt)
        print(json.dumps(receipt, sort_keys=True), flush=True)
    raise SystemExit(exit_code if exit_code is not None else 124)


if __name__ == "__main__":
    main()
