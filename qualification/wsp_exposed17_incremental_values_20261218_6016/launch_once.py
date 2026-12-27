"""Unique bounded launch; no preexec_fn and no automatic scientific retry."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read_pin(path, pin, cap):
    need(not path.is_symlink() and path.is_file(), "regular pinned file")
    before = path.stat()
    need(before.st_size == pin["bytes"] <= cap, "pinned bounded extent")
    raw = path.read_bytes()
    after = path.stat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(key(before) == key(after) and len(raw) == pin["bytes"] and
         sha(raw) == pin["sha256"], "pinned stable bytes: " + str(path))
    return raw


def write_once(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o600)
    return {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    started = time.monotonic()
    need(len(sys.argv) == 3, "frozen envelope path and SHA required")
    envelope_path = Path(sys.argv[1]).resolve()
    need(envelope_path == ROOT / "EXECUTION_ENVELOPE_FROZEN.json",
         "fixed envelope path")
    raw_envelope = envelope_path.read_bytes()
    need(len(raw_envelope) <= 64 * 1024 and sha(raw_envelope) == sys.argv[2],
         "exact envelope SHA")
    envelope = json.loads(raw_envelope)
    need(envelope["schema"] == "hepta.incremental17.envelope.v1", "envelope schema")
    interpreter = Path(envelope["python"]["path"])
    need(interpreter.is_absolute() and Path(sys.executable).resolve() == interpreter,
         "actual pinned Python interpreter")
    read_pin(interpreter, envelope["python"], 32 * 1024**2)
    protocol_path = ROOT / "PROTOCOL_FROZEN.json"
    raw_protocol = read_pin(protocol_path, envelope["protocol"], 64 * 1024)
    protocol = json.loads(raw_protocol)
    pins = {x["path"]: x for x in protocol["sources"]}
    need(len(pins) == 5 and len(protocol["sources"]) == 5 and
         envelope["worker"] == pins["source/incremental_worker.py"] and
         envelope["bootstrap"] == pins["source/limit_bootstrap.py"] and
         envelope["launcher"] == pins["launch_once.py"], "same frozen source pins")
    for name, pin in pins.items():
        p = Path(name)
        need(not p.is_absolute() and ".." not in p.parts, "relative source path")
        read_pin(ROOT / p, pin, 64 * 1024)
    expected_limits = {
        "worker_CPU_soft_hard_seconds": [30, 30],
        "worker_AS_bytes": 256 * 1024**2,
        "worker_FSIZE_bytes": 16 * 1024**2,
        "worker_NOFILE": 64,
        "worker_CPU_cores": 1,
        "parent_CPU_soft_hard_seconds": [2, 2],
        "parent_AS_bytes": 128 * 1024**2,
        "wall_seconds_from_launcher_entry": 60,
        "post_kill_collection_seconds": 2,
    }
    need(envelope["limits"] == protocol["limits"] == expected_limits,
         "fixed execution budget")
    for limit, minimum in ((resource.RLIMIT_CPU, 30),
                           (resource.RLIMIT_AS, 256 * 1024**2),
                           (resource.RLIMIT_FSIZE, 16 * 1024**2),
                           (resource.RLIMIT_NOFILE, 64)):
        inherited_hard = resource.getrlimit(limit)[1]
        need(inherited_hard == resource.RLIM_INFINITY or inherited_hard >= minimum,
             "inherited child hard limit sufficient")
    need(not (ROOT / "output").exists(), "fresh output directory required")
    worker = envelope["worker"]
    argv = [str(interpreter), "-I", "-S", str(ROOT / envelope["bootstrap"]["path"]),
            str(ROOT / worker["path"]), worker["sha256"], str(worker["bytes"]),
            str(protocol_path), envelope["protocol"]["sha256"]]
    intent = {"schema": "hepta.incremental17.launch-intent.v1",
              "envelope_sha256": sys.argv[2],
              "protocol_sha256": envelope["protocol"]["sha256"],
              "argv": argv, "automatic_retry": False, "pid": os.getpid(),
              "wall_started_monotonic": started}
    write_once(ROOT / "LAUNCH_INTENT.json", encoded(intent))
    (ROOT / "output").mkdir(mode=0o700)
    env = dict(os.environ)
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[name] = "1"
    env["PYTHONHASHSEED"] = "0"
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    stdout, stderr, timeout_killed, failure = b"", b"", False, None
    try:
        process = subprocess.Popen(argv, cwd=ROOT, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True)
        # Lower parent limits only AFTER Popen, so the child inherits enough hard CPU/AS.
        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
        resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2, 128 * 1024**2))
        remaining = 60 - (time.monotonic() - started)
        if remaining <= 0:
            raise subprocess.TimeoutExpired(argv, 0)
        stdout, stderr = process.communicate(timeout=remaining)
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc()}
        if process is not None:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                timeout_killed = isinstance(error, subprocess.TimeoutExpired)
            try:
                stdout, stderr = process.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                failure["post_kill_collection_timed_out"] = True
    out_pin = write_once(ROOT / "output/STDOUT.txt", stdout)
    err_pin = write_once(ROOT / "output/STDERR.txt", stderr)
    after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {
        "schema": "hepta.incremental17.execution-receipt.v1",
        "envelope_sha256": sys.argv[2],
        "protocol_sha256": envelope["protocol"]["sha256"],
        "original_returncode": None if process is None else process.returncode,
        "timeout_killed": timeout_killed, "failure": failure,
        "wall_seconds": time.monotonic() - started,
        "child_user_CPU_seconds": after_usage.ru_utime - before_usage.ru_utime,
        "child_system_CPU_seconds": after_usage.ru_stime - before_usage.ru_stime,
        "child_maxrss_bytes_linux": after_usage.ru_maxrss * 1024,
        "stdout": out_pin, "stderr": err_pin, "automatic_retry": False,
    }
    result_path = ROOT / "output/RESULT.json"
    if result_path.exists():
        raw_result = result_path.read_bytes()
        receipt["result"] = {"bytes": len(raw_result), "sha256": sha(raw_result)}
    write_once(ROOT / "EXECUTION_RECEIPT.json", encoded(receipt))
    print(json.dumps(receipt, sort_keys=True))
    return 0 if process is not None and process.returncode == 0 and failure is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
