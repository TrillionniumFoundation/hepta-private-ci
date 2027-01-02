"""Root-owned bounded child observer. No target import or mathematical evaluation."""
import os, pathlib, resource, signal, subprocess, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import owner_common as C

START = time.monotonic()
CHILD = None
REAPED = False
REQUESTED_SIGNAL = None

def requested(signum, frame):
    global REQUESTED_SIGNAL
    REQUESTED_SIGNAL = signum

def mask():
    return signal.pthread_sigmask(signal.SIG_BLOCK, C.HANDLED)

def cleanup():
    global REAPED
    note = {"killpg_sent": False, "killpg_absent": False, "child_reaped": REAPED}
    if CHILD is None or REAPED:
        return note
    try:
        os.killpg(CHILD.pid, signal.SIGKILL); note["killpg_sent"] = True
    except ProcessLookupError:
        note["killpg_absent"] = True
    deadline = time.monotonic()+2.0
    while not REAPED and time.monotonic() < deadline:
        prior = mask()
        try:
            pid, status = os.waitpid(CHILD.pid, os.WNOHANG)
            if pid:
                CHILD.returncode = os.waitstatus_to_exitcode(status)
                REAPED = True
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, prior)
        if not REAPED:
            time.sleep(0.01)
    note["child_reaped"] = REAPED
    return note

