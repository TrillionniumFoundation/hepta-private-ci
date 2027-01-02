"""One original bounded rational-control launch and its byte custody."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "projective_control_custody_r1"
START = time.monotonic()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, data):
    raw = (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()
    with (OUT / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def main():
    OUT.mkdir(exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL_PROJECTIVE_R1.json").read_bytes()
    protocol = json.loads(protocol_raw)
    before = {}
    for name, expected in protocol["files"].items():
        current = identity((ROOT / name).read_bytes())
        assert current == {key: expected[key] for key in ("bytes", "sha256")}
        before[name] = current
    assert identity(Path(sys.executable).read_bytes())["sha256"] == protocol["runtime"]["executable_sha256"]
    assert identity(Path("/usr/bin/timeout").read_bytes())["sha256"] == protocol["runtime"]["timeout_sha256"]
    assert sys.version == protocol["runtime"]["version"]
    assert not (ROOT / "gaussian_projective_control_r1").exists()
    save("SOURCE_BEFORE_R1.json", before)
    save("INTENT_R1.json", {"protocol": identity(protocol_raw), "source_before": before,
                           "max_attempts": 1, "new_model_calls": 0, "new_native_calls": 0})
    allowed_cpu = min(os.sched_getaffinity(0))

    def limits():
        os.sched_setaffinity(0, {allowed_cpu})
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})

    command = ["/usr/bin/timeout", "--signal=TERM", "--kill-after=2s", "15s",
               sys.executable, "-I", str(ROOT / "prove_gaussian_projective_history_r1.py")]
    entered = time.monotonic()
    with (OUT / "STDOUT_R1.raw").open("xb") as stdout, (OUT / "STDERR_R1.raw").open("xb") as stderr:
        child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=stdout, stderr=stderr, start_new_session=True,
                                 close_fds=True, preexec_fn=limits)
        pidfd = os.pidfd_open(child.pid)
        timed_out = False
        try:
            try:
                code = child.wait(timeout=20)
            except subprocess.TimeoutExpired:
                timed_out = True
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                code = child.wait(timeout=3)
        finally:
            os.close(pidfd)
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    terminal = {"original_timeout_exit": code, "controller_timeout": timed_out,
                "original_pidfd_held_and_reaped": True, "cpu_affinity": [allowed_cpu],
                "elapsed_command_seconds": time.monotonic() - entered}
    save("TERMINAL_R1.json", terminal)
    after = {name: identity((ROOT / name).read_bytes()) for name in protocol["files"]}
    save("SOURCE_AFTER_R1.json", after)
    result_path = ROOT / "gaussian_projective_control_r1" / "RESULT_R1.json"
    result_raw = result_path.read_bytes() if result_path.is_file() else b""
    result = json.loads(result_raw) if result_raw else {}
    stdout_raw = (OUT / "STDOUT_R1.raw").read_bytes()
    stderr_raw = (OUT / "STDERR_R1.raw").read_bytes()
    accepted = (code == 0 and not timed_out and before == after
                and (ROOT / "PROTOCOL_PROJECTIVE_R1.json").read_bytes() == protocol_raw
                and result.get("status") == "passed" and bool(result_raw)
                and not stderr_raw)
    receipt = {"schema": "hepta.gaussian.projective-control.original-closure.r1",
               "accepted": accepted, "source_before_equals_after": before == after,
               "protocol_before_equals_after": (ROOT / "PROTOCOL_PROJECTIVE_R1.json").read_bytes() == protocol_raw,
               "terminal": terminal, "result": identity(result_raw),
               "stdout": identity(stdout_raw), "stderr": identity(stderr_raw),
               "wall_seconds_before_receipt": time.monotonic() - START,
               "new_native_calls": 0, "new_model_calls": 0, "new_owner_calls": 0}
    saved = save("ACCEPTANCE_R1.json", receipt)
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({"accepted": accepted, "receipt": saved,
                      "result": identity(result_raw), "terminal": terminal}), flush=True)
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
