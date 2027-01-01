"""One-child process-group owner for the frozen exact training-ray analysis."""
import time
ENTRY=time.monotonic()
import resource,signal
def early_alarm(_s,_f): raise TimeoutError("Owner absolute deadline")
signal.signal(signal.SIGALRM,early_alarm)
signal.signal(signal.SIGTERM,early_alarm)
signal.setitimer(signal.ITIMER_REAL,max(.001,ENTRY+30-time.monotonic()))
for k,soft_cap,hard_cap in ((resource.RLIMIT_CPU,3,20),(resource.RLIMIT_AS,128<<20,512<<20),
                           (resource.RLIMIT_FSIZE,2<<20,4<<20),(resource.RLIMIT_CORE,0,0)):
    old_soft,old_hard=resource.getrlimit(k)
    if old_hard!=resource.RLIM_INFINITY and old_hard<hard_cap:
        raise RuntimeError("Host hard resource limit below child contract")
    resource.setrlimit(k,(soft_cap,hard_cap))
import argparse,hashlib,json,os,subprocess,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RUN_ID="bd719729-high-hazard-ray-training-analysis-rog-v2-once"
def need(ok,message):
    if not ok: raise ValueError(message)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def bound(d):
    need(set(d)=={"path","bytes","sha256"},"Exact descriptor")
    p=Path(d["path"])
    need(p.is_absolute() and p.is_file() and not p.is_symlink(),"Regular absolute source")
    raw=p.read_bytes()
    need(str(p.resolve())==d["path"] and len(raw)==d["bytes"] and sha(raw)==d["sha256"],"Frozen bytes "+str(p))
    return raw
def write_once(path,value):
    raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    need(len(raw)<=2<<20,"Bounded owner metadata")
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return dict(path=str(path),bytes=len(raw),sha256=sha(raw))
def observe(proc):
    need(proc.returncode is None,"Retain unreaped leader until final group signal")
    value=os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOWAIT|os.WNOHANG)
    need(value is None or value.si_pid==proc.pid,"Owned leader observation")
    return value
def exited(value):
    return value is not None and value.si_code in (os.CLD_EXITED,os.CLD_KILLED,os.CLD_DUMPED)
def cleanup_owned(proc,hard_deadline,terminal):
    need(not terminal["cleanup_attempted"],"One cleanup transaction only")
    terminal["cleanup_attempted"]=True
    blocked=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGTERM})
    problems=[]
    try:
        info=observe(proc)
        if not exited(info):
            terminal["term_group_attempts"]+=1
            try:os.killpg(proc.pid,signal.SIGTERM);terminal["term_group_delivered"]+=1
            except OSError as exc:
                if not isinstance(exc,ProcessLookupError) or not exited(observe(proc)):
                    problems.append("TERM group: "+repr(exc))
            grace=min(time.monotonic()+.75,hard_deadline-1.0)
            while not exited(info) and time.monotonic()<grace:
                time.sleep(min(.005,max(.001,grace-time.monotonic())))
                info=observe(proc)
        # This is the only final group signal. The original leader is still owned.
        info=observe(proc)
        terminal["final_kill_group_attempts"]+=1
        try:os.killpg(proc.pid,signal.SIGKILL);terminal["final_kill_group_delivered"]+=1
        except OSError as exc:
            if not isinstance(exc,ProcessLookupError) or not exited(info):
                problems.append("Final group kill: "+repr(exc))
        # Numeric group permission is consumed. Direct child cleanup may now reap.
        terminal["direct_kill_requests"]+=1
        try:proc.kill()
        except ProcessLookupError:pass
        left=hard_deadline-time.monotonic()
        need(left>0,"Hard cleanup deadline before wait")
        terminal["returncode"]=proc.wait(timeout=min(.5,left))
        terminal["child_reaped"]=True
        terminal["process_return_observations"]+=1
        terminal["cleanup_problems"]=problems
        terminal["cleanup_confirmed"]=not problems
        need(not problems,"Owned cleanup reported an error")
    finally:signal.pthread_sigmask(signal.SIG_SETMASK,blocked)
