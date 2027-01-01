"""Owned one-shot CTMC controller with a gated child and complete deadline."""
import hashlib
import json
import math
import os
import pathlib
from fractions import Fraction
from decimal import Decimal
import resource
import signal
import subprocess
import sys
import time
import traceback
import uuid
import zipfile
from datetime import datetime, timezone

STARTED=globals().get("PAYLOAD_STARTED",time.perf_counter())
DEADLINE=STARTED+240.
MIB=1<<20
PARENT_MIN,PARENT_MAX,CHILD_BYTES=256*MIB,4096*MIB,1024*MIB
FILE_BYTES,ARTIFACT_BYTES=64*MIB,32*MIB
CHILD_CPU=(185,190)
ROOT=pathlib.Path.cwd()/("hcsn_ctmc_uniform_"+SOURCE_COMMIT[:12]+"_replica_v2")
REPO,OUT=ROOT/"source",ROOT/"science"
WRAPPER={"schema":"hepta.hcsn.ctmc-uniform-wrapper.v1",
    "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
    "source_commit":SOURCE_COMMIT,"request_id":REQUEST_ID,
    "provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
    "provider_identity_authority":"External HeptaRuntime dispatch/collection receipt",
    "status":"preparing","accepted":False,"child_attempts":0,"child_processes_started":0,
    "science_gate_writes":0,"gate_write_intent":False,
    "wrapper_deadline_seconds":240,"scientific_budget_seconds":180,
    "child_soft_timeout_seconds":225,"child_hard_timeout_seconds":240,
    "parent_extra_cpu_seconds":[60,65],"child_cpu_seconds":list(CHILD_CPU),
    "single_file_limit_bytes":FILE_BYTES,"artifact_profile_bytes":ARTIFACT_BYTES,
    "parent_min_as_bytes":PARENT_MIN,"parent_max_as_bytes":PARENT_MAX,
    "new_gaussian_evaluations":0,"new_reference_evaluations":0,"saved_reference_rows":0,
    "source_progress":[],"artifact_reads":[],"source_sha256":{},"parent_signals":[],
    "global_deadline_triggered":False,"soft_timeout_triggered":False,
    "hard_timeout_triggered":False,
    "provider_release":"External original-request inspect/collect must confirm release",
    "memory_scope":"Actual parent hard budget B plus child hard 1 GiB; never total 1 GiB",
    "durability_scope":"Journal stages are fsynced. Arrays may remain only in RAM until finally archive; hard kill leaves unarchived work unknown."}
child=None
child_identity=None
child_started=None
gate_read=gate_write=None
science=receipt=limits=None
inner_verified=False
parent_stop_raised=False
cleanup_active=False

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

def check_deadline(stage):
    elapsed=time.perf_counter()-STARTED
    if elapsed>=240.:
        WRAPPER.update(global_deadline_triggered=True,deadline_stage=stage,
                       deadline_observed_seconds=elapsed)
        raise TimeoutError("Complete wrapper deadline, including archive")

def parent_stop(signum,frame):
    global parent_stop_raised
    WRAPPER["parent_signals"].append({"number":signum,"seconds":time.perf_counter()-STARTED})
    if signum==signal.SIGALRM:
        WRAPPER["global_deadline_triggered"]=True
    if cleanup_active:
        return
    parent_stop_raised=True
    raise RuntimeError("Owned controller interrupted by signal "+str(signum))

def identity(pid):
    tail=pathlib.Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")",1)[1].split()
    return {"pid":pid,"pgid":os.getpgid(pid),"start_ticks":int(tail[19])}

def memory():
    result={}
    for line in pathlib.Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:","VmRSS:","VmPeak:")):
            key,value=line.split(":",1)
            result[key+"_bytes"]=int(value.split()[0])*1024
    use=resource.getrusage(resource.RUSAGE_SELF)
    result.update(peak_rss_bytes=use.ru_maxrss*1024,user_cpu_seconds=use.ru_utime,
                  system_cpu_seconds=use.ru_stime)
    return result

def pin_threads(cpu):
    for _ in range(3):
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                os.sched_setaffinity(int(item.name),{cpu})
            except ProcessLookupError:
                pass
        masks={}
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                masks[item.name]=sorted(os.sched_getaffinity(int(item.name)))
            except ProcessLookupError:
                pass
        if masks and all(mask==[cpu] for mask in masks.values()):
            return masks
    raise RuntimeError("Every owned parent thread must share the one admitted CPU")

