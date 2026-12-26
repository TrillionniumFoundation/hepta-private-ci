"""Supervise one task-owned command and reap descendants that create new sessions."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback


class Interrupted(Exception):
    def __init__(self, signum):
        self.signum = signum


def interrupted(signum, frame):
    raise Interrupted(signum)


def enable_subreaper():
    library = ctypes.CDLL(None, use_errno=True)
    library.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    library.prctl.restype = ctypes.c_int
    if library.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")
    actual = ctypes.c_int(0)
    address = ctypes.cast(ctypes.byref(actual), ctypes.c_void_p).value
    if library.prctl(37, address, 0, 0, 0) != 0 or actual.value != 1:
        raise RuntimeError("Subreaper readback failed")


def proc_fields(path):
    return dict(line.split(":", 1) for line in path.read_text().splitlines() if ":" in line)


def verified_proc_view():
    root = Path("/proc/thread-self")
    fields = proc_fields(root / "status")
    ids = [int(value) for value in fields["NSpid"].split()]
    visible_pid = int(fields["Pid"])
    if not ids or ids[-1] != os.getpid() or ids[0] != visible_pid:
        raise RuntimeError("Unmatched proc/PID namespace view")
    if int(fields["Tgid"]) != visible_pid or int(fields["Threads"]) != 1:
        raise RuntimeError("Dedicated single-thread supervisor required")
    if (root / "children").read_text().strip():
        raise RuntimeError("Supervisor already has an unrelated child")
    return dict(proc_visible_pid=visible_pid, namespace_index=len(ids)-1,
                nspid=ids, children_path=str(root / "children"))


def owned_child_ids(view):
    for visible_pid in map(int, Path(view["children_path"]).read_text().split()):
        fields = proc_fields(Path("/proc") / str(visible_pid) / "status")
        ids = [int(value) for value in fields["NSpid"].split()]
        if (int(fields["PPid"]) != view["proc_visible_pid"]
                or int(fields["Pid"]) != visible_pid or not ids or ids[0] != visible_pid
                or len(ids) <= view["namespace_index"]):
            raise RuntimeError("Proc child is not bound to this supervisor")
        yield ids[view["namespace_index"]], visible_pid


def cleanup(record, view):
    """Only this dedicated supervisor's direct or adopted children are addressed."""
    deadline = time.monotonic() + 5
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, signal.SIG_IGN)
    while True:
        while True:
            try:
                pid, status = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                record["cleanup_confirmed_no_children"] = True
                return
            if pid == 0:
                break
            record["reaped"].append({"pid": pid, "exit_code": os.waitstatus_to_exitcode(status)})
        # SIGCHLD is not ignored and no other thread waits: these unreaped
        # direct-child PIDs cannot be reused before our waitpid.
        if view is None:
            raise RuntimeError("No verified proc view for live children")
        for pid, visible_pid in owned_child_ids(view):
            record["mapped_children"].append({"pid": pid, "proc_visible_pid": visible_pid})
            try:
                os.kill(pid, signal.SIGKILL)
                record["forced_child_pids"].append(pid)
            except ProcessLookupError:
                record["already_exited_pids"].append(pid)
        if time.monotonic() >= deadline:
            record["cleanup_confirmed_no_children"] = False
            return
        time.sleep(0.01)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", required=True, type=float)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or not 0 < args.timeout <= 875:
        raise ValueError("Command and bounded positive timeout required")
    if args.report.exists():
        raise FileExistsError(args.report)
    record = {"schema": "r18-weightcode-owned-command-supervisor-v2",
              "supervisor_pid": os.getpid(), "command_pid": None,
              "command_exit_code": None, "timed_out": False, "interrupted": None,
              "subreaper_verified": False, "cleanup_confirmed_no_children": False,
              "forced_child_pids": [], "already_exited_pids": [], "reaped": [], "mapped_children": [],
              "scope": "Dedicated supervisor's own descendants, not other host processes"}
    began = time.perf_counter_ns()
    process = None
    view = None
    try:
        enable_subreaper()
        record["subreaper_verified"] = True
        view = verified_proc_view()
        record["proc_view"] = view
        for signum in (signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, interrupted)
        process = subprocess.Popen(command, start_new_session=True)
        record["command_pid"] = process.pid
        try:
            record["command_exit_code"] = process.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
        except Interrupted as error:
            record["interrupted"] = error.signum
    except BaseException:
        record["failure"] = traceback.format_exc()
    finally:
        try:
            cleanup(record, view)
        except BaseException:
            record["cleanup_failure"] = traceback.format_exc()
        if process is not None and process.returncode is None:
            matches = [r for r in record["reaped"] if r["pid"] == process.pid]
            if matches:
                process.returncode = matches[-1]["exit_code"]
        record["wall_ns_through_cleanup"] = time.perf_counter_ns() - began
        record["unexpected_live_descendants_after_command_exit"] = (
            record["command_exit_code"] is not None and bool(record["forced_child_pids"]))
        record["complete"] = (record["command_exit_code"] == 0 and not record["timed_out"]
            and record["interrupted"] is None and record["cleanup_confirmed_no_children"]
            and not record["unexpected_live_descendants_after_command_exit"]
            and "failure" not in record and "cleanup_failure" not in record)
        with args.report.open("x") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if record["complete"]:
        return 0
    return 124 if record["timed_out"] else 125


if __name__ == "__main__":
    sys.exit(main())
