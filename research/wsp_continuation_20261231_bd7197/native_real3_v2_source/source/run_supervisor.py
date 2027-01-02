# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One fixed NDU arithmetic qualification with unreaped-leader cleanup."""
import time
START_NS=time.monotonic_ns()
import argparse,ctypes,hashlib,json,os,resource,signal,stat,subprocess,sys
from pathlib import Path

LIMITS={"qualification":(240,200)}
LOG_CAP=65536
FILE_CAP=8*1024*1024
TOTAL_EVIDENCE_CAP=64*1024*1024
def need(v,c):
    if not v:raise ValueError(c)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def canonical(p):
    p=Path(p);need(p.is_absolute() and p.resolve()==p,"CANONICAL_NO_SYMLINK_PATH")
    return p
def pinned(path,expected,size=None):
    p=canonical(path);fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_size<=16*1024*1024,"BOUNDED_OWNER_INPUT")
        with os.fdopen(fd,"rb",closefd=False) as f:raw=f.read(16*1024*1024+1)
        after=os.fstat(fd)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"INPUT_MUTATED")
    finally:os.close(fd)
    need(sha(raw)==expected and len(raw)==before.st_size and(size is None or len(raw)==size),"INPUT_SHA256")
    return raw
def create(p,raw):
    p=canonical(p);fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:f.write(raw);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def descriptor(p):
    p=canonical(p);before=p.stat();need(stat.S_ISREG(before.st_mode) and before.st_size<=FILE_CAP,"EVIDENCE_FILE_CAP")
    h=hashlib.sha256();n=0
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b);n+=len(b)
    after=p.stat()
    need(n==before.st_size and(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"EVIDENCE_MUTATION")
    return {"path":str(p),"bytes":n,"sha256":h.hexdigest()}
def now():return time.monotonic_ns()

def main():
    parser=argparse.ArgumentParser()
    for key in ("phase","config","config_sha256","admission","admission_sha256"):
        parser.add_argument("--"+key,required=True)
    a=parser.parse_args();need(a.phase in LIMITS,"PHASE")
    seconds,cpu=LIMITS[a.phase]
    success_deadline=START_NS+seconds*1_000_000_000
    hard_deadline=success_deadline+4_000_000_000
    def alarm(*_):raise TimeoutError("original379 owner absolute deadline")
    def cpu_alarm(*_):raise TimeoutError("original379 owner CPU bound")
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,cpu_alarm);signal.signal(signal.SIGTERM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,(hard_deadline-now())/1e9))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(5,241))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,4294967296))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_CAP,FILE_CAP));os.umask(0o077)
    config=json.loads(pinned(a.config,a.config_sha256))
    need(config.get("schema")=="hepta.original379-real3.run-config.v1"
         and config["phase"]==a.phase,"BOUND_NEW_PHASE_CONFIG")
    admission=json.loads(pinned(a.admission,a.admission_sha256))
    need(admission.get("schema")=="hepta.original379-real3.root-admission.v1"
         and admission["run_config_sha256"]==a.config_sha256 and admission["phase"]==a.phase
         and admission["source_freeze_sha256"]==config["source_freeze"]["sha256"],
         "ROOT_ISSUED_PHASE_IDENTITY")
    need(admission["scientific_execution_admitted"] is True and admission["production_adoption_admitted"] is False,
         "ROOT_EXPLICIT_ONCE_SCIENCE_GATE")
    source_root=canonical(config["source_root"])
    need(str(source_root)=="/home/qian-qi/HeptaRuntimeTasks/wsp-original379-real3-owner-bd719729-v2"
         and config["run_root"]==str(source_root)+".qualification_once","FIXED_NDU_NAMESPACES")
    sf=config["source_freeze"];freeze=json.loads(pinned(sf["path"],sf["sha256"],sf["bytes"]))
    need(freeze["schema"]=="hepta.original379-real3.source-freeze.v1"
         and 1<=len(freeze["files"])<=160,"NEW_SOURCE_CLOSURE")
    rows=freeze["files"];need(len({r["path"] for r in rows})==len(rows),"UNIQUE_FILES")
    for row in rows:
        r=Path(row["path"])
        need(not r.is_absolute() and ".." not in r.parts and r.as_posix()==row["path"],"SOURCE_RELATIVE_PATH")
        pinned(source_root/r,row["sha256"],row["bytes"])
    need(Path(__file__).resolve()==source_root/"source"/"run_supervisor.py","THIS_EXACT_OWNER")
    worker=source_root/"source"/"run_worker.py"
    need(any(r["path"]=="source/run_worker.py" for r in rows),"FIXED_WORKER_BOUND")
    run_root=canonical(config["run_root"])
    need(not run_root.exists() and not run_root.is_relative_to(source_root),"FRESH_SEPARATE_PHASE_NAMESPACE")
    need(now()<success_deadline,"NO_LATE_ROOT_CREATION")
    run_root.mkdir(mode=0o700,parents=False,exist_ok=False)
    outer=run_root/"external";outer.mkdir(mode=0o700)
    output=run_root/"phase"
    proc=None;spawn_attempted=False;popen_completed=False;reaped=False;cleanup_called=False
    code=None;observed_exit=False;error=None;result_desc=None;manifest_desc=None
    stdout=stderr=None;deadline_pass=False;started_ns=None;registration_complete=False
    owner_pid=os.getpid();terminal=None
    libc=ctypes.CDLL(None,use_errno=True)
    libc.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong]
    libc.prctl.restype=ctypes.c_int
    def child_setup():
        if libc.prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=owner_pid:os._exit(121)
        resource.setrlimit(resource.RLIMIT_CPU,(cpu,241))
        resource.setrlimit(resource.RLIMIT_AS,(4294967296,4294967296))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_CAP,FILE_CAP))
        os.umask(0o077)
        signal.pthread_sigmask(signal.SIG_SETMASK,previous)
    def cleanup_once():
        nonlocal cleanup_called,reaped,code
        if proc is None or cleanup_called:return
        cleanup_called=True
        need(os.getpgid(proc.pid)==proc.pid,"HELD_UNREAPED_LEADER_OWNS_GROUP")
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        remaining=(hard_deadline-now())/1e9
        need(remaining>0,"NO_NEW_CLEANUP_DEADLINE")
        code=proc.wait(timeout=remaining);reaped=True
    try:
        stdout=(outer/"worker.stdout").open("xb");stderr=(outer/"worker.stderr").open("xb")
        command=[sys.executable,"-I","-B",str(worker),"--config",a.config,"--config_sha256",a.config_sha256,
                 "--admission",a.admission,"--admission_sha256",a.admission_sha256,
                 "--deadline_ns",str(success_deadline)]
        create(outer/"DISPATCH_INTENT.private.json",wire({
          "schema":"hepta.original379-real3.external-intent.v1","phase":a.phase,
          "config_sha256":a.config_sha256,"admission_sha256":a.admission_sha256,
          "source_freeze":sf,"owner_pid":owner_pid,"owner_pgid":os.getpgrp(),
          "absolute_success_deadline_ns":str(success_deadline),
          "absolute_cleanup_deadline_ns":str(hard_deadline),"argv":command,
          "automatic_retry":False,"prior_SDK_stores_touched":False,
          "same_artifact_baseline_candidate":True,"isolated_guard_adoption_and_leases":True,
          "production_adoption":False,"parameter_store_archived_clone_only":True}))
        need(now()<success_deadline,"INTENT_FSYNC_SPENT_ORIGINAL_WALL_BUDGET")
        previous=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
        try:
            spawn_attempted=True
            proc=subprocess.Popen(command,cwd=source_root,stdin=subprocess.DEVNULL,
                stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=child_setup,close_fds=True)
            popen_completed=True;started_ns=now()
            need(os.getpgid(proc.pid)==proc.pid,"ACTUAL_WORKER_GROUP")
            registration_complete=True
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,previous)
        create(outer/"PROCESS_STARTED.private.json",wire({
          "pid":proc.pid,"pgid":proc.pid,"ppid":owner_pid,"argv":command,
          "observed_started_ns":str(started_ns),"parent_death_signal":"SIGKILL",
          "worker_CPU_soft_hard_seconds":[cpu,241],"worker_AS_bytes":4294967296,
          "required_task_cgroup_MemoryMax_bytes":1073741824,
          "required_task_CPUQuota_percent":100,
          "SDK_children_have_original_own_PGID_and_PDEATHSIG":True}))
        while True:
            need(now()<success_deadline,"ABSOLUTE_SUCCESS_DEADLINE")
            need(os.fstat(stdout.fileno()).st_size<=LOG_CAP and os.fstat(stderr.fileno()).st_size<=LOG_CAP,
                 "BOUNDED_LOGS")
            seen=os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
            if seen is not None and seen.si_pid==proc.pid:
                observed_exit=True
                need(now()<success_deadline,"TERMINAL_OBSERVED_INSIDE_SUCCESS_DEADLINE")
                break
            time.sleep(min(.02,max(0,(success_deadline-now())/1e9)))
        cleanup_once()
        need(code==0,"WORKER_REAL_NONZERO_EXIT")
        for stream in (stdout,stderr):
            need(os.fstat(stream.fileno()).st_size<=LOG_CAP,"FINAL_LOG_CAP")
            stream.flush();os.fsync(stream.fileno())
        for row in rows:pinned(source_root/row["path"],row["sha256"],row["bytes"])
        result_desc=descriptor(output/"RESULT.private.json")
        result=json.loads(pinned(result_desc["path"],result_desc["sha256"],result_desc["bytes"]))
        need(result["status"]=="completed_real3_arithmetic_and_isolated_owner_restoration" and
             result["counts_finalized"] is True and result["source_input_environment_postcheck"] is True and
             result["service_store_closed"] is True and result["parameter_clone_store_closed"] is True and
             result["actual_target_counts"]["compile_entries"]==2 and
             result["actual_target_counts"]["compile_returned_tuples"]==2 and
             result["actual_target_counts"]["native_calls_reported"]==6 and
             result["actual_target_counts"]["VM_cases_reported"]==6 and
             result["actual_output_comparisons"]["native_calls_confirmed"]==6 and
             result["actual_output_comparisons"]["VM_cases_confirmed"]==6 and
             result["actual_native_calls_total"]==24 and result["parameter_owner_transactions"]==3 and
             result["staged_guard_native_calls"]==3 and result["parameter_native_primitives"]==15 and
             result["all_restored_to_original_current"] is True and
             result["all_30_raw_native_backings_preserved"] is True and
             result["all_44_raw_streams_preserved"] is True and
             result["actual_target_counts"]["backing_snapshots_fsynced"]==12 and
             result["actual_target_counts"]["backing_bytes_fsynced"]==2280960 and
             result["actual_target_counts"]["raw_stream_complete_files"]==8 and
             result["owner_transactions"]["lease_custody"]["counts"]["entry_attempts"]==18 and
             result["lease_counts"]["acquire_completed"]==result["lease_counts"]["release_completed"]==3 and
             result["private_guard_code_adoption_calls"]==1 and
             result["production_code_adoptions"]==result["production_parameter_adoptions"]==
             result["positive_quality_acceptance_calls"]==0 and
             result["production_adoption_admitted"] is False,"EXACT_REAL3_REJECT_AND_ROLLBACK_RESULT")
        # Bind the closed SDK SQL/artifact store without rerunning any target.
        files=[];total=0
        for base,dirs,names in os.walk(run_root,followlinks=False):
            need(now()<success_deadline,"MANIFEST_TIME_REMAINS_IN_PHASE_BUDGET")
            for d in dirs:need(not (Path(base)/d).is_symlink(),"NO_EVIDENCE_DIRECTORY_SYMLINK")
            for name in sorted(names):
                p=Path(base)/name;need(not p.is_symlink(),"NO_EVIDENCE_FILE_SYMLINK")
                row=descriptor(p);row["relative_path"]=p.relative_to(run_root).as_posix()
                files.append(row);total+=row["bytes"]
                need(len(files)<=4096 and total<=TOTAL_EVIDENCE_CAP,"TOTAL_EVIDENCE_CAP")
        manifest={"schema":"hepta.original379-real3.evidence-manifest.v1",
          "phase":a.phase,"files":sorted(files,key=lambda r:r["relative_path"]),
          "file_count":len(files),"bytes":total,"result":result_desc,
          "terminal_and_manifest_self_excluded":True,
          "contains_private_capability_references_do_not_publish":True}
        mp=outer/"EVIDENCE_MANIFEST.private.json";create(mp,wire(manifest));manifest_desc=descriptor(mp)
        need(now()<success_deadline,"RESULT_MANIFEST_FSYNC_WITHIN_BUDGET")
        deadline_pass=True
    except BaseException as exc:error={"type":type(exc).__name__,"message":str(exc)}
    finally:
        try:cleanup_once()
        except BaseException as exc:error={"prior":error,"cleanup_type":type(exc).__name__,"cleanup_message":str(exc)}
        for stream in (stdout,stderr):
            if stream is not None:
                try:stream.flush();os.fsync(stream.fileno());stream.close()
                except BaseException as exc:error={"prior":error,"log_close_type":type(exc).__name__}
        success=bool(error is None and code==0 and reaped and deadline_pass and now()<success_deadline)
        terminal={"schema":"hepta.original379-real3.external-terminal.v1","phase":a.phase,
          "status":"completed" if success else "failed_or_unknown_not_retried",
          "worker_exit_code":code,"owner_success_exit_planned":0 if success else 1,
          "worker_spawn_attempted":spawn_attempted,"worker_popen_completed":popen_completed,
          "worker_registration_complete":registration_complete,"worker_observed_WNOWAIT":observed_exit,
          "owned_group_cleanup_once":cleanup_called,"worker_reaped":reaped,
          "result":result_desc,"evidence_manifest":manifest_desc,"source_freeze":sf,
          "run_config_sha256":a.config_sha256,"root_admission_sha256":a.admission_sha256,
          "success_wall_seconds":seconds,"absolute_extra_cleanup_seconds":4,
          "deadline_pass":success,"error":error,
          "elapsed_before_terminal_fsync_seconds":(now()-START_NS)/1e9,
          "owner_CPU_prefix_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime+
              resource.getrusage(resource.RUSAGE_SELF).ru_stime,
          "reaped_worker_CPU_prefix_seconds":resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
              resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
          "actual_outer_exit_requires_external_provider_terminal":True,
          "all_target_children_known_terminal":True if success else None,
          "failure_requires_original_SDK_journal_and_cgroup_observation":not success,
          "UNKNOWN_replayed_or_retired":False,"production_adoption_count":0}
        create(outer/"EXTERNAL_TERMINAL.private.json",wire(terminal))
        if success:
            # Include both newly written metadata files.  No file is written
            # after this final read-only inventory; true success requires exit 0.
            final_files=0;final_bytes=0
            for base,dirs,names in os.walk(run_root,followlinks=False):
                need(now()<success_deadline,"FINAL_INVENTORY_INSIDE_SUCCESS_DEADLINE")
                for name in dirs:
                    need(not (Path(base)/name).is_symlink(),"FINAL_DIRECTORY_NOT_SYMLINK")
                for name in names:
                    p=Path(base)/name;st=p.stat(follow_symlinks=False)
                    need(stat.S_ISREG(st.st_mode),"FINAL_REGULAR_EVIDENCE_FILE")
                    final_files+=1;final_bytes+=st.st_size
                    need(st.st_size<=FILE_CAP and final_files<=4096
                         and final_bytes<=TOTAL_EVIDENCE_CAP,"FINAL_INCLUDING_MANIFEST_TERMINAL_CAP")
        need(now()<(success_deadline if success else hard_deadline),"FINAL_TERMINAL_FSYNC_WITHIN_FIXED_BUDGET")
    return 0 if terminal["status"]=="completed" else 1

if __name__=="__main__":raise SystemExit(main())
