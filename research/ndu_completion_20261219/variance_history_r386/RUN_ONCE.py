"""One create-only subprocess transport for the reviewed finite qualification."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def dump(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())


def main():
    if len(sys.argv) != 2 or not (
            sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise ValueError("frozen isolated launch")
    raw = (ROOT / "RUN_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != sys.argv[1]:
        raise ValueError("freeze mismatch")
    freeze = json.loads(raw)
    for name in ("RUN_OWNER.py", "RUN_ONCE.py"):
        data = (ROOT / name).read_bytes()
        if {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != freeze["files"][name]:
            raise ValueError("launch source mismatch")
    directory = ROOT / "transport_v1"
    directory.mkdir(mode=0o700)
    argv = [freeze["interpreter"]["path"], "-I", "-S", "-B",
            str(ROOT / "RUN_OWNER.py"), sys.argv[1]]
    dump(directory / "REQUEST.json", {"argv": argv, "operation_key": freeze["operation_key"],
                                     "wall_seconds": 55, "cwd": str(ROOT)})
    state = {"launch_attempted": False, "launch_returned": False,
             "terminal_known": False, "exit_code": None, "timed_out": False,
             "first_error": None}
    with (directory / "STDOUT.original").open("xb") as out, (
            directory / "STDERR.original").open("xb") as err:
        began = time.monotonic_ns()
        try:
            state["launch_attempted"] = True
            child = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                     stdout=out, stderr=err, start_new_session=True)
            state.update({"launch_returned": True, "pid": child.pid})
            try:
                code = child.wait(timeout=55)
            except subprocess.TimeoutExpired:
                state["timed_out"] = True
                os.killpg(child.pid, signal.SIGKILL)
                code = child.wait(timeout=5)
            state.update({"exit_code": code, "terminal_known": True})
        except BaseException as error:
            state["first_error"] = {"class": type(error).__name__, "message": str(error)}
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
    state["elapsed_ns"] = str(time.monotonic_ns() - began)
    for key, name in (("stdout", "STDOUT.original"), ("stderr", "STDERR.original")):
        data = (directory / name).read_bytes()
        state[key] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                      "complete_after_terminal": state["terminal_known"]}
    dump(directory / "RESULT.json", state)
    print(json.dumps(state, sort_keys=True))
    return 0 if state["exit_code"] == 0 and state["first_error"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
