"""Exclusive matched experiment supervisor; no automatic resumption or retry."""
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import matched_io as io


def result_schema(observed):
    """Malformed or ambiguous counters never establish completed work."""
    io.need(isinstance(observed,dict),"RESULT object")
    io.need(type(observed.get("scientific_completed")) is bool,"RESULT completion boolean")
    io.need(type(observed.get("exit_code")) is int,"RESULT integer exit code")
    counts=observed.get("counts")
    io.need(isinstance(counts,dict),"RESULT counts object")
    for name,value in counts.items():
        io.need(type(name) is str and bool(name),"nonempty counter name")
        io.need(type(value) is int and value>=0,"nonnegative integer counter excluding bool")
    return [name for name,value in counts.items()
            if name.endswith("_started") and counts.get(name[:-8]+"_completed")!=value]


def dependency_binding(protocol):
    for item in protocol["dependency_pins"].values():
        io.need(io.file_pin(item["path"])=={k:item[k] for k in ("bytes","sha256")},"actual numerical dependency pin")
    closure=json.loads(io.checked(protocol["dependency_closure"]))
    files=closure["files"]
    io.need(len(files)==closure["files_count"] and len({x["path"] for x in files})==len(files),"complete dependency inventory")
    for item in files:
        io.need(io.file_pin(item["path"])=={k:item[k] for k in ("bytes","sha256")},"installed dependency source/binary pin")


