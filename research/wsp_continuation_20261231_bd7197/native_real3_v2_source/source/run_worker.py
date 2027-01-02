"""One future bounded NDU SDK workload; no execution on import."""
import time
START_NS=time.monotonic_ns()
import argparse,json,os,resource,signal,sys,traceback
from pathlib import Path

def main():
    def stop(*_):raise TimeoutError("NDU qualification absolute wall/CPU boundary")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGTERM,stop)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(200,241))
    resource.setrlimit(resource.RLIMIT_AS,(4294967296,4294967296))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    os.umask(0o077)
    allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(allowed)})
    p=argparse.ArgumentParser()
    for k in ("config","config_sha256","admission","admission_sha256","deadline_ns"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args();deadline=min(int(a.deadline_ns),START_NS+240_000_000_000)
    signal.setitimer(signal.ITIMER_REAL,max(.001,(deadline-time.monotonic_ns())/1e9))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from qualification_common import Boundary,need,create,wire,WRITE_IO
    b=None;result=None;error=None;closed=False;post=False;exit_code=1
    try:
        # Keep a reference before __init__; partial construction must close owned handles.
        b=Boundary.__new__(Boundary)
        Boundary.__init__(b,a.config,a.config_sha256,a.admission,a.admission_sha256,deadline)
        b.write_json("EXECUTION_INTENT.private.json",{
          "schema":"hepta.original379-real3.worker-intent.v1","source_freeze":b.source_freeze,
          "run_config":b.config_descriptor,"root_admission":b.admission_descriptor,
          "absolute_deadline_ns":str(deadline),"worker_PID":os.getpid(),
          "affinity":sorted(os.sched_getaffinity(0)),"planned_target_compiles":2,
          "planned_VM_cases":6,"planned_native_calls":24,"fixed_target_cases":3,
          "planned_complete_reference_calls":3,"planned_raw_native_backings":30,
          "fresh_guard_service_and_archived_parameter_clone":True,"original_live_store_touched":False,"automatic_retry":False})
        from qualification_phase import run
        result=run(b)
        b.close();closed=True
        b.verify_all();post=True;b.due()
        result.update({"counts_finalized":True,"source_input_environment_postcheck":True,
          "service_store_closed":True,"parameter_clone_store_closed":b.parameter_service_closed,"access_audit":dict(b.access_audit),
          "open_guard_metadata":b.open_guard_metadata,"explicit_bound_IO":dict(b.counts),
          "CPU_soft_hard_seconds":[200,241],"virtual_AS_bytes":4294967296,
          "affinity":sorted(os.sched_getaffinity(0)),
          "worker_wall_prefix_before_result_fsync_seconds":(time.monotonic_ns()-START_NS)/1e9,
          "worker_CPU_prefix_since_process_start_seconds":
            resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
          "explicit_task_output_IO":dict(WRITE_IO),
          "cost_prefixes_have_different_origins_not_additive":True})
        b.write_json("RESULT.private.json",result)
        b.due();exit_code=0
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        if b is not None and getattr(b,"out",None) is not None:
            try:
                create(b.out/"FAILURE.private.json",wire({
                  "schema":"hepta.original379-real3.failure.v1","error":error,
                  "owner_states":getattr(b,"owner_states",[]),
                  "lease_counts":getattr(b,"lease_counts",{}),
                  "parameter_counts":getattr(b,"parameter_counts",{}),
                  "lease_custody":b.lease_custody.summary() if getattr(b,"lease_custody",None) is not None else None,
                  "construction_counts_lower_bounds":getattr(b,"construction_counts",{}),
                  "target_counts_lower_bounds":getattr(b,"target_counts",{}),
                  "unfinished_profile_frames":list(getattr(b,"active_frames",{}).values()),
                  "runner_observed_unknown":getattr(b,"unknown",None),
                  "runner_return_custody":b.runner_custody.summary() if getattr(b,"runner_custody",None) is not None else None,
                  "access_audit":getattr(b,"access_audit",{}),
                  "explicit_bound_IO":getattr(b,"counts",{}),"explicit_task_output_IO":dict(WRITE_IO),
                  "possible_unconfirmed_work_requires_original_journal":True,
                  "missing_observation_does_not_mean_zero_calls":True,"no_retry":True}))
            except BaseException:pass
    finally:
        if b is not None and getattr(b,"acquired",None):
            try:
                from real_owner_controller import release_if_safe
                sys.setprofile(None)
                release_if_safe(b)
            except BaseException as exc:
                exit_code=1;error={"prior":error,"release_type":type(exc).__name__,"release_message":str(exc)}
        if b is not None:
            try:b.close();closed=True
            except BaseException as exc:
                exit_code=1;error={"prior":error,"close_type":type(exc).__name__,"close_message":str(exc)}
        out=getattr(b,"out",None) if b is not None else None
        if out is not None:
            try:
                need(time.monotonic_ns()<deadline,"WORKER_FINAL_RECEIPT_DEADLINE")
                create(out/"WORKER_TERMINAL.private.json",wire({
                  "schema":"hepta.original379-real3.worker-terminal.v1","exit_code_planned":exit_code,
                  "service_closed":closed,"source_input_postcheck":post,"error":error,
                  "target_counts_lower_bounds":getattr(b,"target_counts",{}),
                  "runner_return_custody":b.runner_custody.summary() if getattr(b,"runner_custody",None) is not None else None,
                  "construction_counts_lower_bounds":getattr(b,"construction_counts",{}),
                  "wall_prefix_before_terminal_fsync_seconds":(time.monotonic_ns()-START_NS)/1e9,
                  "actual_exit_requires_external_observation":True,
                  "unknown_not_replayed":True,"production_adoption_admitted":False}))
            except BaseException:exit_code=1
    if error is not None:print(json.dumps(error,sort_keys=True),file=sys.stderr)
    need(time.monotonic_ns()<deadline,"FINAL_WORKER_SUCCESS_BOUND")
    return exit_code

if __name__=="__main__":raise SystemExit(main())
