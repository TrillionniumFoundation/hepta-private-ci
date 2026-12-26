"""Seven fixed lifecycle cases' child; no network, model, or filesystem writes."""
import json
import os
import signal
import sys
import time

MODES = ("direct", "zombie", "delayed", "live", "nonzero", "pipe")


def send(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    if len(raw) > 256 or os.write(1, raw) != len(raw):
        raise RuntimeError("fixture_stdout")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        raise RuntimeError("fixed_child_mode")
    mode = sys.argv[1]
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(12)
    if os.getpgrp() != os.getpid():
        raise RuntimeError("original_Popen_new_session")
    if mode == "direct":
        send({"mode": mode, "leader": os.getpid(), "child": None})
        return
    ready_read, ready_write = os.pipe()
    child = os.fork()
    if child == 0:
        signal.alarm(12)
        os.close(ready_read)
        for fd in (0, 1, 2):
            if not (mode == "pipe" and fd == 1):
                os.close(fd)
        if os.write(ready_write, b"R") != 1:
            os._exit(91)
        os.close(ready_write)
        if mode != "zombie":
            time.sleep(0.10 if mode == "delayed" else 10.0)
        os._exit(0)
    os.close(ready_write)
    if os.read(ready_read, 1) != b"R":
        raise RuntimeError("descendant_ready")
    os.close(ready_read)
    if mode == "zombie":
        observed = os.waitid(os.P_PID, child, os.WEXITED | os.WNOWAIT)
        if observed.si_pid != child or observed.si_code != os.CLD_EXITED or observed.si_status != 0:
            raise RuntimeError("real_waitable_unreaped_descendant")
    send({"mode": mode, "leader": os.getpid(), "child": child})
    os._exit(7 if mode == "nonzero" else 0)


if __name__ == "__main__":
    main()
