#!/usr/bin/env python3
"""Single-process source materialization and the exact frozen risk runner.

Template only.  A metadata-only builder fills the three immutable literals.
No source download, model, subprocess, adaptive retry, or target access.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import sys
import time
import traceback
import zlib


MANIFEST_SHA256 = "@MANIFEST_SHA256@"
PAYLOAD_SHA256 = "@PAYLOAD_SHA256@"
PAYLOAD_B64 = "@PAYLOAD_B64@"
MAX_JSON = 1048576
MAX_PACKAGE = 524288
MAX_ENTRY = 262144


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sync_dir(path):
    fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, data):
    with path.open("xb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    if path.read_bytes() != data:
        raise IOError("Entry preparation original-byte mismatch")
    os.chmod(path, 0o400)
    sync_dir(path.parent)


def set_limit(which, soft, hard):
    old = resource.getrlimit(which)[1]
    if old != resource.RLIM_INFINITY and hard > old:
        raise ValueError("Entry inherited resource limit incompatible with frozen profile")
    resource.setrlimit(which, (soft, hard))


def preparation_timeout(_signal, _frame):
    raise TimeoutError("Ten-second source preparation bound; no retry")


def normalize_argv(argv):
    if len(argv) == 1:
        p = Path(argv[0])
        if p.is_absolute() and p.resolve() == Path(__file__).resolve():
            return []
    return list(argv)


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-root", type=Path, default=Path.cwd())
    args = parser.parse_args(normalize_argv(sys.argv[1:]))
    work = args.work_root.resolve()
    if not work.is_dir():
        raise ValueError("Existing actual work directory required")
    package = work / "saturated_risk_source_v1"
    output = work / "risk_bounds_first_v1"
    prep_path = work / "RISK_SOURCE_PREPARATION.json"
    if any(p.exists() for p in (package, output, prep_path,
                              work / "risk_bounds_first_v1.original.zip",
                              work / "risk_bounds_first_v1.RECEIPT.json")):
        raise ValueError("Create-only entry; existing preparation/attempt is not reused")
    own = Path(__file__).resolve().read_bytes()
    if len(own) > MAX_ENTRY:
        raise ValueError("Bounded single-file entry required")
    fs = os.statvfs(work)
    if fs.f_bavail * fs.f_frsize < 134217728:
        raise ValueError("At least128MiB free before source materialization")
    set_limit(resource.RLIMIT_CPU, 100, 120)
    set_limit(resource.RLIMIT_AS, 536870912, 536870912)
    set_limit(resource.RLIMIT_FSIZE, 26214400, 26214400)
    affinity = sorted(os.sched_getaffinity(0))
    if not affinity:
        raise ValueError("No actual allowed CPU")
    os.sched_setaffinity(0, {affinity[0]})
    signal.signal(signal.SIGALRM, preparation_timeout)
    signal.alarm(10)
    sys.dont_write_bytecode = True
    installed, failure = [], None
    try:
        packed = base64.b64decode(PAYLOAD_B64, validate=True)
        decoder = zlib.decompressobj()
        raw = decoder.decompress(packed, MAX_JSON + 1)
        if len(raw) > MAX_JSON or decoder.unconsumed_tail or not decoder.eof or decoder.unused_data:
            raise ValueError("Complete bounded source payload required")
        if sha(raw) != PAYLOAD_SHA256:
            raise ValueError("Embedded source payload identity")
        payload = json.loads(raw)
        if payload["manifest_sha256"] != MANIFEST_SHA256:
            raise ValueError("Embedded manifest binding")
        members = payload["members"]
        if type(members) is not list or not 1 <= len(members) <= 32:
            raise ValueError("Bounded complete source members")
        package.mkdir(exist_ok=False)
        sync_dir(work)
        seen, total = set(), 0
        for row in members:
            name = row["name"]
            rel = Path(name)
            if (type(name) is not str or rel.is_absolute() or ".." in rel.parts
                    or name in seen or rel.as_posix() != name):
                raise ValueError("Source payload member path")
            seen.add(name)
            data = base64.b64decode(row["base64"], validate=True)
            total += len(data)
            if total > MAX_PACKAGE or len(data) != row["bytes"] or sha(data) != row["sha256"]:
                raise ValueError("Complete source member bytes/identity/budget")
            p = package / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            create(p, data)
            installed.append({"name": name, "bytes": len(data), "sha256": sha(data)})
        manifest = (package / "SOURCE_MANIFEST.json").read_bytes()
        if sha(manifest) != MANIFEST_SHA256:
            raise ValueError("Actual materialized manifest differs")
        declared = json.loads(manifest)["members"]
        if {r["name"] for r in declared} | {"SOURCE_MANIFEST.json"} != seen:
            raise ValueError("Source payload contains missing or extra members")
        actual = {r["name"]: r for r in installed}
        if any(actual[r["name"]] != r for r in declared):
            raise ValueError("Manifest and materialized members differ")
        for directory, _, _ in os.walk(package, topdown=False):
            os.chmod(directory, 0o500)
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    prep = {"schema": "ndu.saturated-clock-risk.entry-preparation.v1", "passed": failure is None,
            "manifest_sha256": MANIFEST_SHA256, "payload_sha256": PAYLOAD_SHA256,
            "entry": {"bytes": len(own), "sha256": sha(own)}, "members": installed,
            "source_directory": str(package), "output": str(output), "failure": failure,
            "source_prepare_wall_seconds_hex": (time.monotonic() - started).hex(),
            "mathematical_calls": 0, "same_process": True, "no_retry": True}
    raw_prep = encoded(prep)
    if len(raw_prep) > 65536:
        raise ValueError("Source preparation receipt bound")
    create(prep_path, raw_prep)
    if failure is not None:
        raise RuntimeError("Source preparation failed; original prefix retained")
    # The real original source runner receives the actual entry clock.  Its
    # 110/140 second bounds include this preparation, and CPU/AS remain set.
    sys.argv = [str(package / "source/run_once.py"), "--output", str(output),
                "--expected-manifest-sha", MANIFEST_SHA256]
    runpy.run_path(str(package / "source/run_once.py"), run_name="__main__",
                   init_globals={"ENTRY_START_MONOTONIC": started})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
