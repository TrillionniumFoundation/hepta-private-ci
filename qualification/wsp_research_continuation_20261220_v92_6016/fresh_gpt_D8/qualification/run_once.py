"""Create-only finite local qualification supervisor; never starts a model worker."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
Q = ROOT / "qualification"


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def put(path, raw):
    with path.open("xb") as stream:
        os.chmod(path, 0o600); stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def restrict():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def main():
    assert len(sys.argv) == 1
    pins = json.loads((Q / "QUALIFICATION_SOURCE_PINS.json").read_bytes())
    before = {}
    for row in pins["files"]:
        observed = identity(ROOT / row["path"])
        assert observed == {k: row[k] for k in ("bytes", "sha256")}, row["path"]
        before[row["path"]] = observed
    output = ROOT / "qualification_v1"
    output.mkdir(mode=0o700)
    command = [sys.executable, "-I", "-B", str(Q / "test_d8_finite.py")]
    intent = {"schema": "wsp-D8-local-finite-once-intent-v1", "command": command,
        "cwd": str(ROOT), "wall_seconds_max": 45, "CPU_seconds_max": 30,
        "address_space_bytes_max": 1024**3, "file_bytes_max": 4*1024**2,
        "child_processes_max": 1, "automatic_retries": 0, "new_target_editor_DAG_calls": 0,
        "source_pins": before, "fixture_scope": "Source/data and no-model interface qualification only"}
    put(output / "INTENT.json", encoded(intent))
    directory = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(directory)
    finally: os.close(directory)
    child = None
    start, cpu = time.monotonic(), time.process_time()
    status = {"attempts": 1, "automatic_retries": 0, "completed": False,
        "wall_timeout": False, "exception": None, "new_target_editor_DAG_calls": 0}
    try:
        with (output / "STDOUT.bin").open("xb") as so, (output / "STDERR.bin").open("xb") as se:
            child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=so, stderr=se,
                start_new_session=True, preexec_fn=restrict,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"})
            status["pid"] = child.pid
            try: status["exit_code"] = child.wait(timeout=45)
            except subprocess.TimeoutExpired:
                status["wall_timeout"] = True
                os.killpg(child.pid, signal.SIGTERM)
                try: child.wait(timeout=2)
                except subprocess.TimeoutExpired: os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=2)
                status["exit_code"] = child.returncode
            so.flush(); se.flush(); os.fsync(so.fileno()); os.fsync(se.fileno())
        status["completed"] = True
    except BaseException as error:
        status["exception"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL); child.wait(timeout=2)
    status["wall_seconds"] = time.monotonic() - start
    status["supervisor_own_CPU_seconds"] = time.process_time() - cpu
    status["source_inputs_unchanged"] = all(identity(ROOT / name) == expected for name, expected in before.items())
    if (output / "STDOUT.bin").exists(): status["stdout"] = identity(output / "STDOUT.bin")
    if (output / "STDERR.bin").exists(): status["stderr"] = identity(output / "STDERR.bin")
    passed = status.get("exit_code") == 0 and status["completed"] and not status["wall_timeout"] and status["source_inputs_unchanged"]
    if passed:
        result = json.loads((output / "STDOUT.bin").read_bytes())
        assert result["tests"] == 12 and result["failures"] == result["errors"] == 0 and result["passed"] is True
        put(output / "RESULT.json", encoded(result))
    status["passed"] = passed
    put(output / "STATUS.json", encoded(status))
    directory = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(directory)
    finally: os.close(directory)
    print(json.dumps(status, ensure_ascii=False))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
