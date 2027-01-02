"""Two explicit create/snapshot CLI invocations; no replay or scientific adoption."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

from verify_profile import EXPECTED_PROFILE_SHA256, verify

MAX_WALL = 45.0
MAX_STREAM = 256 * 1024


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--capsule", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    args.evidence.mkdir(mode=0o700, parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))

    def expired(signum, frame):
        raise TimeoutError("complete CLI-check wall budget expired")

    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, MAX_WALL)
    calls = []
    try:
        before = verify(args.capsule, args.profile)
        save(args.evidence / "SOURCE_BEFORE.json", before)
        store = args.evidence / "owned-store"
        executable = [sys.executable, "-B", str(args.profile / "store_cli.py")]
        env = {key: value for key, value in os.environ.items() if key in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT")}
        env.update(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                   MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        for phase in ("create", "snapshot"):
            output = args.evidence / (phase + ".json")
            command = executable + [phase, "--store", str(store), "--output", str(output)]
            if phase == "create":
                command += ["--mode", "test_only", "--store-id", "retry-fsync-profile"]
            remaining = MAX_WALL - (time.monotonic() - start)
            if remaining <= 0:
                raise TimeoutError("no remaining CLI budget")
            began = time.monotonic()
            # The audited CLI starts no subprocesses. subprocess.run kills and
            # waits for this direct child on timeout before reporting failure.
            with (args.evidence / (phase + ".stdout")).open("xb") as stdout:
                with (args.evidence / (phase + ".stderr")).open("xb") as stderr:
                    result = subprocess.run(command, env=env, stdout=stdout, stderr=stderr,
                                            timeout=min(15, remaining), check=False)
                    stdout.flush()
                    stderr.flush()
                    os.fsync(stdout.fileno())
                    os.fsync(stderr.fileno())
            sizes = {kind: (args.evidence / (phase + "." + kind)).stat().st_size for kind in ("stdout", "stderr")}
            if max(sizes.values()) > MAX_STREAM:
                raise ValueError("bounded CLI output")
            calls.append(dict(phase=phase, returncode=result.returncode, elapsed_seconds=time.monotonic()-began,
                              output_bytes=sizes))
            save(args.evidence / "CALLS.json" if phase == "snapshot" else args.evidence / "CREATE_CALL.json", calls)
            if result.returncode != 0:
                raise RuntimeError("CLI returned nonzero")
        created = json.loads((args.evidence / "create.json").read_bytes())
        reopened = json.loads((args.evidence / "snapshot.json").read_bytes())
        if created != reopened or created.get("ok") is not True:
            raise ValueError("same new-profile snapshot across two CLI processes")
        current = created["result"]
        if current["protocol_sha256"] != EXPECTED_PROFILE_SHA256 or current["revision"] != 0 or current["mode"] != "test_only":
            raise ValueError("wrong default profile, revision or mode")
        protocol = json.loads((args.profile / "frozen_v1/STORE_PROTOCOL.json").read_bytes())
        if current["active_bundle_id"] != protocol["bundles"]["parent_only"] or current["last_receipt_sha256"] is not None:
            raise ValueError("unexpected adoption")
        after = verify(args.capsule, args.profile)
        if before != after:
            raise ValueError("source changed")
        save(args.evidence / "SOURCE_AFTER.json", after)
        result = dict(status="passed", cli_processes=2, commands=["create", "snapshot"],
                      same_snapshot=True, original_candidate_profile_used=True,
                      protocol_sha256=EXPECTED_PROFILE_SHA256, source_unchanged=True,
                      model_initial_observe_forecast=0, cold_replay=0, scientific_adoptions=0, Rust=0,
                      elapsed_before_publication_seconds=time.monotonic()-start,
                      acceptance="outer exit 0 AND RESULT passed AND no FAILURE")
        save(args.evidence / "RESULT.json", result)
        if time.monotonic()-start > MAX_WALL:
            raise TimeoutError("publication exceeded wall budget")
        print(json.dumps(result, sort_keys=True), flush=True)
        if time.monotonic()-start > MAX_WALL:
            raise TimeoutError("final output exceeded wall budget")
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(args.evidence / "FAILURE.json", dict(type=type(error).__name__, message=str(error), calls=calls))
        raise


if __name__ == "__main__":
    raise SystemExit(main())
