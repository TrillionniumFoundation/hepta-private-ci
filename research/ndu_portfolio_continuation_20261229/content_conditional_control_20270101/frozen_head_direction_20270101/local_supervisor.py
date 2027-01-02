"""New local Linux subreaper with observed RSS termination; not ROG cgroup.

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



def aggregate_owned_rss():
    """Non-atomic RSS snapshot of this dedicated supervisor and descendants."""
    own,rows = os.getpid(),{}
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            f = (path/"stat").read_text().rpartition(") ")[2].split()
            rows[int(path.name)] = (int(f[1]),max(0,int(f[21]))*os.sysconf("SC_PAGE_SIZE"))
        except (FileNotFoundError,ProcessLookupError,PermissionError):
            continue
    if own not in rows:
        raise RuntimeError("supervisor RSS identity unavailable")
    members = {own}
    while True:
        more = {pid for pid,(ppid,_) in rows.items() if ppid in members}
        if more <= members:
            break
        members |= more
    return sum(rows[pid][1] for pid in members),sorted(members)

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


def terminate_all(rows,seconds=5):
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


def supervise(config):
    if config["schema"]!="hepta.local-rss-supervisor-command.v1":
        raise ValueError("scientific command schema")
    argv = config["argv"]
    if (not isinstance(argv,list) or not argv or len(argv)>64
            or any(type(x) is not str or "\x00" in x for x in argv)
            or sum(map(len,argv))>32768 or not Path(argv[0]).is_absolute()):
        raise ValueError("bounded explicit scientific argv")
    seconds = config["deadline_seconds"]
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<seconds<=540:
        raise ValueError("scientific deadline must not exceed 540 seconds")
    cap = config["rss_threshold_bytes"]
    if type(cap) is not int or not 1 <= cap <= 2*1024**3:
        raise ValueError("RSS observation threshold must not exceed two GiB")
    rows,leader,cleanup,error = [],None,None,None
    timed_out,escaped,subreaper = False,False,False
    rss_exceeded,peak,samples,max_owned,next_sample = False,0,0,0,0.0
    began = time.perf_counter()
    try:
        become_subreaper()
        subreaper = True
        for name in (signal.SIGTERM,signal.SIGINT):
            signal.signal(name,interrupted)
        stdout = os.open(config["stdout"],os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        stderr = os.open(config["stderr"],os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:
            expected_parent = os.getpid()
            leader = os.fork()
            if leader==0:
                try:
                    libc = ctypes.CDLL(None,use_errno=True)
                    if libc.prctl(1,signal.SIGKILL,0,0,0)!=0:
                        raise OSError(ctypes.get_errno(),"PR_SET_PDEATHSIG")
                    if os.getppid()!=expected_parent:
                        os._exit(126)
                    os.setsid()
                    null = os.open(os.devnull,os.O_RDONLY)
                    os.dup2(null,0)
                    os.dup2(stdout,1)
                    os.dup2(stderr,2)
                    os.close(null)
                    os.close(stdout)
                    os.close(stderr)
                    os.execve(argv[0],argv,dict(os.environ))
                except BaseException:
                    traceback.print_exc()
                    os._exit(127)
        finally:
            os.close(stdout)
            os.close(stderr)
        while True:
            live = reap(rows)
            leader_rows = [row for row in rows if row["pid"]==leader]
            adopted = [row for row in rows if row["pid"]!=leader]
            if adopted or (leader_rows and live):
                escaped = True
                break
            if not live:
                break
            now = time.perf_counter()
            if now >= next_sample:
                observed,members = aggregate_owned_rss()
                if leader not in members:
                    raise RuntimeError("live owned leader missing from RSS snapshot")
                peak,samples,max_owned = max(peak,observed),samples+1,max(max_owned,len(members))
                if len(members)>2:
                    escaped = True
                    break
                if observed>cap:
                    rss_exceeded = True
                    break
                next_sample = now+.05
            if now-began>=seconds:
                timed_out = True
                break
            time.sleep(.005)
    except Exception as exc:
        error = dict(type=type(exc).__name__,message=str(exc)[:1024],traceback=traceback.format_exc())
    finally:
        if subreaper:
            # Avoid a second interrupt escaping mandatory descendant cleanup.
            for name in (signal.SIGTERM,signal.SIGINT):
                signal.signal(name,signal.SIG_IGN)
            cleanup = terminate_all(rows)
    leader_rows = [row for row in rows if row["pid"]==leader]
    leader_code = leader_rows[0]["returncode"] if len(leader_rows)==1 else None
    adopted = [row for row in rows if row["pid"]!=leader]
    complete = bool(subreaper and cleanup and cleanup["complete"])
    passed = complete and leader_code==0 and not timed_out and not escaped and not adopted and not rss_exceeded and error is None
    return dict(schema="hepta.local-rss-scientific-supervision.v1",passed=passed,subreaper_readback=subreaper,
        supervisor_pid=os.getpid(),scientific_leader_pid=leader,scientific_exit_code=leader_code,
        scientific_deadline_seconds=seconds,scientific_seconds=time.perf_counter()-began,
        scientific_timeout=timed_out,leader_left_descendants=escaped,adopted_descendants=adopted,
        all_reaped=rows,cleanup=cleanup,complete_tree_quiescent=complete,error=error,
        affinity=sorted(os.sched_getaffinity(0)),per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        whole_tree_memory_enforcement="non-atomic RSS observation and termination, not cgroup",
        rss_threshold_bytes=cap,rss_limit_exceeded=rss_exceeded,rss_samples=samples,
        peak_observed_aggregate_rss_bytes=peak,maximum_observed_owned_processes=max_owned,
        rss_sample_target_interval_seconds=.05,
        rss_scope="dedicated supervisor and its current descendants",
        rss_shared_pages_may_be_double_counted=True,rss_overshoot_between_samples_possible=True,
        rss_peak_is_not_continuous_peak=True,cgroup_memory_hard_limit_claimed=False,
        cgroup_cpu_quota_claimed=False,
        child_parent_death_signal="SIGKILL; not itself a quiescence proof")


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
