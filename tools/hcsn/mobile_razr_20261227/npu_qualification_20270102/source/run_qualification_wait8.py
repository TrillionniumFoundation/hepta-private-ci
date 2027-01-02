#!/usr/bin/env python3
"""Fixed 032 numeric driver with bounded HOST flock acquisition only.

Original numeric code, arguments, process ownership, receipts, deadlines,
cleanup, comparison and phone commands are unchanged. No phone command retry.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import os
import re
import stat
import sys
import time

OWN = Path("/home/qq/hepta-razr-7981e29f-npu-grouped-r1")
PARENT = OWN / "continue_test_v3_install_r3.py"
PARENT_SHA = "ec8ffe0a7e2820e3e969d5488833e95f0ed73e30dd8b0d90519085649ed83882"
DRIVER_SHA = "3e425f7c8bf551d8725867e429ae38ddccdf01c19f809f14ac6c12b94fa73da6"

def checked_parent():
    import hashlib
    before = PARENT.lstat()
    raw = PARENT.read_bytes()
    after = PARENT.lstat()
    if (PARENT.resolve() != PARENT or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
        or any(getattr(before, k) != getattr(after, k)
               for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))
        or hashlib.sha256(raw).hexdigest() != PARENT_SHA):
        raise RuntimeError("exact HOST source verifier required")
    namespace = {"__name__": "numeric_original_source_verifier", "__file__": str(PARENT)}
    exec(compile(raw, str(PARENT), "exec"), namespace)
    return namespace

class WaitForOriginalFlock:
    def __init__(self, real_fcntl, path):
        self.real, self.path = real_fcntl, Path(path)
        self.report = {"maximum_wait_seconds": 8.0, "attempts": 0, "acquired": False,
                       "phone_command_retries": 0, "owner_observations": []}
    def __getattr__(self, name):
        return getattr(self.real, name)
    def owners(self, fd):
        st = os.fstat(fd)
        key = (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
        report = {"host_monotonic": time.monotonic(), "inode": st.st_ino,
                  "device_major": key[0], "device_minor": key[1], "owners": []}
        try:
            with open("/proc/locks", "r") as stream:
                raw = stream.read(262145)
            if len(raw) > 262144:
                raise RuntimeError("kernel lock diagnostic byte bound")
            for line in raw.splitlines():
                fields = line.split()
                for i, value in enumerate(fields):
                    m = re.fullmatch(r"([0-9a-fA-F]+):([0-9a-fA-F]+):([0-9]+)", value)
                    if m and (int(m[1], 16), int(m[2], 16), int(m[3])) == key:
                        report["owners"].append({"record": line, "host_pid": fields[i-1]})
        except Exception as error:
            report["diagnostic_error"] = type(error).__name__ + ": " + str(error)
        return report
    def flock(self, fd, operation):
        if operation != (self.real.LOCK_EX | self.real.LOCK_NB):
            return self.real.flock(fd, operation)
        st, current = os.fstat(fd), self.path.lstat()
        if (self.path.resolve() != self.path or not stat.S_ISREG(current.st_mode)
            or (st.st_dev, st.st_ino) != (current.st_dev, current.st_ino)):
            raise RuntimeError("only original checked operation-lock inode may be waited on")
        began = time.monotonic()
        deadline = began + 8.0
        while True:
            self.report["attempts"] += 1
            try:
                result = self.real.flock(fd, operation)
                self.report.update(acquired=True, elapsed_seconds=time.monotonic()-began)
                self.report["owner_observations"].append(self.owners(fd))
                return result
            except BlockingIOError:
                if self.report["attempts"] == 1:
                    self.report["owner_observations"].append(self.owners(fd))
                remaining = deadline-time.monotonic()
                if remaining <= 0:
                    self.report.update(elapsed_seconds=time.monotonic()-began)
                    self.report["owner_observations"].append(self.owners(fd))
                    raise
                time.sleep(min(0.2, remaining))

def load_driver(parent):
    # Reuse the existing source manifest verification, with no installer run.
    _, checked = parent["load_installer"]()
    path = parent["HERE"] / "run_qualification.py"
    raw = parent["read"](path, DRIVER_SHA, 17901)
    namespace = {"__name__": "reviewed_original_numeric_driver", "__file__": str(path)}
    exec(compile(raw, str(path), "exec"), namespace)
    real_fcntl, original_run = namespace["fcntl"], namespace["run"]
    def run(cfg, out, mode, events, preflight_only):
        waiter = WaitForOriginalFlock(real_fcntl, cfg["lock"]["path"])
        namespace["fcntl"] = waiter
        try:
            result = original_run(cfg, out, mode, events, preflight_only)
            result["host_lock_acquisition"] = {"original_driver_sha256": DRIVER_SHA,
                "kernel_flock_only": True, "original_lock_identity_checks_preserved": True,
                **waiter.report}
            return result
        finally:
            namespace["fcntl"] = real_fcntl
    namespace["run"] = run
    return namespace, checked

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--check-adapter-host", action="store_true")
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if sys.flags.optimize:
        raise RuntimeError("assertions enabled")
    os.umask(0o077)
    sys.dont_write_bytecode = True
    parent = checked_parent()
    parent["need"](Path(__file__).resolve().parent == OWN, "fixed numeric adapter directory")
    parent["read"](Path(__file__).resolve(), args.source_sha256)
    driver, checked = load_driver(parent)
    arguments = args.arguments[1:] if args.arguments[:1] == ["--"] else args.arguments
    if args.check_adapter_host:
        def forbid(event, _):
            if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec"):
                raise RuntimeError("HOST adapter check forbids process execution")
        sys.addaudithook(forbid)
        p = argparse.ArgumentParser(add_help=False)
        p.add_argument("--input", type=Path, required=True)
        p.add_argument("--input-sha256", required=True)
        a, unused = p.parse_known_args(arguments)
        cfg = driver["decode"](parent["read"](a.input, a.input_sha256))
        driver["host_contract"](cfg)
        print(json.dumps({"schema": "hepta.numeric032.wait8-host-adapter-check.v1", "passed": True,
              "source_sha256": args.source_sha256, "original_driver_sha256": DRIVER_SHA,
              "verified_source_count": len(checked), "operator_input_sha256": a.input_sha256,
              "phone_operations": 0, "kernel_flock_maximum_wait_seconds": 8.0,
              "phone_command_retries": 0, "numeric_original_source_unchanged": True}), flush=True)
        return 0
    sys.argv = [str(parent["HERE"] / "run_qualification.py"), *arguments]
    return driver["main"]()

if __name__ == "__main__":
    raise SystemExit(main())
