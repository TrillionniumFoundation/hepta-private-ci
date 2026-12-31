"""One exclusive child; fixed arithmetic qualification and no retry."""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

AS=536870912
MAX_FILE=16777216
CPU=(10,12)
OUTER=30
CHILD_WALL=20
LIMITS={"address_space_per_process_bytes":AS,"child_cpu_soft_seconds":10,
 "child_cpu_hard_seconds":12,"controller_cpu_soft_seconds":10,
 "controller_cpu_hard_seconds":12,"aggregate_cpu_postcheck_seconds":10,
 "child_wall_seconds":20,"outer_wall_seconds":30,"termination_grace_seconds":1,
 "kill_reap_grace_seconds":2,"single_file_bytes":MAX_FILE,
 "directory_postwrite_acceptance_bytes":MAX_FILE}

class OuterDeadline(Exception):
    pass

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),
        ensure_ascii=False,allow_nan=False)+"\n").encode()

def read(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_size>limit:
            raise ValueError("bounded regular input required")
        parts=[];total=0
        while True:
            part=os.read(fd,min(65536,limit-total+1))
            if not part:break
            total+=len(part)
            if total>limit:raise ValueError("input byte cap")
            parts.append(part)
        b=os.fstat(fd)
        identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if total!=a.st_size or identity(a)!=identity(b):
            raise ValueError("input changed during read")
        return b"".join(parts)
    finally:
        os.close(fd)

def create(path,value):
    raw=encode(value)
    if len(raw)>MAX_FILE:raise ValueError("output byte cap")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        pending=memoryview(raw)
        while pending:
            amount=os.write(fd,pending)
            if amount<=0:raise OSError("zero output write")
            pending=pending[amount:]
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes":len(raw),"sha256":sha(raw)}

def guard(root,plan,plan_path,plan_sha):
    rows=[]
    for item in plan["frozen_files"]:
        rel=Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("invalid relative input path")
        path=root/rel
        if not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("input path escape")
        raw=read(path,item["bytes"])
        pin={"path":item["path"],"bytes":len(raw),"sha256":sha(raw)}
        if pin!=item:raise ValueError("frozen input changed: "+item["path"])
        rows.append(pin)
    raw=read(plan_path,1048576)
    if sha(raw)!=plan_sha:raise ValueError("plan changed")
    rows.append({"path":str(plan_path.relative_to(root)),"bytes":len(raw),"sha256":sha(raw)})
    interp=plan["interpreter"];path=Path(interp["path"])
    if Path(sys.executable).resolve()!=path.resolve():
        raise ValueError("actual interpreter mismatch")
    raw=read(path,interp["bytes"])
    pin={"path":str(path),"bytes":len(raw),"sha256":sha(raw)}
    if pin!=interp:raise ValueError("interpreter changed")
    rows.append(pin)
    return rows

def set_limits():
    resource.setrlimit(resource.RLIMIT_AS,(AS,AS))
    resource.setrlimit(resource.RLIMIT_CPU,CPU)
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_FILE,MAX_FILE))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{0})

def alarm(signum,frame):
    raise OuterDeadline("outer 30 second wall alarm")

def probe(pgid):
    try:
        os.killpg(pgid,0)
        return {"pgid":pgid,"exists":True,"errno":None}
    except ProcessLookupError as e:
        return {"pgid":pgid,"exists":False,"errno":e.errno}
    except PermissionError as e:
        return {"pgid":pgid,"exists":None,"errno":e.errno}

def cleanup(proc,signals):
    """Address only the group created by the single child Popen."""
    if proc.poll() is None or probe(proc.pid)["exists"] is True:
        try:
            os.killpg(proc.pid,signal.SIGTERM)
            signals.append({"signal":"SIGTERM","pgid":proc.pid})
        except ProcessLookupError:
            pass
        try:proc.wait(timeout=1)
        except subprocess.TimeoutExpired:pass
        if probe(proc.pid)["exists"] is True:
            try:
                os.killpg(proc.pid,signal.SIGKILL)
                signals.append({"signal":"SIGKILL","pgid":proc.pid})
            except ProcessLookupError:
                pass
        if proc.poll() is None:proc.wait(timeout=2)
    else:
        proc.wait(timeout=0)
    return probe(proc.pid)