def main():
    global CHILD
    C.need(len(sys.argv) in (4,5), "EXACT_OUTER_ARGUMENTS")
    phase, cfg_path, freeze_sha = sys.argv[1:4]
    C.need(phase in ("metadata","science") and len(sys.argv) == (4 if phase == "metadata" else 5),
           "ONE_PHASE")
    allowed = os.sched_getaffinity(0); C.need(bool(allowed), "CPU_AFFINITY")
    os.sched_setaffinity(0, {min(allowed)})
    priority = os.getpriority(os.PRIO_PROCESS, 0)
    if priority < 15:
        os.nice(15-priority)
    resource.setrlimit(resource.RLIMIT_AS, (64*C.MIB,512*C.MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (38,42))
    resource.setrlimit(resource.RLIMIT_FSIZE, (C.FILE_CAP,C.FILE_CAP))
    for s in C.HANDLED:
        signal.signal(s, requested)
    signal.setitimer(signal.ITIMER_REAL, max(0.001,START+114-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,C.HANDLED)
    out=C.ROOT/(phase+"_outer_once")
    out.mkdir(mode=0o700);C.dirsync(C.ROOT)
    source_before=C.source_identity(freeze_sha)
    C.put(out/"SOURCE_BEFORE.json",C.wire(source_before))
    C.put(out/"INTENT.json",C.wire({"schema":"hepta.train30.mirror-release.outer-intent.v1",
        "execution_id":C.KEY,"phase":phase,"source_freeze_sha256":freeze_sha,
        "child_exit_success_gate_seconds":114,"cleanup_seconds":2,"automatic_retry":False,
        "parent_after_spawn_CPU_soft_hard":[1,2],"parent_AS_soft_bytes":64*C.MIB,
        "child_CPU_soft_hard":[38,40],"child_AS_bytes":448*C.MIB,
        "parent_pre_spawn_CPU_gate_seconds":1}))
    stdout_fd=stderr_fd=None
    observed_at=None;timed_out=False;failure=None;cleaned={}

    try:
        C.need(time.process_time()<1 and REQUESTED_SIGNAL is None and time.monotonic()-START<114,
               "PRE_SPAWN_CONTROL_BUDGET")
        stdout_fd=os.open(out/"STDOUT.txt",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        stderr_fd=os.open(out/"STDERR.txt",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        env={k:v for k,v in os.environ.items() if not k.startswith(("PYTHON","DYLD_"))
             and k not in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")}
        args=[sys.executable,"-I","-S","-B",str(C.ROOT/"run_once.py"),*sys.argv[1:]]
        previous=mask()
        try:
            CHILD=subprocess.Popen(args,cwd=C.ROOT,env=env,stdin=subprocess.DEVNULL,
                stdout=stdout_fd,stderr=stderr_fd,start_new_session=True,close_fds=True)
            resource.setrlimit(resource.RLIMIT_AS,(64*C.MIB,64*C.MIB))
            resource.setrlimit(resource.RLIMIT_CPU,(1,2))
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK,previous)
        while True:
            seen=os.waitid(os.P_PID,CHILD.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            now=time.monotonic()
            if seen is not None:
                observed_at=now-START
                timed_out=observed_at>=114 or REQUESTED_SIGNAL is not None
                break
            if now-START>=114 or REQUESTED_SIGNAL is not None:
                timed_out=True;break
            C.need(os.fstat(stdout_fd).st_size<=C.MIB and os.fstat(stderr_fd).st_size<=C.MIB,
                   "STDIO_CAP")
            time.sleep(0.02)
    except BaseException as exc:
        failure={"error_class":type(exc).__name__,"message":str(exc)[:512]}
    finally:
        cleaned=cleanup()
        for fd in (stdout_fd,stderr_fd):
            if fd is not None:
                try:os.fsync(fd)
                finally:os.close(fd)
        C.dirsync(out)
    post_errors=[]
    after=C.source_after(source_before)
    C.put(out/"SOURCE_AFTER.json",C.wire(after))
    source_same=after==source_before
    C.put(out/"SOURCE_DIFF.json",C.wire({"equal":source_same,
        "before_sha256":C.identity(C.wire(source_before))["sha256"],
        "after_sha256":C.identity(C.wire(after))["sha256"]}))
    logs={}
    for n in ("STDOUT.txt","STDERR.txt"):
        p=out/n
        if p.exists():
            logs[n]=C.regular(p,cap=C.MIB,keep=False)
        else:
            post_errors.append("MISSING_"+n)
    actual=C.ROOT/("metadata_once" if phase=="metadata" else "actual_once")
    manifest_checked=False
    terminal=None
    try:
        mr=C.regular(actual/"EVIDENCE_MANIFEST.json")
        manifest=C.json_load(mr)
        C.need(manifest["execution_id"]==C.KEY and manifest["phase"]==phase
               and manifest["self_excluded"] is True,"CHILD_MANIFEST_IDENTITY")
        current=C.inventory(actual)
        wanted=[r for r in current["files"] if r["path"]!="EVIDENCE_MANIFEST.json"]
        C.need(manifest["files"]==wanted,"CHILD_COMPLETE_MEMBER_HASHES")
        terminal=C.json_load(C.regular(actual/"TERMINAL.json"))
        C.need(terminal["execution_id"]==C.KEY and terminal["phase"]==phase,
               "CHILD_TERMINAL_IDENTITY")
        manifest_checked=True
    except BaseException as exc:
        post_errors.append("CHILD_CUSTODY_"+type(exc).__name__)
    self_usage=resource.getrusage(resource.RUSAGE_SELF)
    child_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    total_cpu=self_usage.ru_utime+self_usage.ru_stime+child_usage.ru_utime+child_usage.ru_stime
    success=(CHILD is not None and REAPED and CHILD.returncode==0 and not timed_out
        and REQUESTED_SIGNAL is None and failure is None and source_same
        and not post_errors and manifest_checked and observed_at is not None
        and observed_at<114 and total_cpu<=40)
    observation={"schema":"hepta.train30.mirror-release.outer-observation.v1","execution_id":C.KEY,
        "phase":phase,"success":success,"child_exit_code":None if CHILD is None else CHILD.returncode,
        "child_reaped":REAPED,"timed_out":timed_out,"requested_signal":REQUESTED_SIGNAL,
        "observed_child_exit_seconds":observed_at,"elapsed_before_observation":time.monotonic()-START,
        "source_equal":source_same,"logs":logs,"child_manifest_checked":manifest_checked,
        "failure":failure,"post_errors":post_errors,"cleanup":cleaned,
        "CPU_self_seconds":self_usage.ru_utime+self_usage.ru_stime,
        "CPU_children_seconds":child_usage.ru_utime+child_usage.ru_stime,
        "CPU_total_seconds":total_cpu,
        "outer_external_exit_still_required":True,
        "observation_boundary":"before observation write, final tree readback and final fsync",
        "final_stdout_and_external_exit_required":True,
        "all_exact_LPs_verified":bool(terminal and terminal.get("all_exact_LPs_verified")),
        "provider_or_actual_backend_claimed":False}
    raw=C.wire(observation)
    before_final=C.full_task_output_inventory()
    C.need(before_final["bytes"]+len(raw)<=C.TREE_CAP and before_final["count"]+1<=C.FILE_COUNT,
           "FINAL_OBSERVATION_INCLUDED_IN_TOTAL")
    C.put(out/"OBSERVATION.json",raw)
    C.full_task_output_inventory()
    C.dirsync(out);C.dirsync(C.ROOT)
    final_self=resource.getrusage(resource.RUSAGE_SELF)
    final_child=resource.getrusage(resource.RUSAGE_CHILDREN)
    final_cpu=final_self.ru_utime+final_self.ru_stime+final_child.ru_utime+final_child.ru_stime
    final_signal=REQUESTED_SIGNAL
    success=bool(success and final_signal is None and final_cpu<=40)
    signal.setitimer(signal.ITIMER_REAL,0)
    os.write(1,C.wire({"execution_id":C.KEY,"phase":phase,"success":success,
                     "child_exit_code":None if CHILD is None else CHILD.returncode,
                     "child_reaped":REAPED,"observation":C.identity(raw),
                     "observation_is_pre_finalization":True,"final_gate_after_fsync":True,
                     "final_requested_signal":final_signal,"final_CPU_total_seconds":final_cpu,
                     "actual_external_exit_still_required":True}))
    # A signal or CPU overrun during stdout also makes the real exit nonzero.
    exit_self=resource.getrusage(resource.RUSAGE_SELF)
    exit_child=resource.getrusage(resource.RUSAGE_CHILDREN)
    exit_cpu=exit_self.ru_utime+exit_self.ru_stime+exit_child.ru_utime+exit_child.ru_stime
    return 0 if success and REQUESTED_SIGNAL is None and exit_cpu<=40 else 1

if __name__=="__main__":
    raise SystemExit(main())