def run_stage(protocol, stage, root, protocol_path, protocol_sha, *, worker_file=None):
    out=root/stage;out.mkdir();io.sync_dir(root)
    io.save(out/"STAGE_CLAIM.json",{"key":protocol["scientific_key"],"stage":stage,"protocol_sha256":protocol_sha})
    limits=protocol["resources"][stage];journal=out/"PARENT_EVENTS.jsonl"
    env=dict(os.environ)
    env.update({k:"1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
                              "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","PYTHONNOUSERSITE","PYTHONDONTWRITEBYTECODE")})
    env.update(PYTHONHASHSEED="0",CUDA_VISIBLE_DEVICES="")
    env.pop("PYTHONPATH",None);env.pop("PYTHONOPTIMIZE",None)
    def set_limits():
        resource.setrlimit(resource.RLIMIT_CPU,(limits["cpu_soft_seconds"],limits["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS,(limits["memory_bytes"],limits["memory_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
        os.sched_setaffinity(0,{protocol["CPU_affinity"]});os.nice(15)
    worker=Path(worker_file) if worker_file is not None else Path(__file__).with_name("worker_once.py")
    process=None;streams=[];failure=None;cleanup_errors=[];timed_out=False;launch_attempted=False
    started=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN);wait_elapsed=None
    try:
        streams=[(out/"STDOUT.log").open("xb"),(out/"STDERR.log").open("xb")]
        io.event(journal,"CHILD_LAUNCH_INTENT",stage=stage,work_upper_bounds=protocol["work_bounds"][stage])
        launch_attempted=True
        process=subprocess.Popen([sys.executable,str(worker),str(protocol_path),protocol_sha,stage,str(out)],
            cwd=worker.parent,env=env,stdout=streams[0],stderr=streams[1],start_new_session=True,preexec_fn=set_limits)
        io.save(out/"CHILD_LAUNCH.json",{"pid":process.pid,"worker":str(worker),"stage":stage})
        waiting=time.monotonic()
        try:process.wait(timeout=limits["wait_timeout_seconds"])
        except subprocess.TimeoutExpired:timed_out=True
        finally:wait_elapsed=time.monotonic()-waiting
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    finally:
        previous={s:signal.signal(s,signal.SIG_IGN) for s in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP)}
        cleanup_started=time.monotonic()
        if process is not None:
            try:
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                    try:process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
                else:process.wait()
            except BaseException as error:cleanup_errors.append(repr(error))
        for stream in streams:
            try:stream.flush();os.fsync(stream.fileno());stream.close()
            except BaseException as error:cleanup_errors.append(repr(error))
        reaped=process is not None and process.poll() is not None
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        artifacts=[]
        for path in sorted(out.iterdir()):
            if path.is_file():
                try:artifacts.append({"name":path.name,**io.file_pin(path)})
                except BaseException as error:cleanup_errors.append(repr(error))
        observed=None;parse_error=None;unmatched=[]
        try:
            if (out/"RESULT.json").is_file():
                observed=json.loads((out/"RESULT.json").read_bytes())
                unmatched=result_schema(observed)
        except BaseException as error:parse_error=repr(error)
        complete=bool(parse_error is None and observed and observed.get("scientific_completed") is True and observed.get("exit_code")==0
                      and reaped and process.returncode==0 and not timed_out and not failure and not cleanup_errors and not unmatched)
        receipt={"key":protocol["scientific_key"],"stage":stage,"protocol_sha256":protocol_sha,
            "pid":process.pid if process else None,"launch_attempted":launch_attempted,"child_reaped":reaped,
            "exit_code":process.returncode if reaped else None,"timed_out":timed_out,"failure":failure,
            "cleanup_errors":cleanup_errors,"result_parse_error":parse_error,"unmatched_started_completed":unmatched,
            "work_accounting":"complete_result_and_durable_intents" if complete else "unknown_partial_bounded_by_intents_and_protocol",
            "complete":complete,"artifacts":artifacts,"no_retry":True,"wall_seconds":time.monotonic()-started,
            "wait_elapsed_seconds":wait_elapsed,"cleanup_seconds":time.monotonic()-cleanup_started,
            "child_user_CPU_seconds":after.ru_utime-before.ru_utime,"child_system_CPU_seconds":after.ru_stime-before.ru_stime,
            "observed_children_peak_RSS_KiB":after.ru_maxrss,"resource":limits,"entire_job_wall_bound_claimed":False,
            "TERM_grace_seconds":2,"KILL_reap_wait_seconds":5,"uncertain_work_upper_bounds":protocol["work_bounds"][stage]}
        try:io.save(out/"PARENT_STAGE.json",receipt)
        except BaseException as error:receipt["parent_receipt_persistence_error"]=repr(error)
        for sig,handler in previous.items():signal.signal(sig,handler)
    return receipt


def main(protocol_path, protocol_sha):
    began=time.monotonic();cpu=time.process_time()
    protocol,raw=io.protocol_binding(protocol_path,protocol_sha,require_review=True)
    io.need(protocol["arm_order"]==["direct","bp"] and protocol["maximum_candidates"]==2
            and protocol["maximum_solver_calls"]==1 and protocol["maximum_backward_calls"]==1000,
            "fixed comparison budget")
    for item in protocol["raw_input_pins"].values():io.checked(item)
    common=json.loads(io.checked(protocol["common_metadata"]))
    for item in common["arrays"].values():io.checked(item)
    dependency_binding(protocol)
    root=Path(protocol["output"]);root.mkdir();io.sync_dir(root.parent)
    io.save(root/"CLAIM.json",{"key":protocol["scientific_key"],"protocol_sha256":protocol_sha,
        "source_pins":protocol["source_pins"],"input_pins":protocol["raw_input_pins"],
        "maximum_candidates":2,"maximum_solver_calls":1,"maximum_backward_calls":1000,
        "automatic_retry":False,"pid":os.getpid()})
    admission=time.monotonic()-began
    def interrupted(signum,frame):raise InterruptedError("parent signal "+str(signum))
    for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(sig,interrupted)
    stages=[];failure=None
    try:
        for stage in ("direct","bp","verify"):
            item=run_stage(protocol,stage,root,Path(protocol_path).resolve(),protocol_sha)
            stages.append(item)
            if not item["child_reaped"] or item.get("parent_receipt_persistence_error") or item["cleanup_errors"]:
                raise RuntimeError("uncertain child/receipt; no additional stage")
            if item["failure"] and item["failure"]["type"]=="InterruptedError":
                raise InterruptedError("stop after retained interrupted stage")
        io.source_binding(protocol)
        dependency_binding(protocol)
        for item in protocol["raw_input_pins"].values():io.checked(item)
        after_common=json.loads(io.checked(protocol["common_metadata"]))
        io.need(after_common==common,"shared input metadata unchanged")
        for item in after_common["arrays"].values():io.checked(item)
        io.need(Path(protocol_path).read_bytes()==raw,"protocol unchanged")
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    finally:
        result={"key":protocol["scientific_key"],"protocol_sha256":protocol_sha,"stages":stages,"failure":failure,
            "scientific_completed":failure is None and len(stages)==3 and all(x["complete"] for x in stages),
            "admission_wall_seconds":admission,"parent_CPU_seconds":time.process_time()-cpu,
            "elapsed_to_receipt_wall_seconds":time.monotonic()-began,"receipt_own_fsync_not_included":True,
            "no_retry":True,"live_checkpoint_modified":False,"new_quality_or_NDU_promotion":False,
            "unreported_stage_work_may_be_unknown":len(stages)<3,"protocol_work_bounds_if_partial":protocol["work_bounds"],
            "incomplete_results_never_imply_zero_consumption":True}
        io.save(root/"PARENT_RESULT.json",result);print(json.dumps(result,sort_keys=True),flush=True)
    raise SystemExit(0 if result["scientific_completed"] else 1)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),sys.argv[2])
