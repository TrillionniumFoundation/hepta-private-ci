"""One source-pinned controls launch with independent deadline and durable logs."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PINS = {
    "conditional_compile_gate.py": (13083, "a5004b35fd2ca35935828a9d010dabf49d1bfefa9b73efe0524c2f604be307f5"),
    "test_conditional_compile_gate.py": (6885, "219ea44968da1df16b745e6facf55734d85d160a339e60eba5aa8bfbcd3c96c5"),
    "CONDITIONAL_COMPILATION_PROPOSAL_V1.json": (12086, "e6a3b76f3df593dc55ff99916c8c8c34f23b8099ba6e2810e97a0793bb214c5e"),
    "CONTROLS_PROTOCOL_V1.json": (3586, "80c11bde1a54520b2f36da3fddf6e2ee0840fbc9b9a138fb93990f0833cc7203"),
}

def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()

def publish(name, raw):
    p = ROOT / name
    with open(p, "xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def main():
    prep = json.loads((ROOT / "PREPARATION_RECEIPT_V1.json").read_text())
    exe = os.readlink("/proc/self/exe")
    if exe != prep["interpreter"]["actual_executable"] or sha_file("/proc/self/exe") != prep["interpreter"]["sha256"]:
        raise RuntimeError("interpreter differs from preflight identity")
    for name, (size, sha) in PINS.items():
        data = (ROOT / name).read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise RuntimeError("source identity differs: " + name)
    own = (ROOT / "run_controls_once.py").read_bytes()
    if hashlib.sha256(own).hexdigest() != prep["files"]["run_controls_once.py"]["sha256"]:
        raise RuntimeError("runner differs from preparation receipt")
    argv = [exe, "-I", "-B", str(ROOT / "test_conditional_compile_gate.py"), "-v"]
    claim = {"schema": "hepta.ndu.controls-launch-claim.v1",
             "argv": argv, "source_pins": PINS, "run_limit": 1, "retry_limit": 0,
             "new_model_forwards": 0, "new_training_steps": 0, "new_checkpoint_mutations": 0}
    publish("RUN_ONCE_CLAIM_V1.json", (json.dumps(claim, sort_keys=True) + "\n").encode())
    started = time.monotonic()
    deadline = started + 10
    process = None
    out = b""
    err = b""
    timed_out = False
    launch_error = None
    try:
        process = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True, preexec_fn=child_limits)
        try:
            out, err = process.communicate(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            out, err = process.communicate(timeout=5)
    except Exception as exc:
        launch_error = repr(exc)
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, err = process.communicate(timeout=5)
    elapsed = time.monotonic() - started
    reaped = process is not None and process.poll() is not None
    code = None if process is None else process.returncode
    if len(out) > 65536 or len(err) > 65536:
        raise RuntimeError("fixed controls exceeded log extent; no pass")
    publish("CONTROLS_STDOUT_V1.log", out)
    publish("CONTROLS_STDERR_V1.log", err)
    passed = (reaped and code == 0 and not timed_out and launch_error is None
              and elapsed <= 10 and b"Ran 10 tests" in err and err.rstrip().endswith(b"OK"))
    result = {"schema": "hepta.ndu.controls-process-result.v1",
              "status": "PASS_NEW_FINITE_CONTROLS_ONLY" if passed else "FAIL_NEW_FINITE_CONTROLS",
              "passed": passed, "source_pins": PINS, "interpreter": prep["interpreter"],
              "command": argv, "child_pid": None if process is None else process.pid,
              "child_reaped": reaped, "exit_code": code, "timed_out": timed_out,
              "launch_error": launch_error, "external_wall_seconds": elapsed,
              "limits": {"wall_seconds": 10, "cpu_seconds": 10, "address_space_bytes": 134217728,
                         "timeout_cleanup_seconds": 5},
              "stdout_bytes": len(out), "stderr_bytes": len(err),
              "stdout_sha256": hashlib.sha256(out).hexdigest(),
              "stderr_sha256": hashlib.sha256(err).hexdigest(),
              "new_control_methods": 10, "old_control_reruns": 0,
              "model_forwards": 0, "training_steps": 0, "checkpoint_mutations": 0,
              "real_checkpoint_editability_verified": False,
              "global_ndu_qualified": False}
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    publish("CONTROLS_PROCESS_RESULT_V1.json", raw)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if passed else 1)

if __name__ == "__main__":
    main()
