"""Linux-only supervisor for one command and its direct/adopted descendants."""
import argparse
import ctypes
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback


class Interrupted(Exception):
    def __init__(self, signum):
        self.signum = signum


class ProcViewError(RuntimeError):
    pass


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
        raise ProcViewError("Subreaper readback failed")


def before_deadline(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("Supervisor bounded phase deadline exceeded")


def proc_fields(path):
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ProcViewError("Proc status exceeds bounded read")
    selected = {}
    for line in raw.decode("ascii", errors="replace").splitlines():
        key, colon, value = line.partition(":")
        if colon and key in ("Pid", "PPid", "Tgid", "NSpid", "Threads"):
            selected[key] = value.strip()
    return selected


def self_view():
    fields = proc_fields(Path("/proc/thread-self/status"))
    ids = [int(value) for value in fields["NSpid"].split()]
    visible = int(fields["Pid"])
    if (not ids or ids[-1] != os.getpid() or ids[0] != visible
            or int(fields["Tgid"]) != visible or int(fields["Threads"]) != 1):
        raise ProcViewError("Dedicated single-thread proc/PID view not established")
    numeric = proc_fields(Path("/proc") / str(visible) / "status")
    if any(numeric[key] != fields[key] for key in ("Pid", "Tgid", "NSpid", "Threads")):
        raise ProcViewError("Numeric self directory differs from thread-self")
    return dict(proc_visible_pid=visible, namespace_index=len(ids)-1, nspid=ids)


def owned_children(view, deadline):
    """Inspect PPid, retain/report only this supervisor's direct/adopted children."""
    if self_view() != view:
        raise ProcViewError("Supervisor proc view changed")
    owned = []
    with os.scandir("/proc") as entries:
        for entry in entries:
            before_deadline(deadline)
            if not entry.name.isdecimal():
                continue
            visible = int(entry.name)
            try:
                fields = proc_fields(Path("/proc") / entry.name / "status")
            except FileNotFoundError:
                continue
            except OSError:
                raise ProcViewError("Unreadable status prevents complete ownership scan") from None
            try:
                parent = int(fields["PPid"])
            except (KeyError, ValueError):
                raise ProcViewError("Missing valid PPid prevents ownership scan") from None
            if parent != view["proc_visible_pid"]:
                continue
            try:
                ids = [int(value) for value in fields["NSpid"].split()]
                valid = (int(fields["Pid"]) == visible == int(fields["Tgid"])
                         and ids and ids[0] == visible
                         and len(ids) > view["namespace_index"])
                pid = ids[view["namespace_index"]] if valid else 0
            except (KeyError, ValueError, IndexError):
                valid, pid = False, 0
            if not valid or pid <= 0 or pid == os.getpid():
                raise ProcViewError("Owned child lacks a verified namespace mapping")
            owned.append(dict(pid=pid, proc_visible_pid=visible, nspid=ids))
    return owned


def preflight(command_deadline):
    if sys.platform != "linux" or signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ProcViewError("Linux and default SIGCHLD required")
    enable_subreaper()
    view = self_view()
    if owned_children(view, min(time.monotonic()+5, command_deadline)):
        raise ProcViewError("Dedicated supervisor has a pre-existing child")
    try:
        os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError:
        return view
    raise ProcViewError("Dedicated supervisor must start with no waitable children")


def cleanup(record, view):
    began = time.monotonic()
    deadline = began + 5
    record["cleanup_deadline_seconds"] = 5
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, signal.SIG_IGN)
    try:
        if not record["spawn_attempted"]:
            try:
                os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            except ChildProcessError:
                record["cleanup_confirmed_no_children"] = True
                record["cleanup_echild_api"] = "waitid_before_any_command"
            return
        while True:
            while True:
                before_deadline(deadline)
                try:
                    pid, status = os.waitpid(-1, os.WNOHANG)
                except ChildProcessError:
                    record["cleanup_confirmed_no_children"] = True
                    record["cleanup_echild_api"] = "waitpid"
                    return
                if pid == 0:
                    break
                record["reaped"].append(dict(pid=pid, exit_code=os.waitstatus_to_exitcode(status)))
            if view is None:
                raise ProcViewError("No verified proc view for live owned children")
            children = owned_children(view, deadline)
            # No asynchronous or concurrent reaper exists. These still-unreaped
            # own children retain their PIDs until this process next calls waitpid.
            for child in children:
                before_deadline(deadline)
                record["mapped_children"].append(child)
                try:
                    os.kill(child["pid"], signal.SIGKILL)
                    record["forced_child_pids"].append(child["pid"])
                except ProcessLookupError:
                    record["already_exited_pids"].append(child["pid"])
            before_deadline(deadline)
            time.sleep(min(0.01, max(0.0, deadline-time.monotonic())))
    finally:
        record["cleanup_wall_seconds"] = time.monotonic()-began


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", required=True, type=float)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or not math.isfinite(args.timeout) or not 0 < args.timeout <= 869:
        raise ValueError("Command and timeout in (0,869] required; caller reserves cleanup time")
    if args.report.exists():
        raise FileExistsError(args.report)
    record = dict(schema="r18-weightcode-owned-command-supervisor-v3",
        supervisor_pid=os.getpid(), command_pid=None, command_exit_code=None,
        spawn_attempted=False, subreaper_verified=False, proc_view_verified=False,
        timed_out=False, interrupted=None, cleanup_confirmed_no_children=False,
        forced_child_pids=[], already_exited_pids=[], reaped=[], mapped_children=[],
        scope="Fresh single-thread supervisor's own direct/adopted descendants only")
    began_wall, began_cpu = time.perf_counter_ns(), time.process_time_ns()
    command_deadline = time.monotonic() + args.timeout
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    process, view = None, None
    try:
        view = preflight(command_deadline)
        record.update(subreaper_verified=True, proc_view_verified=True, proc_view=view)
        for signum in (signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, interrupted)
        before_deadline(command_deadline)
        record["spawn_attempted"] = True
        process = subprocess.Popen(command, start_new_session=True)
        record["command_pid"] = process.pid
        try:
            record["command_exit_code"] = process.wait(timeout=max(0.0, command_deadline-time.monotonic()))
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
                record["command_cleanup_exit_code"] = process.returncode
        record["unexpected_live_descendants_after_command_exit"] = (
            record["command_exit_code"] is not None
            and bool(record["mapped_children"] or record["reaped"]))
        after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(
            wall_ns_through_cleanup=time.perf_counter_ns()-began_wall,
            self_cpu_ns_through_cleanup=time.process_time_ns()-began_cpu,
            reaped_children_cpu_seconds=(after_usage.ru_utime+after_usage.ru_stime)
                                        -(before_usage.ru_utime+before_usage.ru_stime),
            cost_scope="Nested command/adopted-child usage; do not add again to enclosing CHILDREN totals")
        record["complete"] = (record["command_exit_code"] == 0 and not record["timed_out"]
            and record["interrupted"] is None and record["cleanup_confirmed_no_children"]
            and record.get("cleanup_echild_api") == "waitpid"
            and not record["unexpected_live_descendants_after_command_exit"]
            and "failure" not in record and "cleanup_failure" not in record)
        with args.report.open("x") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
    return 0 if record["complete"] else 124 if record["timed_out"] else 125


if __name__ == "__main__":
    sys.exit(main())
