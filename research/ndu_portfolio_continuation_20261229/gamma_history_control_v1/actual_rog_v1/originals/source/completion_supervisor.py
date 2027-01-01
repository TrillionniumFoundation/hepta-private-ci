"""Dedicated Linux subreaper for one scientific command and all descendants.

This file runs in a new OS process. It must never be exec'd inside a notebook
kernel. It neither imports Torch nor changes the declared scientific command.
"""
import argparse
import ctypes
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback


def children():
    """Only numeric PID/PPid relationships; no command arguments or environment."""
    own,found = os.getpid(),[]
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            fields = (path/"stat").read_text().rpartition(") ")[2].split()
        except (FileNotFoundError,ProcessLookupError,PermissionError):
            continue
        if len(fields)>1 and int(fields[1])==own:
            found.append(int(path.name))
    return sorted(found)


def become_subreaper():
    libc = ctypes.CDLL(None,use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong]
    libc.prctl.restype = ctypes.c_int
    if libc.prctl(36,1,0,0,0)!=0:
        raise OSError(ctypes.get_errno(),"PR_SET_CHILD_SUBREAPER failed")
    value = ctypes.c_int(0)
    if libc.prctl(37,ctypes.addressof(value),0,0,0)!=0 or value.value!=1:
        raise RuntimeError("Linux child-subreaper readback failed")
    if children():
        raise RuntimeError("dedicated supervisor already owns an unrelated child")


def reap(rows):
    """False is the kernel's ECHILD observation, not an empty procfs snapshot."""
    while True:
        try:
            pid,status = os.waitpid(-1,os.WNOHANG)
        except InterruptedError:
            continue
        except ChildProcessError:
            return False
        if pid==0:
            return True
        rows.append(dict(pid=pid,returncode=os.waitstatus_to_exitcode(status)))


def terminate_all(rows,seconds=30):
    """Killed parents reparent remaining descendants to this subreaper."""
    began = time.perf_counter()
    sent = set()
    while True:
        live = reap(rows)
        if not live:
            return dict(complete=True,killed_pids=sorted(sent),seconds=time.perf_counter()-began)
        for pid in children():
            try:
                os.kill(pid,signal.SIGKILL)
                sent.add(pid)
            except ProcessLookupError:
                pass
        if time.perf_counter()-began>=seconds:
            return dict(complete=False,killed_pids=sorted(sent),seconds=time.perf_counter()-began,
                        reason="owned process tree did not reach ECHILD within cleanup bound")
        time.sleep(.005)


def interrupted(signum,frame):
    raise InterruptedError("supervisor signal "+str(signum))


class FirstError:
    def __init__(self):
        self.primary = self.tb = self.phase = None
        self.secondary = []

    def remember(self, phase, error):
        if self.primary is None:
            self.primary, self.tb, self.phase = error, error.__traceback__, phase
        elif error is not self.primary:
            try:
                self.secondary.append({"phase": phase, "type": type(error).__name__})
            except BaseException:
                pass

    def close(self, phase, descriptor):
        if descriptor is not None:
            try:
                os.close(descriptor)
            except BaseException as error:
                self.remember(phase, error)

    def record(self):
        if self.primary is None:
            return None
        row = {"phase": self.phase, "type": type(self.primary).__name__,
               "message": None, "traceback": None, "diagnostic_complete": True}
        try:
            row["message"] = str(self.primary)[:1024]
        except BaseException as error:
            row["diagnostic_complete"] = False
            self.remember("format_primary_message", error)
        try:
            row["traceback"] = "".join(traceback.format_exception(
                type(self.primary), self.primary, self.tb))
        except BaseException as error:
            row["diagnostic_complete"] = False
            self.remember("format_primary_traceback", error)
        row["secondary"] = list(self.secondary)
        return row


