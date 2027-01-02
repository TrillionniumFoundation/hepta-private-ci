"""One real worker; WNOWAIT holds its PID/PGID until final group cleanup/reap."""
import time
START = time.monotonic()
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from once_common import (KEY,RESOURCE,MIB,need,wire,create,describe,read_config,
    read_json,check_inventory,tree_inventory,fsync_dir)


def kill_group(pid, sig):
    try:
        os.killpg(pid,sig)
        return "sent"
    except ProcessLookupError:
        return "already_absent"


def observe_exit(pid):
    return os.waitid(os.P_PID,pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)


def hold_clean_reap(process, record):
    mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
    try:
        record["final_group_sigkill"] = kill_group(process.pid,signal.SIGKILL)
        record["returncode"] = process.wait(timeout=max(.01,START+RESOURCE["owner_hard_seconds"]-1-time.monotonic()))
        record["direct_child_reaped"] = True
        record["same_group_descendants_cleanup_requested_before_reap"] = True
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK,mask)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config",required=True)
    parser.add_argument("--config-sha256",required=True)
    args = parser.parse_args()
    def stop(*unused):
        raise TimeoutError("owner absolute wall or CPU deadline")
    signal.signal(signal.SIGALRM,stop)
    signal.signal(signal.SIGXCPU,stop)
    signal.signal(signal.SIGTERM,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+RESOURCE["owner_hard_seconds"]-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode and not sys.flags.optimize,
         "isolated assertions-enabled owner")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    root,cfg,sf,inf,env,identities = read_config(args.config,args.config_sha256)
    out = root/"actual_once"
    need(not out.exists(),"one-shot output namespace has never been submitted")
    need(time.monotonic() < START+20,"bounded pre-spawn metadata")
    create(root/"SCIENCE_INTENT.json",wire(dict(schema="hepta.schur-two-field-consumer.owner-intent.v1",
        execution_id=KEY,bindings=identities,resources=RESOURCE,absolute_owner_deadline=START+RESOURCE["owner_hard_seconds"],
        automatic_retry=False,worker_submissions_maximum=1,production_adoption=False)))
    out.mkdir(mode=0o700)
    fsync_dir(root)
    process = stdout = stderr = None
    status, failure = "failed", None
    physical = dict(worker_submissions=0,worker_return_observed_WNOWAIT=False,
                    direct_child_reaped=False,automatic_retry=False)
    try:
        stdout = (out/"worker.stdout").open("xb")
        stderr = (out/"worker.stderr").open("xb")
        os.fchmod(stdout.fileno(),0o600)
        os.fchmod(stderr.fileno(),0o600)
        child_env = dict(os.environ)
        child_env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONHASHSEED="0",
            OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
        spawned = time.monotonic()
        argv = [sys.executable,"-I","-B",str(root/"source/run_worker.py"),
            "--config",str(root/"EXECUTION_CONFIG.json"),"--config-sha256",args.config_sha256,
            "--spawn-monotonic",repr(spawned),"--owner-pid",str(os.getpid())]
        physical.update(argv=argv,spawn_monotonic=spawned,worker_absolute_deadline=spawned+RESOURCE["worker_total_seconds"])
        mask = signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
        try:
            process = subprocess.Popen(argv,cwd=root,env=child_env,stdin=subprocess.DEVNULL,
                stdout=stdout,stderr=stderr,start_new_session=True,close_fds=True)
            physical.update(worker_submissions=1,pid=process.pid,pgid=process.pid)
            resource.prlimit(process.pid,resource.RLIMIT_CPU,(RESOURCE["worker_cpu_soft_seconds"],RESOURCE["worker_cpu_hard_seconds"]))
            resource.prlimit(process.pid,resource.RLIMIT_AS,(512*MIB,512*MIB))
            resource.prlimit(process.pid,resource.RLIMIT_FSIZE,(4*MIB,4*MIB))
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK,mask)
        # Parent hard limits applied after spawn: no lower inherited child limit.
        resource.setrlimit(resource.RLIMIT_CPU,(RESOURCE["owner_cpu_soft_seconds"],RESOURCE["owner_cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
        resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB))
        while True:
            observation = observe_exit(process.pid)
            if observation is not None:
                observed_exit_at = time.monotonic()
                physical["worker_return_observed_WNOWAIT"] = True
                physical["WNOWAIT_status"] = dict(si_code=observation.si_code,si_status=observation.si_status)
                physical["WNOWAIT_observed_monotonic"] = observed_exit_at
                physical["worker_elapsed_until_exit_observation"] = observed_exit_at-spawned
                need(observed_exit_at < spawned+RESOURCE["worker_total_seconds"],
                     "actual child termination observed inside worker absolute deadline")
                break
            need(time.monotonic() < spawned+RESOURCE["worker_total_seconds"],"worker absolute frozen deadline")
            need(all(p.stat().st_size <= MIB for p in (out/"worker.stdout",out/"worker.stderr")),
                 "bounded live worker logs")
            time.sleep(.01)
        hold_clean_reap(process,physical)
        need(physical["returncode"] == 0,"real worker exit must be zero")
        physical["worker_log_bytes_after_reap"] = {
            "stdout":os.fstat(stdout.fileno()).st_size,
            "stderr":os.fstat(stderr.fileno()).st_size}
        need(all(n <= RESOURCE["log_bytes"]
                 for n in physical["worker_log_bytes_after_reap"].values()),
             "final stdout and stderr each satisfy their explicit log limit")
        result,rd = read_json(out/"science/RESULT.json")
        term,td = read_json(out/"science/WORKER_TERMINAL.json")
        need(result.get("schema") == "hepta.schur-two-field-consumer.result.v1"
             and result.get("completed") is True and result.get("quality_adoption") is False
             and result.get("explicit_labels") == 448 and result.get("explicit_new_payoffs") == 1408
             and result.get("explicit_reused_baseline_payoffs") == 2112
             and result.get("new_field_count") == 2 and result.get("comparison_method_count") == 5
             and result["counters"].get("original_C_score_entered")==1408
             and result["counters"].get("original_C_score_returned")==1408,
             "complete typed result")
        need(term.get("intended_exit_code") == 0 and term.get("complete_scientific_result") is True
             and term["elapsed"] < RESOURCE["worker_total_seconds"],"worker terminal and deadline")
        for role,expected_rows in (("train_predictions",384),("train_evaluation",384),
                                   ("exposed_predictions",64),("exposed_evaluation",64)):
            d = result[role]
            need(describe(out/"science"/d["path"]) == {k:d[k] for k in ("bytes","sha256")}
                 and d["rows"] == expected_rows,"complete retained scientific rows")
        check_inventory(root,sf)
        check_inventory(root,inf)
        physical.update(result=rd,worker_terminal=td)
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        physical["worker_rusage_after_reap"] = dict(user_seconds=usage.ru_utime,
            system_seconds=usage.ru_stime,maxrss_native_units=usage.ru_maxrss,
            linux_maxrss_units="KiB",scope="only one direct worker; libraries may use threads constrained by env")
        need(time.monotonic() < START+RESOURCE["owner_success_seconds"],"owner success includes checks and cleanup")
        status = "completed_diagnostic"
    except BaseException as exc:
        failure = dict(exception_type=type(exc).__name__,message=str(exc)[:4096],
                       traceback=traceback.format_exc()[-16000:])
    finally:
        if process is not None and not physical["direct_child_reaped"]:
            try:
                hold_clean_reap(process,physical)
            except BaseException as exc:
                status = "failed"
                physical["cleanup_failure"] = repr(exc)
        for f in (stdout,stderr):
            if f is not None:
                try:
                    f.flush()
                    os.fsync(f.fileno())
                    f.close()
                except BaseException:
                    status = "failed"
        if failure is not None:
            create(out/"OWNER_FAILURE.json",wire(failure))
        existing = tree_inventory(out)
        create(out/"EVIDENCE_MANIFEST.json",wire(dict(schema="hepta.schur-two-field-consumer.evidence-manifest.v1",
            scope="all files before manifest and owner terminal; final total checked after both writes",
            files=existing)))
        create(out/"OWNER_TERMINAL.json",wire(dict(schema="hepta.schur-two-field-consumer.owner-terminal.v1",
            execution_id=KEY,status=status,physical=physical,bindings=identities,
            elapsed_before_terminal_write=time.monotonic()-START,
            actual_external_exit_still_required=True,production_adoption=False)))
        final = tree_inventory(out)  # Includes manifest and terminal themselves.
        fsync_dir(out)
        if time.monotonic() >= START+RESOURCE["owner_success_seconds"]:
            status = "failed"
        print(json.dumps(dict(schema="hepta.schur-two-field-consumer.owner-exit-observation.v1",
            execution_id=KEY,status=status,intended_exit=0 if status == "completed_diagnostic" else 1,
            elapsed=time.monotonic()-START,evidence_files=len(final),
            evidence_bytes=sum(x["bytes"] for x in final),actual_external_exit_still_required=True),
            sort_keys=True),flush=True)
    return 0 if status == "completed_diagnostic" else 1


if __name__ == "__main__":
    raise SystemExit(main())
