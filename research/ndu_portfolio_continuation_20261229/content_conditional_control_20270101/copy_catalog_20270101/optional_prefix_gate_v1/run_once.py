"""Create-only one-shot wrapper: 60 s child alarm, 65 s wait, 70 s total cleanup window."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

def dump(path, value):
    raw = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()+b"\n"
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())

def main():
    began = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--basis-root", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    dump(args.output/"ONCE.json", dict(schema="hepta.prefix-qualification-once.v1",
        source_freeze_sha256=args.freeze_sha256, retries_permitted=False))
    if not hasattr(os, "sched_setaffinity"):
        raise RuntimeError("Linux single-CPU affinity is required")
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU, (65, 66))
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "subreaper required")
    env = dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="-1")
    argv = [sys.executable, "-I", "-B", str((args.source/"qualify_prefix.py").resolve()),
        "--basis-root", str(args.basis_root.resolve()), "--input", str(args.input.resolve()),
        "--freeze-sha256", args.freeze_sha256, "--output", str((args.output/"results").resolve())]
    request = dict(schema="hepta.prefix-qualification-request.v1", argv=argv,
        affinity=[cpu], address_space_bytes=512*1024*1024, child_alarm_seconds=60,
        direct_wait_seconds=65, entire_cleanup_deadline_seconds=70,
        memory_claim="per-process RLIMIT_AS, not aggregate cgroup RSS")
    dump(args.output/"REQUEST.private.json", request)
    timed_out = False
    with (args.output/"stdout.bin").open("xb") as out, (args.output/"stderr.bin").open("xb") as err:
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                 start_new_session=True, env=env)
        try:
            code = child.wait(timeout=max(0.1, 65-(time.monotonic()-began)))
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(child.pid, signal.SIGKILL)
            code = child.wait(timeout=max(0.1, 70-(time.monotonic()-began)))
    quiescent = False
    while time.monotonic()-began < 70:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            quiescent = True
            break
        if pid == 0:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            time.sleep(0.02)
    result = dict(schema="hepta.prefix-qualification-exit.v1", exit_code=code,
        timed_out=timed_out, echild=quiescent, elapsed_seconds=time.monotonic()-began,
        affinity=list(os.sched_getaffinity(0)), address_space_bytes=512*1024*1024,
        request_sha256=hashlib.sha256((args.output/"REQUEST.private.json").read_bytes()).hexdigest(),
        automatic_retry_performed=False, scientific_artifacts_read_by_wrapper=False)
    dump(args.output/"EXIT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0 if code == 0 and quiescent and not timed_out else 1

if __name__ == "__main__":
    raise SystemExit(main())
