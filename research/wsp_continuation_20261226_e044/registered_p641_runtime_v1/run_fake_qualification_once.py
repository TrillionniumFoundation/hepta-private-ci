"""One bounded local explicit-fake qualification, after external preregistration.

This launcher never starts a service or installs dependencies. A retained intent
prevents implicit reuse of an output directory. Failed attempts are retained and
must not be retried under a new identity without separate review.
"""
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


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value, sort_keys=True, indent=2) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())


def verify_sources(protocol):
    observed = {}
    for name, desc in protocol["source_files"].items():
        observed[name] = pin(Path(desc["path"]).read_bytes())
        if observed[name] != {k: desc[k] for k in ("bytes", "sha256")}:
            raise ValueError("source differs from frozen protocol: " + name)
    return observed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    protocol_raw = args.protocol.read_bytes()
    if pin(protocol_raw)["sha256"] != args.protocol_sha256:
        raise ValueError("reviewed protocol identity differs")
    protocol = json.loads(protocol_raw)
    if protocol["schema"] != "hepta.registered-p641-explicit-fake-protocol.v1" or protocol["attempts"] != 1:
        raise ValueError("unsupported single-attempt protocol")
    observed_before = verify_sources(protocol)
    if pin(Path(__file__).read_bytes()) != observed_before["runner"]:
        raise ValueError("actual launcher is not frozen runner")
    limits = protocol["limits"]
    out = args.out.absolute()
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    command = [sys.executable, "-B", protocol["source_files"]["qualifier"]["path"],
               "--protocol", str(args.protocol.absolute()), "--out", str(out / "fixture")]
    save(out / "INTENT.json", {"protocol": pin(protocol_raw), "sources": observed_before,
        "command": command, "interpreter_entry": sys.executable,
        "interpreter_realpath": os.path.realpath(sys.executable), "scope": "explicit fake service only"})

    def bind_limits():
        resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_soft"], limits["cpu_hard"]))
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"], limits["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (limits["single_file_bytes"], limits["single_file_bytes"]))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        os.setpriority(os.PRIO_PROCESS, 0, max(limits["nice"], os.getpriority(os.PRIO_PROCESS, 0)))
        signal.setitimer(signal.ITIMER_REAL, limits["wall_seconds"])

    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    timed_out, returncode, launch_error = False, None, None
    with (out / "stdout.txt").open("xb") as stdout, (out / "stderr.txt").open("xb") as stderr:
        try:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False,
                timeout=limits["outer_wall_seconds"], preexec_fn=bind_limits,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1",
                     "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
            returncode = result.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
        except Exception as exc:
            launch_error = {"type": type(exc).__name__, "message": str(exc)}
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        observed_after = verify_sources(protocol)
        unchanged, source_error = observed_before == observed_after, None
    except Exception as exc:
        observed_after, unchanged, source_error = None, False, {"type": type(exc).__name__, "message": str(exc)}
    receipt = {"schema": "hepta.registered-p641-explicit-fake-host-receipt.v1",
        "protocol": pin(protocol_raw), "returncode": returncode, "outer_timeout": timed_out,
        "launch_error": launch_error, "source_error": source_error, "source_unchanged": unchanged,
        "source_before": observed_before, "source_after": observed_after,
        "child_CPU_seconds": (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime),
        "children_peak_RSS_KiB": after.ru_maxrss, "wall_seconds": time.monotonic() - started,
        "stdout": pin((out / "stdout.txt").read_bytes()), "stderr": pin((out / "stderr.txt").read_bytes()),
        "actual_native_calls": 0, "actual_Core_calls": 0, "Actor_calls": 0, "fits": 0, "worlds": 0,
        "new_external_calls": 0, "no_retry": True}
    result_path = out / "fixture" / "RESULT.json"
    if result_path.is_file():
        receipt["result"] = pin(result_path.read_bytes())
    save(out / "HOST_RECEIPT.json", receipt)
    print(json.dumps({k: receipt[k] for k in ("returncode", "outer_timeout", "source_unchanged",
        "child_CPU_seconds", "children_peak_RSS_KiB", "wall_seconds")}, sort_keys=True), flush=True)
    if returncode != 0 or timed_out or launch_error or not unchanged:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
