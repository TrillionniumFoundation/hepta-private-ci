"""One fixed qualification; 180-second execution deadline, no automatic retry."""
import argparse
import ctypes
import datetime
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

NAMES = ("kernel_spec.py", "native_worker.py", "run_qualification.py", "PROTOCOL.md", "SOURCE_FREEZE.json")


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def dump(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def cleanup_adopted_children():
    """Only this fresh subreaper's direct children, pinned before signalling."""
    children_file = Path(f"/proc/{os.getpid()}/task/{os.getpid()}/children")
    deadline, signalled, records = time.monotonic() + 5, set(), []
    while True:
        children = [int(value) for value in children_file.read_text().split()]
        if not children or time.monotonic() >= deadline:
            return {"observed": records, "remaining_children": children, "complete": not children}
        for pid in children:
            if pid not in signalled:
                fd = None
                try:
                    fd = os.pidfd_open(pid)
                    status = Path(f"/proc/{pid}/status").read_text().splitlines()
                    parent = int(next(line.split()[1] for line in status if line.startswith("PPid:")))
                    if parent != os.getpid():
                        raise RuntimeError("unexpected child ownership change")
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
                    records.append({"pid": pid, "direct_child_verified": True, "signal": "SIGKILL"})
                except ProcessLookupError:
                    records.append({"pid": pid, "already_exited": True})
                finally:
                    if fd is not None:
                        os.close(fd)
                signalled.add(pid)
            try:
                os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                pass
        time.sleep(0.01)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, required=True)
    parser.add_argument("--hepta-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    driver, source, output = args.driver.resolve(), args.hepta_source.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    record = {"schema": "hepta.ndu.direct-qualification-outer.v1", "publication": args.publication,
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "timeout_seconds": 180, "leader_reap_grace_seconds": 5,
              "adopted_cleanup_grace_seconds": 5, "automatic_retry": False}
    code, process = 1, None
    try:
        if sys.flags.optimize:
            raise RuntimeError("enabled Python assertions required")
        record["wrapper_before"] = identity(Path(__file__))
        record["inputs_before"] = {name: identity(driver.with_name(name)) for name in NAMES}
        freeze = json.loads(driver.with_name("SOURCE_FREEZE.json").read_text())
        assert freeze["files"] == {name: record["inputs_before"][name] for name in NAMES[:-1]}
        (output / "outer_once.py").write_bytes(Path(__file__).read_bytes())
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(36, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "cannot own orphaned qualification descendants")
        record["child_subreaper_enabled"] = True
        command = [sys.executable, "-B", str(driver), "--hepta-source", str(source),
                   "--output", str(output / "qualification"), "--linker", "/usr/bin/x86_64-linux-gnu-ld.bfd"]
        record["command"] = command
        dump(output / "START.json", record)
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            record["pid"] = process.pid
            try:
                record["driver_exit_code"] = process.wait(timeout=180)
                record["timed_out"] = False
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                process.kill()
                record["driver_exit_code"] = process.wait(timeout=5)
        assert record["driver_exit_code"] == 0 and not record["timed_out"]
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
    try:
        if process is not None and process.poll() is None:
            process.kill()
            record["driver_exit_after_cleanup"] = process.wait(timeout=5)
            code = 1
        if record.get("child_subreaper_enabled"):
            record["descendant_cleanup"] = cleanup_adopted_children()
            assert record["descendant_cleanup"]["complete"] and not record["descendant_cleanup"]["observed"]
    except BaseException:
        record["cleanup_failure"] = traceback.format_exc()
        code = 1
    try:
        record["inputs_after"] = {name: identity(driver.with_name(name)) for name in NAMES}
        record["wrapper_after"] = identity(Path(__file__))
        assert record["inputs_before"] == record["inputs_after"]
        assert record["wrapper_before"] == record["wrapper_after"]
    except BaseException:
        record["identity_failure"] = traceback.format_exc()
        code = 1
    record["streams"] = {name: identity(output / (name + ".log")) for name in ("stdout", "stderr")
                         if (output / (name + ".log")).exists()}
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic()-start,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", {str(path.relative_to(output)): identity(path)
         for path in sorted(output.rglob("*")) if path.is_file()})
    print(json.dumps({"passed": code == 0, "driver_exit_code": record.get("driver_exit_code"),
                      "timed_out": record.get("timed_out"), "output": str(output)}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