def parent_resources(cpu=None):
    try:
        return {"status":"observed","identity":identity(os.getpid()),
            "affinity":sorted(os.sched_getaffinity(0)),
            "thread_affinities":pin_threads(cpu) if cpu is not None else {},
            "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "memory":memory()}
    except Exception as error:
        return {"status":"unavailable","error_type":type(error).__name__,"error":str(error)}

def dump(path,value):
    temporary=path.with_suffix(path.suffix+".new")
    with temporary.open("w",encoding="utf-8") as handle:
        json.dump(value,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)

def sha(path):
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            check_deadline("hash:"+path.name)
            chunk=handle.read(1<<20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

def read_result(path):
    record={"path":str(path.relative_to(ROOT)),"status":"started"}
    WRAPPER["artifact_reads"].append(record)
    if not path.exists():
        record["status"]="missing"
        return None
    try:
        check_deadline("read:"+path.name)
        require(path.stat().st_size<=FILE_BYTES,"Result exceeds the admitted single-file cap")
        record.update(bytes=path.stat().st_size,sha256=sha(path))
        value=json.loads(path.read_text(encoding="utf-8"))
        require(isinstance(value,dict),"A result object is required")
        record["status"]="completed"
        return value
    except Exception as error:
        record.update(status="unreadable",error_type=type(error).__name__,error=str(error))
        return None

def terminate_and_reap(process,expected,reason,grace_seconds=0.):
    record={"reason":reason,"needed":process is not None and process.poll() is None}
    WRAPPER.setdefault("termination_attempts",[]).append(record)
    if process is None:
        record["confirmed"]=True
        return
    for sig,grace in ((signal.SIGTERM,grace_seconds),(signal.SIGKILL,10.)):
        if process.poll() is not None:
            break
        if sig==signal.SIGTERM and grace<=0:
            continue
        try:
            current=identity(process.pid)
            if expected is None:
                # A not-yet-reaped direct child cannot have its PID reused.
                tail=pathlib.Path("/proc/"+str(process.pid)+"/stat").read_text().rsplit(")",1)[1].split()
                if int(tail[1])==os.getpid() and current["pgid"]==process.pid:
                    expected=current
                    record["late_owned_identity"]=current
        except (ProcessLookupError,FileNotFoundError):
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            break
        if expected is None or current!=expected or current["pgid"]!=process.pid:
            record.update(identity_mismatch=True,observed_identity=current)
            break
        try:
            os.killpg(process.pid,sig)
            record.setdefault("signals",[]).append(sig.name)
            if sig==signal.SIGKILL:
                WRAPPER["owned_kill_used"]=True
        except ProcessLookupError:
            record["group_already_absent"]=True
        try:
            process.wait(timeout=max(.001,grace))
        except subprocess.TimeoutExpired:
            continue
    record.update(confirmed=process.poll() is not None,returncode=process.returncode)

if any((pathlib.Path.cwd()/name).exists() for name in
       ("CTMC_UNIFORM_RESULTS.zip","CTMC_UNIFORM_RECEIPT.json")):
    print(json.dumps({"status":"rejected_existing_artifacts","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0}),flush=True)
    raise SystemExit(2)
try:
    ROOT.mkdir(exist_ok=False)
except FileExistsError:
    print(json.dumps({"status":"rejected_existing_run","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0,
        "instruction":"Inspect the original request; never rerun this payload."}),flush=True)
    raise SystemExit(2)

cpu=None
parent_limit=None
parent_cpu=None
try:
    require(sys.platform=="linux","Fixed Linux resource environment")
    for name in ("SIGTERM","SIGXCPU","SIGXFSZ","SIGALRM"):
        signal.signal(getattr(signal,name),parent_stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,DEADLINE-time.perf_counter()))
    REPO.mkdir()
    before=parent_resources()
    require(before["status"]=="observed" and before["affinity"],"Actual parent preflight")
    WRAPPER["parent_resource_before"]=before
    quantum=64*MIB
    parent_limit=max(PARENT_MIN,
        ((before["memory"]["VmSize_bytes"]+quantum-1)//quantum)*quantum+quantum)
    require(parent_limit<=PARENT_MAX,"Parent exceeds the declared 4 GiB AS ceiling")
    cpu=min(before["affinity"])
    cpu_base=math.ceil(before["memory"]["user_cpu_seconds"]+
                       before["memory"]["system_cpu_seconds"])
    parent_cpu=(cpu_base+60,cpu_base+65)
    old_as=resource.getrlimit(resource.RLIMIT_AS)
    old_cpu=resource.getrlimit(resource.RLIMIT_CPU)
    old_file=resource.getrlimit(resource.RLIMIT_FSIZE)
    require(old_as[1]==resource.RLIM_INFINITY or old_as[1]>=max(parent_limit,CHILD_BYTES),
            "Inherited hard AS cannot admit the declared parent and child")
    require(old_cpu[1]==resource.RLIM_INFINITY or old_cpu[1]>=max(parent_cpu[1],CHILD_CPU[1]),
            "Inherited hard CPU cannot admit declared relative budgets")
    require(old_file[1]==resource.RLIM_INFINITY or old_file[1]>=FILE_BYTES,
            "Inherited single-file hard cap is incompatible")
    # Preserve inherited hard AS/CPU only until the blocked child has forked.
    resource.setrlimit(resource.RLIMIT_AS,(parent_limit,old_as[1]))
    resource.setrlimit(resource.RLIMIT_CPU,(parent_cpu[0],old_cpu[1]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
    pin_threads(cpu)
    WRAPPER.update(parent_limit_bytes=parent_limit,child_limit_bytes=CHILD_BYTES,
        total_process_address_limit_bytes=parent_limit+CHILD_BYTES,
        parent_cpu_limits=list(parent_cpu),logical_cpu=cpu,
        parent_budget_rule="max(256MiB,ceil(VmSize/64MiB)*64MiB+64MiB), at most4GiB")
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    require(set(FILES)==set(FILE_SHA256),"Embedded source/hash path sets differ")
    actual_bytes=0
    for name,content in FILES.items():
        check_deadline("materialize_source")
        relative=pathlib.Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "Safe fixed source path")
        record={"path":name,"status":"started"}
        WRAPPER["source_progress"].append(record)
        data=content.encode("utf-8")
        digest=hashlib.sha256(data).hexdigest()
        require(digest==FILE_SHA256[name],"Embedded source identity: "+name)
        path=REPO/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        require(path.read_bytes()==data,"Materialized source changed")
        actual_bytes+=len(data)
        WRAPPER["source_sha256"][name]=digest
        record.update(status="completed",bytes=len(data),sha256=digest)
    require(actual_bytes==DECLARED_SOURCE_BYTES,"Frozen byte count differs")
    module_prefix="tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/"
    manifest=json.loads((REPO/(module_prefix+"SOURCE_MANIFEST.json")).read_text())
    for item in manifest["files"]:
        bound=module_prefix+item["path"]
        require(bound in FILE_SHA256 and sha(REPO/bound)==item["sha256"]
            and (REPO/bound).stat().st_size==item["bytes"],"Frozen manifest differs")
    child_path=ROOT/"child.py"
    child_path.write_text(CHILD_CODE,encoding="utf-8")
    require(sha(child_path)==CHILD_SHA256,"Child source identity")
    owner={"request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,
        "parent_identity":identity(os.getpid()),"cpu":cpu,
        "parent_limit_bytes":parent_limit,"parent_cpu_limits":list(parent_cpu),
        "wrapper_execution_id":WRAPPER["execution_id"]}
    dump(ROOT/"OWNED_REQUEST.json",owner)
    WRAPPER.update(source_identity_verified=True,source_bytes=actual_bytes,
        child_source_sha256=CHILD_SHA256,preparation_seconds=time.perf_counter()-STARTED,
        status="child_starting",child_attempts=1)
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    env=dict(os.environ)
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[name]="1"
    env.update(PYTHONDONTWRITEBYTECODE="1",
               HCSN_EXECUTION_PROVIDER=WRAPPER["provider"]+"; "+REQUEST_ID)
    gate_read,gate_write=os.pipe()
    check_deadline("child_start")
    child_started=time.perf_counter()
    WRAPPER["child_spawn_outcome"]="attempt_started"
    with (ROOT/"STDOUT.log").open("xb") as stdout,(ROOT/"STDERR.log").open("xb") as stderr:
        child=subprocess.Popen([sys.executable,"-B",str(child_path),str(ROOT),
            str(REPO),str(OUT),SOURCE_COMMIT,str(os.getpid()),
            str(owner["parent_identity"]["start_ticks"]),str(cpu),str(gate_read)],
            cwd=REPO,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
            pass_fds=(gate_read,),start_new_session=True)
        WRAPPER.update(child_pid=child.pid,child_processes_started=1,
                       child_spawn_outcome="popen_returned")
        os.close(gate_read)
        gate_read=None
        child_identity=identity(child.pid)
        WRAPPER.update(status="child_ready_wait",child_identity=child_identity)
        # The child inherited the original hard limits; harden parent separately.
        resource.setrlimit(resource.RLIMIT_AS,(parent_limit,parent_limit))
        resource.setrlimit(resource.RLIMIT_CPU,parent_cpu)
        parent=parent_resources(cpu)
        require(parent["status"]=="observed"
            and parent["rlimit_as"]==[parent_limit]*2
            and parent["rlimit_cpu"]==list(parent_cpu)
            and parent["rlimit_fsize"]==[FILE_BYTES]*2
            and parent["memory"]["VmSize_bytes"]<=parent_limit,
            "Actual bounded parent admission")
        WRAPPER["parent_resource_admitted"]=parent
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        ready_deadline=min(DEADLINE,child_started+30.)
        ready=None
        while time.perf_counter()<ready_deadline:
            check_deadline("child_ready")
            path=ROOT/"RESOURCE_LIMITS.json"
            if path.exists():
                ready=json.loads(path.read_text())
                if ready.get("status")=="failed":
                    raise RuntimeError("Child resource admission failed")
                if ready.get("status")=="ready_before_gate":
                    break
            require(child.poll() is None,"Child exited before the scientific gate")
            time.sleep(.05)
        require(ready is not None and ready.get("status")=="ready_before_gate",
                "Thirty-second child readiness deadline")
        require(ready["identity"]==child_identity
            and ready["parent_identity"]==owner["parent_identity"]
            and ready["parent_installation_race_check"] is True
            and ready["parent_death_signal_readback"]==int(signal.SIGKILL)
            and ready["rlimit_as_actual"]==[CHILD_BYTES]*2
            and ready["rlimit_cpu_actual"]==list(CHILD_CPU)
            and ready["rlimit_fsize_actual"]==[FILE_BYTES]*2
            and ready["numpy_already_loaded"] is False
            and ready["scientific_module_imported_before_gate"] is False
            and ready["thread_affinities"]
            and all(mask==[cpu] for mask in ready["thread_affinities"].values()),
            "Bound child resource receipt")
        handshake={"request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,
            "parent":parent,"child_identity":child_identity,
            "parent_limit_bytes":parent_limit,"child_limit_bytes":CHILD_BYTES,
            "total_process_address_limit_bytes":parent_limit+CHILD_BYTES,
            "logical_cpu":cpu,"wrapper_absolute_monotonic_deadline":DEADLINE}
        dump(ROOT/"RESOURCE_HANDSHAKE.json",handshake)
        require(child.poll() is None,"Child disappeared before the gate")
        check_deadline("scientific_gate")
        WRAPPER["gate_write_intent"]=True
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        require(os.write(gate_write,b"G")==1,"Unique science gate write")
        os.close(gate_write)
        gate_write=None
        WRAPPER.update(science_gate_writes=1,status="child_running")
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        soft_deadline=min(child_started+225.,DEADLINE-15.)
        try:
            child.wait(timeout=max(.001,soft_deadline-time.perf_counter()))
        except subprocess.TimeoutExpired:
            WRAPPER["soft_timeout_triggered"]=True
            terminate_and_reap(child,child_identity,"Declared soft deadline",
                               max(0.,min(15.,DEADLINE-time.perf_counter())))
            WRAPPER["hard_timeout_triggered"]=any(
                "SIGKILL" in row.get("signals",[]) for row in
                WRAPPER.get("termination_attempts",[]))
    WRAPPER.update(child_seconds=time.perf_counter()-child_started,
        child_returncode=child.returncode,
        status="child_terminal" if child.poll() is not None else "child_unknown")
except BaseException as error:
    if child is None and WRAPPER.get("child_spawn_outcome")=="attempt_started":
        WRAPPER["child_spawn_outcome"]="unknown_popen_return"
    if WRAPPER["source_progress"] and WRAPPER["source_progress"][-1]["status"]=="started":
        WRAPPER["source_progress"][-1].update(status="failed",
            error_type=type(error).__name__,error=str(error))
    WRAPPER.update(status="wrapper_failed",accepted=False,error_type=type(error).__name__,
                   error=str(error),traceback=traceback.format_exc())
finally:
    cleanup_active=True
    for fd in (gate_read,gate_write):
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
    gate_read=gate_write=None
    try:
        if child is not None and child.poll() is None:
            terminate_and_reap(child,child_identity,"Owned finally cleanup",0.)
    except BaseException as error:
        WRAPPER["cleanup_error"]={"type":type(error).__name__,"message":str(error)}
    WRAPPER["child_launch_confirmed_absent"]=(child is None
        and WRAPPER.get("child_spawn_outcome") is None)
    WRAPPER["child_termination_confirmed"]=(
        WRAPPER["child_launch_confirmed_absent"]
        or (child is not None and child.poll() is not None))
    if child is not None:
        WRAPPER["child_returncode"]=child.returncode
    if child_started is not None:
        WRAPPER["child_seconds"]=time.perf_counter()-child_started
    try:
        if parent_limit is not None:
            resource.setrlimit(resource.RLIMIT_AS,(parent_limit,parent_limit))
        if parent_cpu is not None:
            resource.setrlimit(resource.RLIMIT_CPU,parent_cpu)
    except BaseException as error:
        WRAPPER["parent_final_hardening_error"]={"type":type(error).__name__,"message":str(error)}
    WRAPPER["parent_resource_after_child"]=parent_resources(cpu)
    cleanup_active=False

try:
    require(WRAPPER["child_termination_confirmed"],"Unreaped child; no archive work admitted")
    check_deadline("evidence_read")
    limits=read_result(ROOT/"RESOURCE_LIMITS.json")
    science=read_result(OUT/"RESULTS.json")
    receipt=read_result(OUT/"EXECUTION_RECEIPT.json")
    progress=read_result(OUT/"PROGRESS.json")
    WRAPPER["resource_limits"]=limits
    WRAPPER["science_status"]=science.get("status") if science is not None else "unknown"
    WRAPPER["science_acceptance"]=science.get("acceptance") if science is not None else None
    WRAPPER["science_execution_id"]=science.get("execution_id") if science is not None else None
    WRAPPER["final_science_receipt"]=receipt
    WRAPPER["last_saved_progress_status"]=progress.get("status") if progress is not None else "unavailable"
    parent=WRAPPER.get("parent_resource_admitted",{})
    parent_after=WRAPPER.get("parent_resource_after_child",{})
    limits_ok=(limits is not None and limits.get("status")=="completed"
        and limits.get("science_gate_received") is True
        and limits.get("scientific_module_imported_before_gate") is False
        and limits.get("entry_attempted") is True
        and limits.get("arithmetic_module_present_after") is True
        and limits.get("model_module_present_after") is True
        and limits.get("set_before_numpy_import") is True
        and limits.get("numpy_already_loaded") is False
        and limits.get("affinity_actual")==[cpu]
        and limits.get("rlimit_as_actual")==[CHILD_BYTES]*2
        and limits.get("rlimit_cpu_actual")==list(CHILD_CPU)
        and limits.get("rlimit_fsize_actual")==[FILE_BYTES]*2
        and limits.get("rounding_mode_before")==0
        and limits.get("post_status")=="completed"
        and limits.get("rounding_mode_after")==0
        and limits.get("affinity_after")==[cpu]
        and limits.get("rlimit_as_after")==[CHILD_BYTES]*2
        and limits.get("rlimit_cpu_after")==list(CHILD_CPU)
        and limits.get("rlimit_fsize_after")==[FILE_BYTES]*2
        and limits.get("parent_death_signal_after")==int(signal.SIGKILL)
        and limits.get("parent_installation_race_check") is True
        and limits.get("parent_pid_after")==os.getpid()
        and limits.get("scientific_dependencies")=="Python standard library only"
        and limits.get("numpy_imported_version") is None
        and parent.get("rlimit_as")==[parent_limit]*2
        and parent.get("rlimit_cpu")==list(parent_cpu)
        and parent.get("rlimit_fsize")==[FILE_BYTES]*2
        and parent_after.get("rlimit_as")==[parent_limit]*2
        and parent_after.get("rlimit_cpu")==list(parent_cpu)
        and parent_after.get("rlimit_fsize")==[FILE_BYTES]*2
        and parent.get("affinity")==[cpu] and parent_after.get("affinity")==[cpu]
        and parent.get("thread_affinities") and parent_after.get("thread_affinities")
        and all(mask==[cpu] for mask in parent["thread_affinities"].values())
        and all(mask==[cpu] for mask in parent_after["thread_affinities"].values())
        and limits.get("thread_affinities_after")
        and all(mask==[cpu] for mask in limits["thread_affinities_after"].values())
        and WRAPPER.get("science_gate_writes")==1)
    post_source_verified=False
    WRAPPER["post_source_progress"]=[]
    if science is not None:
        for name in ("arithmetic.py","model.py","qualify.py","SOURCE_MANIFEST.json"):
            relative="tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/"+name
            row={"path":relative,"status":"started"}
            WRAPPER["post_source_progress"].append(row)
            try:
                digest=sha(REPO/relative)
                require(digest==FILE_SHA256[relative],"Source changed during execution: "+name)
                row.update(status="completed",sha256=digest)
            except BaseException as error:
                row.update(status="failed",error_type=type(error).__name__,error=str(error))
                raise
        post_source_verified=True
    WRAPPER["post_source_verified"]=post_source_verified
    raw_result_verified=(science is not None and receipt is not None
        and science.get("execution_id")==receipt.get("execution_id")
        and bool(science.get("execution_id"))
        and receipt.get("results_sha256")==sha(OUT/"RESULTS.json")
        and receipt.get("results_bytes")==(OUT/"RESULTS.json").stat().st_size)
    identities_ok=(raw_result_verified and post_source_verified
        and science.get("sources",{}).get("manifest_sha256")==
            FILE_SHA256["tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/SOURCE_MANIFEST.json"]
        and science.get("sources",{}).get("files")==manifest["files"])
    spec_ok=False
    if science is not None:
        rows=science.get("rows",[])
        primitive=science.get("primitive_checks",{})
        params=science.get("frozen_parameters",{})
        counts=science.get("budget",{}).get("attempts",{})
        caps=science.get("budget",{}).get("limits",{})
        expected_names=["mu%d_%s"%(i,g) for i in range(3) for g in ("coarse","fine")]
        shape=(len(rows)==6 and [r.get("name") for r in rows]==expected_names
            and all(set(r.get("latest",{}).get("states",{}))=={"fresh","mixed"} for r in rows))
        count_ok=(bool(counts) and all(k in caps and 0<=v["started"]<=caps[k]
            and v["started"]==v["completed"] and v["failed"]==0 for k,v in counts.items()))
        gates_ok=shape and all(
            r.get("acceptance") is True and r.get("status")=="completed"
            and all(r["latest"]["states"][k]=="qualified"
                and Fraction(Decimal(r["latest"]["bounds"][k]["space_error_upper"]))<=
                    (Fraction(1,50) if r["grid"]=="coarse" else Fraction(1,100))
                for k in ("fresh","mixed")) for r in rows)
        spec_ok=(shape and gates_ok and count_ok and len(primitive)==6
            and all(v is True for v in primitive.values())
            and params.get("D")=="8/25" and params.get("reset")=="17/20"
            and params.get("refractory")=="1/5" and params.get("upper")=="4"
            and params.get("Tmax")=="6/5" and params.get("q")=="1/2"
            and params.get("omega")=="4096" and params.get("upper_escape_q")=="8"
            and 0<=science.get("science_seconds",float("inf"))<=180.
            and all(science.get(k)==0 for k in ("new_gaussian_reference_calls",
                "new_financial_calls","new_trajectory_simulations","new_ctmc_grid_trajectories")))
    WRAPPER.update(resource_contract_verified=limits_ok,
        result_identities_verified=identities_ok,frozen_panel_shape_verified=spec_ok,
        raw_result_receipt_verified=raw_result_verified,inner_archive_required=False)
    WRAPPER["accepted"]=(WRAPPER.get("status")=="child_terminal"
        and child is not None and child.returncode==0
        and not WRAPPER["soft_timeout_triggered"] and not WRAPPER["hard_timeout_triggered"]
        and not WRAPPER["global_deadline_triggered"] and not WRAPPER["parent_signals"]
        and WRAPPER["child_termination_confirmed"]
        and WRAPPER.get("source_identity_verified") is True
        and limits_ok and identities_ok and spec_ok
        and science.get("acceptance") is True and receipt.get("scientific_acceptance") is True)
except BaseException as error:
    WRAPPER.update(accepted=False,evidence_read_error_type=type(error).__name__,
        evidence_read_error=str(error),evidence_read_traceback=traceback.format_exc())

WRAPPER["before_archive_seconds"]=time.perf_counter()-STARTED
try:
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
except BaseException as error:
    WRAPPER.update(accepted=False,wrapper_save_error_type=type(error).__name__,
                   wrapper_save_error=str(error))

archive=pathlib.Path.cwd()/"CTMC_UNIFORM_RESULTS.zip"
receipt_path=pathlib.Path.cwd()/"CTMC_UNIFORM_RECEIPT.json"
archive_started=time.perf_counter()
archive_error=None
archive_hash=None
archive_bytes=None
try:
    require(WRAPPER["child_termination_confirmed"],"No archive until owned child is reaped")
    check_deadline("outer_archive_start")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as packed:
        for path in sorted(ROOT.iterdir()):
            check_deadline("outer_archive_root_file")
            require(not path.is_symlink(),"No artifact symlink")
            if path.is_file():
                require(path.stat().st_size<=FILE_BYTES,"Single-file artifact limit")
                packed.write(path,path.name)
        if OUT.exists():
            for path in sorted(OUT.rglob("*")):
                check_deadline("outer_archive_science_raw")
                require(not path.is_symlink(),"No artifact symlink")
                if path.is_file():
                    require(path.stat().st_size<=FILE_BYTES,"Single-file artifact limit")
                    packed.write(path,"science/"+str(path.relative_to(OUT)))
    archive_hash,archive_bytes=sha(archive),archive.stat().st_size
    check_deadline("outer_archive_completed")
except BaseException as error:
    archive_error={"type":type(error).__name__,"message":str(error),
                   "traceback":traceback.format_exc()}
    try:
        dump(ROOT/"OUTER_ARCHIVE_FAILURE.json",{"wrapper":WRAPPER,"failure":archive_error})
    except BaseException as recording_error:
        archive_error["recording_error"]=repr(recording_error)

parent_final=parent_resources(cpu)
child_peak=limits.get("peak_rss_after_bytes") if limits is not None else None
parent_peak=parent_final.get("memory",{}).get("peak_rss_bytes")
size_ok=archive_bytes is not None and archive_bytes<=ARTIFACT_BYTES
elapsed=time.perf_counter()-STARTED
deadline_ok=elapsed<=240. and not WRAPPER["global_deadline_triggered"]
final={"schema":"hepta.hcsn.ctmc-uniform-receipt.v1",
    "request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,"wrapper":WRAPPER,
    "archive_sha256":archive_hash,"archive_bytes":archive_bytes,
    "archive_size_within_32_mib_profile":size_ok,"archive_error":archive_error,
    "external_archive_seconds":time.perf_counter()-archive_started,
    "wrapper_seconds_through_archive":elapsed,"wrapper_240_seconds":deadline_ok,
    "parent_resource_final":parent_final,"owned_child_peak_rss_bytes":child_peak,
    "conservative_parent_child_peak_sum_bytes":parent_peak+child_peak
        if parent_peak is not None and child_peak is not None else None,
    "peak_sum_note":"Separate historical peaks, not a simultaneous measured maximum. Hard address budget is B+1GiB.",
    "total_process_address_limit_bytes":parent_limit+CHILD_BYTES if parent_limit is not None else None,
    "acceptance":WRAPPER["accepted"] and archive_error is None and size_ok and deadline_ok
        and not WRAPPER["parent_signals"],
    "provider_release":"Pending external original-request inspect/collect confirmation"}
try:
    with receipt_path.open("x",encoding="utf-8") as handle:
        json.dump(final,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    final["wrapper_seconds_after_initial_receipt"]=time.perf_counter()-STARTED
    if final["wrapper_seconds_after_initial_receipt"]>240. or WRAPPER["parent_signals"]:
        final.update(acceptance=False,wrapper_240_seconds=False)
        dump(receipt_path,final)
except BaseException as error:
    final.update(acceptance=False,receipt_save_error_type=type(error).__name__,
                 receipt_save_error=str(error))
finally:
    # At deadline only bounded reap/minimal failure bookkeeping remains;
    # neither scientific work nor another archive attempt is started.
    signal.setitimer(signal.ITIMER_REAL,0)
print(json.dumps(final,ensure_ascii=False,allow_nan=False),flush=True)