def inventory(output):
    rows=[];total=0
    for path in sorted(output.iterdir(),key=lambda p:p.name):
        s=path.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>MAX_FILE:
            raise ValueError("exclusive bounded output required")
        rows.append({"name":path.name,"bytes":s.st_size});total+=s.st_size
    if total>MAX_FILE:raise ValueError("directory post-write acceptance cap")
    return {"files":rows,"total_bytes":total}

def cpu_total():
    own=resource.getrusage(resource.RUSAGE_SELF)
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    return own.ru_utime+own.ru_stime+child.ru_utime+child.ru_stime

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--plan",required=True)
    parser.add_argument("--plan-sha256",required=True)
    a=parser.parse_args()
    plan_path=Path(a.plan).resolve(strict=True);root=plan_path.parent.parent
    raw=read(plan_path,1048576)
    if sha(raw)!=a.plan_sha256:raise ValueError("initial plan pin mismatch")
    plan=json.loads(raw)
    if plan["output_namespace"]!="first_run_v1" or plan["cpu_affinity"]!=[0]:
        raise ValueError("fixed namespace and CPU required")
    if plan["limits"]!=LIMITS or 0 not in os.sched_getaffinity(0):
        raise ValueError("resource contract or CPU unavailable")
    set_limits();os.umask(0o077)
    output=root/"first_run_v1"
    os.mkdir(output,0o700)
    started=time.monotonic_ns();started_wall=time.time_ns()
    proc=None;signals=[];failure=None;before=None;after=None
    qualification=None;initial_group=None;final_group=None;timed_out=False
    create(output/"INTENT.json",{"schema":"a053.conditional-guard.intent.v1",
        "attempt":plan["attempt"],"plan_sha256":a.plan_sha256,
        "started_monotonic_ns":started,"started_time_ns":started_wall,
        "exclusive_output":True,"one_child_only":True,"retry":False,"limits":LIMITS})
    signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,OUTER)
    try:
        before=guard(root,plan,plan_path,a.plan_sha256)
        create(output/"INPUTS_BEFORE.json",before)
        command=[plan["interpreter"]["path"],"-I","-B",str(root/plan["qualifier"]),
            "--plan",str(plan_path),"--plan-sha256",a.plan_sha256]
        if command!=plan["child_argv_prefix"]+[a.plan_sha256]:raise ValueError("child argv mismatch")
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
            "PYTHONDONTWRITEBYTECODE":"1","PYTHONHASHSEED":"0",
            "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
        with (output/"STDOUT.txt").open("xb",buffering=0) as out, (output/"STDERR.txt").open("xb",buffering=0) as err:
            proc=subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.DEVNULL,
                stdout=out,stderr=err,start_new_session=True,close_fds=True,preexec_fn=set_limits)
            initial_group=probe(proc.pid)
            try:proc.wait(timeout=CHILD_WALL)
            except subprocess.TimeoutExpired:
                timed_out=True
                raise TimeoutError("child 20 second wall deadline")
            os.fsync(out.fileno());os.fsync(err.fileno())
        final_group=probe(proc.pid)
        if final_group["exists"] is not False:
            raise RuntimeError("owned group remained after child exit")
        if proc.returncode!=0:raise RuntimeError("qualification child nonzero")
        qualification=json.loads(read(output/"QUALIFICATION_RESULT.json",1048576))
        if (qualification["passed"] is not True or qualification["candidate_calls"]!=112
            or qualification["candidate_initializations"]!=1
            or qualification["reference_initializations"]!=1
            or qualification["reference_records"]!=112 or qualification["failed_assertions"]!=0):
            raise RuntimeError("actual qualification gate failed")
        for name,wanted in plan["reference_expected"].items():
            if qualification["reference_metrics"][name]!=wanted:
                raise RuntimeError("reference work count: "+name)
    except BaseException as e:
        failure={"type":type(e).__name__,"message":str(e),
            "traceback":traceback.format_exc()[-10000:]}
    finally:
        if proc is not None:
            try:final_group=cleanup(proc,signals)
            except BaseException as e:
                failure=failure or {"phase":"cleanup","type":type(e).__name__,"message":str(e)}
        try:
            after=guard(root,plan,plan_path,a.plan_sha256)
            create(output/"INPUTS_AFTER.json",after)
            if before is not None and before!=after:raise ValueError("input identities changed")
        except BaseException as e:
            failure=failure or {"phase":"after_guard","type":type(e).__name__,"message":str(e)}
    ended=time.monotonic_ns()
    own=resource.getrusage(resource.RUSAGE_SELF);child=resource.getrusage(resource.RUSAGE_CHILDREN)
    usage={"controller_user_seconds":own.ru_utime,"controller_system_seconds":own.ru_stime,
        "child_user_seconds":child.ru_utime,"child_system_seconds":child.ru_stime,
        "aggregate_cpu_seconds":cpu_total(),"controller_maxrss_kib":own.ru_maxrss,
        "children_maxrss_kib":child.ru_maxrss}
    clean=(proc is not None and proc.returncode is not None and final_group is not None
        and final_group["exists"] is False and final_group["errno"]==errno.ESRCH)
    prelim=(failure is None and proc is not None and proc.returncode==0 and clean
        and not signals and not timed_out and before is not None and before==after
        and ended-started<=OUTER*10**9 and usage["aggregate_cpu_seconds"]<=10)
    result={"schema":"a053.conditional-guard.supervisor-result.v1","attempt":plan["attempt"],
        "passed_before_final_stores":bool(prelim),"failure":failure,
        "child_count":int(proc is not None),"child_pid":None if proc is None else proc.pid,
        "child_returncode":None if proc is None else proc.returncode,
        "direct_child_reaped":proc is not None and proc.returncode is not None,
        "owned_group_initial":initial_group,"owned_group_final":final_group,
        "owned_cleanup_complete":clean,"signals":signals,"timed_out":timed_out,
        "input_guards_identical":before is not None and before==after,
        "elapsed_ns":ended-started,"usage":usage,"limits":LIMITS,
        "cpu_affinity":sorted(os.sched_getaffinity(0)),
        "memory_scope":"RLIMIT_AS per process, not aggregate cgroup memory",
        "directory_cap_scope":"post-write acceptance, not filesystem quota",
        "alarm_scope":"30s alarm initiates failure cleanup; normal success requires total <=30s",
        "output_inventory_before_final_stores":inventory(output),
        "candidate_calls":None if qualification is None else qualification["candidate_calls"],
        "reference_records":None if qualification is None else qualification["reference_records"],
        "new_labels":0,"new_scientific_samples":0,"model_calls":0,
        "old_panel_calls":0,"native_git_calls":0,"network_calls":0,"retry_count":0}
    result_pin=create(output/"SUPERVISOR_RESULT.json",result)
    elapsed=time.monotonic_ns()-started
    final={"schema":"a053.conditional-guard.final-event.v1","attempt":plan["attempt"],
        "supervisor_result_pin":result_pin,"elapsed_ns":elapsed,
        "passed_before_own_store":bool(prelim and elapsed<=OUTER*10**9),
        "scope":"includes result store; excludes this record and later terminal observation",
        "actual_tool_exit_still_required":True}
    final_pin=create(output/"FINAL_EVENT.json",final)
    observed=inventory(output)
    names={r["name"] for r in observed["files"]}
    names_ok=names==set(plan["normal_outputs"])-{"POST_FINAL_OBSERVATION.json"}
    elapsed=time.monotonic_ns()-started
    post={"schema":"a053.conditional-guard.post-final-observation.v1","attempt":plan["attempt"],
        "final_event_pin":final_pin,"elapsed_ns_before_own_store":elapsed,
        "closed_normal_output_set_before_own_store":names_ok,"observed_files":observed,
        "failure_record_present":"CHILD_FAILURE.json" in names,
        "passed_before_own_store":bool(final["passed_before_own_store"] and names_ok
            and elapsed<=OUTER*10**9),"scope":"actual terminal stdout and exit are separate"}
    create(output/"POST_FINAL_OBSERVATION.json",post)
    full=inventory(output);elapsed=time.monotonic_ns()-started;cpu=cpu_total()
    passed=(post["passed_before_own_store"] and elapsed<=OUTER*10**9 and cpu<=10
        and {r["name"] for r in full["files"]}==set(plan["normal_outputs"]))
    signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps({"attempt":plan["attempt"],"passed":bool(passed),
        "child_returncode":None if proc is None else proc.returncode,
        "owned_cleanup_complete":clean,"elapsed_ns_after_final_store":elapsed,
        "aggregate_cpu_seconds":cpu,"output_files":len(full["files"]),
        "output_bytes":full["total_bytes"],"retry_count":0},sort_keys=True))
    return 0 if passed else 1

if __name__=="__main__":
    raise SystemExit(main())