def exec_child(argv, stdout, stderr):
    failure = FirstError()
    null = None
    try:
        os.setsid()
        null = os.open(os.devnull, os.O_RDONLY)
        os.dup2(null, 0)
        os.dup2(stdout, 1)
        os.dup2(stderr, 2)
    except BaseException as error:
        failure.remember("child_stdio", error)
    finally:
        failure.close("child_close_null", null)
        failure.close("child_close_stdout", stdout)
        failure.close("child_close_stderr", stderr)
    if failure.primary is None:
        try:
            os.execve(argv[0], argv, dict(os.environ))
        except BaseException as error:
            failure.remember("child_execve", error)
    try:
        raw = (json.dumps({"child_bootstrap_failure": failure.record()},
                          sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
        view = memoryview(raw)
        while view:
            count = os.write(2, view)
            if count <= 0:
                raise OSError("child diagnostic short write")
            view = view[count:]
    except BaseException as error:
        failure.remember("child_diagnostic", error)
    finally:
        os._exit(127)


def supervise_once(config, failure, monitor=None):
    if config["schema"]!="hepta.completion-supervisor-command.v1":
        raise ValueError("scientific command schema")
    argv = config["argv"]
    if (not isinstance(argv,list) or not argv or len(argv)>64
            or any(type(x) is not str or "\x00" in x for x in argv)
            or sum(map(len,argv))>32768 or not Path(argv[0]).is_absolute()):
        raise ValueError("bounded explicit scientific argv")
    seconds = config["deadline_seconds"]
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<seconds<=720:
        raise ValueError("scientific deadline must not exceed 720 seconds")
    rows,leader,cleanup = [],None,None
    timed_out,escaped,subreaper = False,False,False
    began = time.perf_counter()
    stdout = stderr = None
    try:
        become_subreaper()
        subreaper = True
        for name in (signal.SIGTERM,signal.SIGINT):
            signal.signal(name,interrupted)
        try:
            stdout = os.open(config["stdout"],os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            stderr = os.open(config["stderr"],os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            leader = os.fork()
            if leader==0:
                try:
                    exec_child(argv,stdout,stderr)
                finally:
                    os._exit(127)
        except BaseException as error:
            failure.remember("parent_launch",error)
        finally:
            failure.close("parent_close_stdout",stdout)
            failure.close("parent_close_stderr",stderr)
        if failure.primary is None:
            while True:
                live = reap(rows)
                if monitor is not None:
                    monitor()
                leader_rows = [row for row in rows if row["pid"]==leader]
                adopted = [row for row in rows if row["pid"]!=leader]
                if adopted or (leader_rows and live):
                    escaped = True
                    break
                if not live:
                    break
                if time.perf_counter()-began>=seconds:
                    timed_out = True
                    break
                time.sleep(.005)
    except BaseException as error:
        failure.remember("supervision",error)
    finally:
        if subreaper:
            # Every cleanup action is attempted; later errors cannot replace the first.
            for name in (signal.SIGTERM,signal.SIGINT):
                try:
                    signal.signal(name,signal.SIG_IGN)
                except BaseException as error:
                    failure.remember("cleanup_ignore_signal",error)
            try:
                cleanup = terminate_all(rows)
            except BaseException as error:
                failure.remember("terminate_all",error)
    leader_rows = [row for row in rows if row["pid"]==leader]
    leader_code = leader_rows[0]["returncode"] if len(leader_rows)==1 else None
    adopted = [row for row in rows if row["pid"]!=leader]
    affinity = address_space = None
    try:
        affinity = sorted(os.sched_getaffinity(0))
        address_space = list(resource.getrlimit(resource.RLIMIT_AS))
    except BaseException as error:
        failure.remember("resource_diagnostic",error)
    if monitor is not None and cleanup and cleanup.get("complete"):
        try:
            monitor(force=True)
        except BaseException as error:
            failure.remember("final_quiescent_output_gate", error)
    error = failure.record()
    complete = bool(subreaper and cleanup and cleanup["complete"])
    passed = complete and leader_code==0 and not timed_out and not escaped and not adopted and error is None
    return dict(schema="hepta.completion-scientific-supervision.v1",passed=passed,subreaper_readback=subreaper,
        supervisor_pid=os.getpid(),scientific_leader_pid=leader,scientific_exit_code=leader_code,
        scientific_deadline_seconds=seconds,scientific_seconds=time.perf_counter()-began,
        scientific_timeout=timed_out,leader_left_descendants=escaped,adopted_descendants=adopted,
        all_reaped=rows,cleanup=cleanup,complete_tree_quiescent=complete,error=error,
        affinity=affinity,per_process_rlimit_as=address_space,
        whole_tree_memory_enforcement="requires separate authoritative runtime receipt")


def supervise(config, monitor=None):
    failure = FirstError()
    try:
        return supervise_once(config, failure, monitor)
    except BaseException as error:
        failure.remember("supervisor_result_or_diagnostic", error)
        raise failure.primary.with_traceback(failure.tb)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config",required=True)
    parser.add_argument("--receipt",required=True)
    args = parser.parse_args()
    raw = Path(args.config).read_bytes()
    if len(raw)>65536:
        raise ValueError("supervisor command envelope cap")
    result = supervise(json.loads(raw))
    # No log or artifact size/hash reads occur before terminate_all proves ECHILD.
    with Path(args.receipt).open("x") as stream:
        json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(passed=result["passed"],complete_tree_quiescent=result["complete_tree_quiescent"],
                         scientific_exit_code=result["scientific_exit_code"])))
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