def main():
    success_deadline=ENTRY+30
    hard_deadline=ENTRY+32
    t=dict(schema="hepta.posterior-ray-training-analysis.outer.v2",execution_id=RUN_ID,
        status="running",analysis_accepted=False,process_launch_attempts=0,process_started=False,
        process_return_observations=0,returncode=None,child_reaped=False,cleanup_attempted=False,
        cleanup_confirmed=False,term_group_attempts=0,term_group_delivered=0,
        final_kill_group_attempts=0,final_kill_group_delivered=0,direct_kill_requests=0,
        timeout=False,external_sigterm_observed=False,owner_array_decodes=0,
        owner_helper_calls=0,owner_model_calls=0,owner_native_calls=0,production_adoptions=0)
    def alarm(sig,frame):
        t["timeout"]=True
        if sig==signal.SIGTERM:t["external_sigterm_observed"]=True
        raise TimeoutError("Owner deadline or cancellation")
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGTERM,alarm)
    signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    out=None;proc=None;args=None;consumed=[];freeze_raw=None;admission_raw=None
    try:
        parser=argparse.ArgumentParser(allow_abbrev=False)
        for name in ("freeze","freeze-sha256","admission","admission-sha256"):
            parser.add_argument("--"+name,required=True)
        args=parser.parse_args()
        need(Path(args.freeze).resolve()==ROOT/"SOURCE_FREEZE.json","Fixed freeze path")
        freeze_raw=Path(args.freeze).read_bytes()
        need(sha(freeze_raw)==args.freeze_sha256,"Exact new source freeze")
        frozen=json.loads(freeze_raw)
        need(frozen["schema"]=="hepta.posterior-ray-training-analysis.freeze.v1"
             and frozen["scientific_dispatch_authorized"] is False,"Freeze is not authority")
        paths=set()
        for item in frozen["files"]:
            d=item["descriptor"]
            need(d["path"] not in paths,"Unique input paths")
            paths.add(d["path"]);consumed.append((d,bound(d)))
        need(any(d["path"]==str(Path(__file__).resolve()) and b==Path(__file__).read_bytes()
                 for d,b in consumed),"Owner itself frozen")
        admission_raw=Path(args.admission).read_bytes()
        need(sha(admission_raw)==args.admission_sha256,"Exact root admission")
        a=json.loads(admission_raw)
        need(a["schema"]=="hepta.posterior-ray-training-analysis.admission.v1"
             and a["scientific_execution_admitted"] is True and a["execution_id"]==RUN_ID
             and a["freeze_sha256"]==args.freeze_sha256
             and a["output_directory"]==str(ROOT/"actual_once"),"New unique analysis authorization")
        need(a["limits"]==dict(internal_wall_seconds=25,cpu_seconds=20,address_space_bytes=512<<20,
             outer_wall_seconds=30,outer_kill_grace_seconds=2,max_output_bytes=8<<20),"Original numerical budget")
        need(a["outer_contract"]==dict(kind="python-pgid-owner-v2",success_wall_seconds=30,
             absolute_cleanup_wall_seconds=32,owner_cpu_seconds=3,owner_as_bytes=128<<20,
             child_cpu_seconds=20,child_as_bytes=512<<20,maximum_child_count=1,
             per_stream_log_bytes=65536,require_both_original_a_pass=True),"Fixed owner contract")
        need(a["external_host_supervision"]==dict(tool="h_process_start",host="rog",
             timeout_seconds=32,cpu_quota_percent=100,memory_max_bytes=768<<20),
             "Root must bind independent full-launch host supervision")
        for key in ("candidate_materialization_admitted","exposed_panel_analysis_admitted","score_or_guard_execution_admitted"):
            need(a[key] is False,"Read-only numerical scope")
        for key in ("source_review","materialization_receipt"):
            d=a[key];consumed.append((d,bound(d)))
        review=json.loads(bound(a["source_review"]))
        materialization=json.loads(bound(a["materialization_receipt"]))
        need(review["schema"]=="hepta.posterior-ray-training-analysis.source-review.v1"
             and review["review_pass"] is True and review["scientific_execution_admitted"] is True
             and review["freeze_sha256"]==args.freeze_sha256
             and review["materialization_receipt_sha256"]==a["materialization_receipt"]["sha256"],
             "Independent final source/input/environment review")
        need(materialization["schema"]=="hepta.posterior-ray-training-analysis.materialization.v1"
             and materialization["freeze_sha256"]==args.freeze_sha256
             and materialization["all_frozen_files_verified"] is True
             and materialization["target_analysis_calls"]==0,"Actual metadata-only readback")
        expected={x["descriptor"]["path"]:x["descriptor"] for x in frozen["files"]}
        actual={x["descriptor"]["path"]:x["descriptor"] for x in materialization["files"]
                if x["readback_exact"] is True}
        need(len(materialization["files"])==len(expected) and actual==expected,"Complete materialized closure")
        env_raw=(ROOT/"ENVIRONMENT_BINDING.json").read_bytes();env=json.loads(env_raw)
        need(sha(env_raw)==a["environment_binding_sha256"],"Measured environment binding")
        need(sys.version==env["python_version"] and sys.byteorder==env["sys_byteorder"]=="little","Python identity")
        need(dict(zip(("sysname","nodename","release","version","machine"),os.uname()))==env["uname"],"Measured host")
        need(str(Path(sys.executable).resolve())==env["python_executable"]["path"],"Actual interpreter path")
        for key in ("python_executable","numpy_init","numpy_core","supervisor_source"):
            need(env[key]["path"] in paths,"Environment file in closure")
            bound(env[key])
        need(env["supervisor_source"]["path"]==str(Path(__file__).resolve()),"This owner")
        cpu=env["selected_cpu"];need(type(cpu) is int and cpu in os.sched_getaffinity(0),"Bound CPU")
        os.sched_setaffinity(0,{cpu})
        need(signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"No implicit reaper")
        need(not (ROOT/"actual_once").exists(),"Numerical lease unused")
        pending=ROOT/"external_once";pending.mkdir(exist_ok=False);out=pending
        argv=[env["python_executable"]["path"],"-I","-B",str(ROOT/"analyze_training_rays.py")]+sys.argv[1:]
        write_once(out/"DISPATCH_INTENT.json",dict(execution_id=RUN_ID,owner_pid=os.getpid(),
            owner_argv=sys.argv,worker_argv=argv,freeze_sha256=args.freeze_sha256,
            admission_sha256=args.admission_sha256,started_monotonic=ENTRY,
            absolute_success_deadline=success_deadline,absolute_cleanup_deadline=hard_deadline,
            expected_helper_calls=2,production_adoptions=0))
        need(time.monotonic()<success_deadline,"Startup inside owner deadline")
        def child_limits():
            for k,c in ((resource.RLIMIT_CPU,20),(resource.RLIMIT_AS,512<<20),
                        (resource.RLIMIT_FSIZE,4<<20),(resource.RLIMIT_CORE,0)):
                resource.setrlimit(k,(c,c))
            os.sched_setaffinity(0,{cpu})
            signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})
        child_env={"PATH":os.defpath,"LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
                   "PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1",
                   "OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1"}
        need(env["child_environment_overrides"]==child_env,"Exact single-thread child environment")
        with (out/"stdout.txt").open("xb") as stdout,(out/"stderr.txt").open("xb") as stderr:
            try:
                blocked=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGTERM})
                try:
                    t["process_launch_attempts"]+=1
                    proc=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                        cwd=ROOT,env=child_env,start_new_session=True,preexec_fn=child_limits)
                    t.update(process_started=True,pid=proc.pid,pgid=proc.pid,worker_argv=argv,
                             elapsed_at_child_registration_seconds=time.monotonic()-ENTRY)
                    resource.setrlimit(resource.RLIMIT_CPU,(3,3))
                    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
                    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
                finally:signal.pthread_sigmask(signal.SIG_SETMASK,blocked)
                write_once(out/"PROCESS_STARTED.json",dict(pid=proc.pid,pgid=proc.pid,argv=argv,
                    execution_id=RUN_ID,absolute_cleanup_deadline=hard_deadline))
                while True:
                    if time.monotonic()>=success_deadline:
                        t["timeout"]=True;raise TimeoutError("Complete owner success deadline")
                    need(os.fstat(stdout.fileno()).st_size<=65536 and os.fstat(stderr.fileno()).st_size<=65536,
                         "Child log success bounds")
                    info=observe(proc)
                    if exited(info):
                        t["unreaped_terminal_observation"]=dict(si_code=info.si_code,si_status=info.si_status)
                        break
                    time.sleep(min(.005,max(.001,success_deadline-time.monotonic())))
            finally:
                # One absolute hard deadline, never two additive cleanup grace windows.
                signal.setitimer(signal.ITIMER_REAL,max(.001,hard_deadline-time.monotonic()))
                try:
                    if proc is not None:cleanup_owned(proc,hard_deadline,t)
                finally:
                    stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
                    need(os.fstat(stdout.fileno()).st_size<=65536 and os.fstat(stderr.fileno()).st_size<=65536,
                         "Final reaped-child log bounds")
        need(t["child_reaped"] and t["cleanup_confirmed"] and t["returncode"]==0,"Actual child exit and owned cleanup")
        need(not t["timeout"],"No timeout or cancellation")
        rr=(ROOT/"actual_once/RESULT.json").read_bytes()
        need(len(rr)<=4<<20,"Bounded result")
        value=json.loads(rr)
        t.update(worker_result_sha256=sha(rr),worker_result_bytes=len(rr),worker_status=value.get("status"),
                 parameter_analysis_completed=value.get("status")=="completed_parameter_analysis")
        need(value["status"]=="completed_parameter_analysis" and value["source_and_input_identity_pass"] is True,
             "Original exact parameter analysis completed")
        need(set(value["probes"])=={"hcsn","ewma"},"Exactly two original representations")
        original_pass={name:value["probes"][name]["original_a_pass"] for name in ("hcsn","ewma")}
        t["original_a_pass"]=original_pass
        if not all(v is True for v in original_pass.values()):
            t["failure_class"]="SOURCE_OR_CONSTRUCTION_DISCREPANCY"
        need(all(v is True for v in original_pass.values()) and value["original_exact_numeric_conditions_all_pass"] is True,
             "Both original a0 must pass before any interval is accepted")
        counts=value["counts"]
        need(counts["protected_interval_calls_attempted"]==counts["protected_interval_calls_completed"]==2,
             "Exactly two helper calls")
        for key in ("original_guard_calls","score_calls","head_calls","model_calls","fit_calls",
                    "optimizer_calls","candidate_materializations","exposed_1536_rows_decoded",
                    "target_ELF_loads","target_native_calls","production_adoptions"):
            need(type(counts[key]) is int and counts[key]==0,"Forbidden scientific operation "+key)
        inventory=[]
        for path in sorted((ROOT/"actual_once").iterdir()):
            need(path.is_file() and not path.is_symlink(),"Flat regular artifact")
            raw=path.read_bytes();need(len(raw)<=4<<20,"Per-artifact budget")
            inventory.append(dict(path=path.name,bytes=len(raw),sha256=sha(raw)))
        need(sum(x["bytes"] for x in inventory)<=8<<20,"Original complete output budget")
        write_once(out/"WORKER_ARTIFACT_MANIFEST.json",dict(files=inventory,excludes_external_owner=True))
        for d,raw in consumed:need(bound(d)==raw,"Frozen bytes unchanged after run")
        need(Path(args.freeze).read_bytes()==freeze_raw and Path(args.admission).read_bytes()==admission_raw,
             "Freeze/admission unchanged")
        need("numpy" not in sys.modules and "scipy" not in sys.modules and "torch" not in sys.modules,
             "Owner remained metadata-only")
        need(time.monotonic()<success_deadline,"All child/fsync/identity work inside owner success budget")
        t.update(status="completed",analysis_accepted=True,source_and_input_identity_pass=True,
                 worker_counts=counts,worker_artifact_count=len(inventory))
    except BaseException as exc:
        t.update(status="failed",analysis_accepted=False,error_type=type(exc).__name__,
                 error=str(exc),traceback=traceback.format_exc())
    finally:
        # cleanup_owned owns the sole numeric-PGID transaction; never retry after reaping.
        t["host_emergency_cleanup_required"]=bool(t["process_started"] and not t["child_reaped"])
        usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
        t["usage"]=dict(owner_user_cpu=usage.ru_utime,owner_system_cpu=usage.ru_stime,
            child_user_cpu=children.ru_utime,child_system_cpu=children.ru_stime,
            owner_maxrss_kib=usage.ru_maxrss,child_maxrss_kib=children.ru_maxrss,
            child_usage_after_reap=t["child_reaped"])
        t.update(elapsed_before_terminal_fsync_seconds=time.monotonic()-ENTRY,
            success_wall_seconds=30,absolute_cleanup_wall_seconds=32,
            root_full_launch_supervision_required="h_process_start timeout_seconds=32, exact request + actual terminal",
            worker_failed_counter_semantics="completed-batch lower bounds; not exact partial work or zero-prefix proof",
            previous_pass_file_never_overrides_nonzero_external_exit=True)
        if time.monotonic()>=success_deadline:
            t.update(status="failed",analysis_accepted=False,timeout=True)
        if out is not None:write_once(out/"EXTERNAL_TERMINAL.json",t)
    elapsed=time.monotonic()-ENTRY
    accepted=bool(t["analysis_accepted"] and t["child_reaped"] and t["returncode"]==0 and elapsed<30)
    signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps(dict(execution_id=RUN_ID,analysis_accepted=accepted,returncode=t["returncode"],
        child_reaped=t["child_reaped"],elapsed_including_terminal_fsync_seconds=elapsed,
        original_a_pass=t.get("original_a_pass"),production_adoptions=0),sort_keys=True))
    return 0 if accepted else 1
if __name__=="__main__":sys.exit(main())
