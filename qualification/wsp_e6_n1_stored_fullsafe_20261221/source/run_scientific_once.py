"""Exclusive durable claim, bounded child, cleanup and honest partial accounting."""
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path
import durable
import result_contract


def prelaunch_space(directory, minimum):
    if type(minimum) is not int or minimum <= 0:
        raise ValueError("positive integer prelaunch free-space requirement")
    stat = os.statvfs(directory)
    available = stat.f_bavail * stat.f_frsize
    if available < minimum:
        raise OSError("prelaunch free-space gate: available=" + str(available) +
                      " required=" + str(minimum))
    return dict(directory=str(directory), available_bytes=available, minimum_bytes=minimum)


def main(path):
    durable.checks_enabled()
    entered_wall=time.monotonic();entered_cpu=time.process_time()
    raw=path.read_bytes();protocol=json.loads(raw)
    if not protocol["review_complete"] or protocol["automatic_retry"]:
        raise ValueError("reviewed one-shot protocol required")
    if protocol["stage"]=="singleton126_terminal_native_storage_fullsafe":
        assert protocol["maximum_solver_calls"]==0 and protocol["maximum_candidates"]==1
        worker="check_stored_point.py"
    else:raise ValueError("unknown frozen stage")
    source=Path(__file__).resolve().parent
    assert set(p.name for p in source.glob("*.py"))==set(protocol["source_pins"])
    for name,item in protocol["source_pins"].items():durable.checked(dict(item,path=str(source/name)))
    inputs=list(protocol.get("shared_inputs",{}).values())+list(protocol.get("dependency_pins",{}).values())
    for name in ("upstream_protocol","e6_model","e6_q147","e6_lift","group_records","method","environment","original_source_actor",
                 "accepted_solver_result","candidate","solver_protocol","solver_claim","solver_parent_receipt","original_archive"):
        if name in protocol:inputs.append(protocol[name])
    for item in inputs:durable.checked(item)
    out=Path(protocol["output"])
    space=prelaunch_space(out.parent,protocol["prelaunch_minimum_free_bytes"])
    out.mkdir();durable.sync_dir(out.parent)
    journal=out/"PARENT_EVENTS.jsonl"
    durable.save(out/"CLAIM.json",dict(key=protocol["scientific_key"],pid=os.getpid(),protocol_path=str(path),
        protocol_sha256=hashlib.sha256(raw).hexdigest(),automatic_retry=False,
        max_solver_calls=protocol["maximum_solver_calls"],max_candidates=protocol["maximum_candidates"],source_pins=protocol["source_pins"],
        max_real_parameter_points=protocol.get("maximum_real_parameter_points",1),
        max_exact_dual_checks=protocol.get("maximum_exact_dual_checks",0), max_native_calls=protocol["maximum_native_calls"],
        prelaunch_space=space))
    admission_wall_seconds=time.monotonic()-entered_wall
    limits=protocol["resource"];env=dict(os.environ)
    env.update({k:"1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONNOUSERSITE")})
    env.pop("PYTHONPATH",None);env.pop("PYTHONOPTIMIZE",None)
    def child_limits():
        resource.setrlimit(resource.RLIMIT_CPU,(limits["cpu_seconds"],limits["cpu_seconds"]+1))
        resource.setrlimit(resource.RLIMIT_AS,(limits["memory_bytes"],limits["memory_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE,(limits["max_artifact_bytes"],limits["max_artifact_bytes"]))
    def interrupted(signum,frame):raise InterruptedError("parent signal "+str(signum))
    for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(sig,interrupted)
    process=None;timed_out=False;failure=None;cleanup_errors=[];launch_attempted=False
    before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.monotonic();parent_cpu=time.process_time()
    stdout=stderr=None;wait_elapsed=None
    try:
        stdout=(out/"STDOUT.log").open("xb");stderr=(out/"STDERR.log").open("xb")
        durable.event(journal,"CHILD_LAUNCH_INTENT",maximum_solver_calls=protocol["maximum_solver_calls"],maximum_candidates=protocol["maximum_candidates"])
        launch_attempted=True
        process=subprocess.Popen([sys.executable,str(source/worker),str(path),str(out)],cwd=source,env=env,
                    stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=child_limits)
        durable.save(out/"CHILD_LAUNCH.json",dict(pid=process.pid,executable=sys.executable,worker=worker))
        durable.event(journal,"CHILD_OBSERVED",pid=process.pid)
        wait_started=time.monotonic()
        try:process.wait(timeout=limits["wall_seconds"])
        except subprocess.TimeoutExpired:timed_out=True
        finally:wait_elapsed=time.monotonic()-wait_started
    except BaseException as exc:
        failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    finally:
        cleanup_started=time.monotonic()
        for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(sig,signal.SIG_IGN)
        if process is not None:
            try:
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                    try:process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
                else:process.wait()
            except BaseException as exc:cleanup_errors.append(dict(type=type(exc).__name__,message=str(exc)))
        for stream in (stdout,stderr):
            if stream is not None:
                try:stream.flush();os.fsync(stream.fileno());stream.close()
                except BaseException as exc:cleanup_errors.append(dict(type=type(exc).__name__,message=str(exc)))
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        cleanup_elapsed=time.monotonic()-cleanup_started
        reaped=process is not None and process.poll() is not None
        state="exited_and_reaped" if reaped else "launch_outcome_unknown" if launch_attempted else "not_attempted"
        try:durable.event(journal,"CHILD_TERMINAL_OBSERVED",child_state=state,exit_code=process.returncode if reaped else None)
        except BaseException as exc:cleanup_errors.append(dict(type=type(exc).__name__,message=str(exc)))
        artifacts=[]
        for file in sorted(out.iterdir()):
            if file.is_file():
                try:artifacts.append(dict(name=file.name,**durable.pin(file.read_bytes())))
                except BaseException as exc:cleanup_errors.append(dict(type=type(exc).__name__,message=str(exc)))
        result_present=(out/"RESULT_PUBLIC.json").is_file()
        result_complete=False;result_parse_error=None;unmatched=[]
        if result_present:
            try:
                observed_result=json.loads((out/"RESULT_PUBLIC.json").read_bytes())
                result_complete,unmatched=result_contract.inspect_result(observed_result,protocol)
            except BaseException as exc:
                result_complete=False
                result_parse_error=repr(exc)
        accounting_complete=result_complete and result_parse_error is None and not unmatched and reaped and process.returncode==0 and not timed_out and failure is None and not cleanup_errors
        receipt=dict(key=protocol["scientific_key"],protocol_sha256=hashlib.sha256(raw).hexdigest(),
            exit_code=process.returncode if reaped else None,pid=process.pid if process is not None else None,
            child_state=state,child_reaped=reaped,timed_out=timed_out,failure=failure,cleanup_errors=cleanup_errors,
            wall_seconds=time.monotonic()-started,parent_cpu_seconds=time.process_time()-entered_cpu,
            admission_wall_seconds=admission_wall_seconds,child_wait_elapsed_seconds=wait_elapsed,
            child_wait_timeout_seconds=limits["wall_seconds"],termination_grace_seconds=2,kill_reap_wait_seconds=5,
            cleanup_and_stream_fsync_seconds=cleanup_elapsed,elapsed_entry_to_receipt_seconds=time.monotonic()-entered_wall,
            entire_job_wall_bound_claimed=False,receipt_own_fsync_and_reporting_time_not_included=True,
            child_user_seconds_observed=usage.ru_utime-before.ru_utime,child_system_seconds_observed=usage.ru_stime-before.ru_stime,
            max_rss_kib_observed=usage.ru_maxrss,artifacts=artifacts,result_present=result_present,no_retry_permitted=True,
            result_claims_complete_success=result_complete,result_parse_error=result_parse_error,unmatched_started_completed=unmatched,
            work_accounting="complete_result_and_durable_intents" if accounting_complete else "unknown_partial_bounded_by_durable_intents_and_protocol",
            uncertain_work_upper_bounds=dict(cpu_soft_seconds=limits["cpu_seconds"],cpu_hard_seconds=limits["cpu_seconds"]+1,
                solver_calls=protocol["maximum_solver_calls"],candidates=protocol["maximum_candidates"],
                real_parameter_points=protocol.get("maximum_real_parameter_points",1),
                exact_dual_checks=protocol.get("maximum_exact_dual_checks",0),
                native_calls=protocol["maximum_native_calls"],
                full_safe_Q49_forms=protocol["maximum_full_safe_Q49_forms"],
                full_safe_integer_products=protocol["maximum_full_safe_integer_products"]))
        try:
            durable.save(out/"PARENT_RECEIPT.json",receipt)
        except BaseException as exc:receipt["parent_receipt_persistence_error"]=repr(exc)
        print(json.dumps(receipt,sort_keys=True),flush=True)
    if receipt.get("parent_receipt_persistence_error") or failure or cleanup_errors or timed_out or not reaped:raise SystemExit(1)
    raise SystemExit(process.returncode)


if __name__=="__main__":
    durable.checks_enabled()
    main(Path(sys.argv[1]).resolve())
