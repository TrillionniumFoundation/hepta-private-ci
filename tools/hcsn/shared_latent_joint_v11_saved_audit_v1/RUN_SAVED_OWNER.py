#!/usr/bin/env python3
"""Bounded owner for the already-authorized saved-only arithmetic audit."""
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
OUT = Path("/tmp/joint_law_v11_saved_audit_actual_282018_peer_v1")
INPUT_PIN = "52f3690497eeedc45ab4b478009fdceb9a5aaab87c1b80262c38b07b5b0b7178"
NAMES = ("audit_math.py", "VERIFY_SAVED.py", "RUN_SAVED_OWNER.py", "INPUT_PINS.json")


def identity():
    return {name: {"bytes": len((ROOT/name).read_bytes()),
                   "sha256": hashlib.sha256((ROOT/name).read_bytes()).hexdigest()}
            for name in NAMES}


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))


def main():
    before = identity()
    if before["INPUT_PINS.json"]["sha256"] != INPUT_PIN:
        raise ValueError("frozen input pins changed")
    OUT.mkdir(parents=False, exist_ok=False)
    argv = [sys.executable, "-B", str(ROOT/"VERIFY_SAVED.py"),
            "--input-pins", str(ROOT/"INPUT_PINS.json"),
            "--input-pins-sha256", INPUT_PIN, "--output", str(OUT/"arithmetic")]
    started = time.monotonic()
    code, failure = None, None
    with (OUT/"AUDIT.stdout").open("xb") as stdout, (OUT/"AUDIT.stderr").open("xb") as stderr:
        try:
            result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=stdout,
                                    stderr=stderr, timeout=120, preexec_fn=limits,
                                    cwd=str(ROOT), check=False)
            code = result.returncode
        except Exception as error:
            failure = {"type": type(error).__name__, "message": str(error)}
    after = identity()
    receipt = {"schema": "hepta.joint_v11.saved_owner.v1",
               "returncode": code, "error": failure, "elapsed_seconds": time.monotonic()-started,
               "source_before": before, "source_after": after, "source_unchanged": before==after,
               "normal_provider_qualification_complete": False,
               "mode": "independent_saved_only_local_arithmetic",
               "candidate_imports": 0, "candidate_replays": 0, "native_calls": 0,
               "training_steps": 0, "provider_calls": 0, "numerical_roots": 0,
               "wall_seconds_limit": 120, "cpu_seconds_limit": 120, "memory_bytes_limit": 1073741824}
    with (OUT/"OWNER_RECEIPT.json").open("x") as handle:
        json.dump(receipt,handle,sort_keys=True,indent=2);handle.write("\n")
    print(json.dumps(receipt,sort_keys=True))
    return 0 if code==0 and before==after else 1


if __name__=="__main__":
    raise SystemExit(main())
