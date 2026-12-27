#!/usr/bin/env python3
"""Independent bounded parent for one old33 sufficient rank-interval diagnostic; host venue draft; stdlib only."""
import hashlib,json,math,os,resource,signal,stat,subprocess,sys,time,traceback,types,zipfile
from pathlib import Path
KEY="wsp601614-old33q56-inner-local-20261221-v1"
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
RU_FIELDS=("ru_utime","ru_stime","ru_maxrss","ru_ixrss","ru_idrss","ru_isrss","ru_minflt","ru_majflt","ru_nswap","ru_inblock","ru_oublock","ru_msgsnd","ru_msgrcv","ru_nsignals","ru_nvcsw","ru_nivcsw")
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def checked(pin):
    p=Path(pin["path"]);need(p.is_absolute() and not p.is_symlink(),"absolute regular pinned path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"single-link regular file")
        need(s.st_size==pin["bytes"] and s.st_size<=16*1024*1024,"exact bounded file size")
        b=f.read(s.st_size+1);t=os.fstat(f.fileno())
    need(all(getattr(s,k)==getattr(t,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable input")
    need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"whole pinned file")
    return b
def write_new(p,b,cap=4*1024*1024):
    need(type(b) is bytes and len(b)<=cap,"bounded immutable control output")
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(b)
        while view:
            n=os.write(fd,view);need(n>0,"positive write");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need(p.read_bytes()==b,"whole output readback")
    return {"path":str(p),"bytes":len(b),"sha256":sha(b)}
def snapshot(kind):
    v=resource.getrusage(kind)
    return {k:getattr(v,k) for k in RU_FIELDS}
def cpu_delta(after,before):return (after["ru_utime"]-before["ru_utime"])+(after["ru_stime"]-before["ru_stime"])
def full_pin(p,cap=128*1024*1024):
    p=Path(p);s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap,"bounded regular output")
    h=hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b=f.read(1024*1024)
            if not b:break
            h.update(b)
    t=p.lstat()
    need(all(getattr(s,k)==getattr(t,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"unchanged output during hash")
    return {"path":str(p),"bytes":s.st_size,"sha256":h.hexdigest()}
def main():
    total_wall0=time.monotonic();parent_initial=snapshot(resource.RUSAGE_SELF)
    need(len(sys.argv)==3,"usage: run_once.py absolute_envelope exact_sha256")
    ep=Path(sys.argv[1]);need(ep.is_absolute() and len(sys.argv[2])==64,"explicit frozen envelope")
    raw=ep.read_bytes();need(len(raw)<=1024*1024 and sha(raw)==sys.argv[2],"exact envelope bytes")
    e=json.loads(raw)
    need(e["scientific_key"]==KEY and e["scientific_child_launches_max"]==1 and e["automatic_retry"] is False,"fixed sole execution contract")
    need(e["minimum_free_bytes"]==536870912,"512 MiB execution free-space gate")
    need(e["prior_cloud_account"]["scientific_wrapper_calls"]==0 and
         e["prior_cloud_account"]["scientific_child_calls"]==0 and
         e["cumulative_native_query_limit"]==28,"fixed prior-zero and cumulative account")
    need(e["child_limits"]=={"cpu_seconds":[45,46],"wall_seconds":60,"address_space_bytes":1073741824,"file_bytes":4194304,"nofile":64,"nice":15,"affinity_count":1},"new independent scientific budget")
    root=Path(e["execution_root"]);need(root.is_absolute() and not root.exists(),"create-only execution root")
    root.mkdir(mode=0o700);control=root/"control";control.mkdir(mode=0o700);work=root/"work";work.mkdir(mode=0o700)
    receipt={"schema":"wsp.old33-rank-interval-host-parent-receipt.v1","scientific_key":KEY,
        "execution_root":str(root),"envelope":{"path":str(ep),"bytes":len(raw),"sha256":sha(raw)},
        "physical_venue":e["physical_venue"],
        "provider_attestation":False,"scientific_child_launches_max":1,"child_launch_attempts":0,
        "child_pid":None,"child_wait4":None,"child_exit_code":None,"timeout":False,
        "scientific_completed":False,"collection_complete":False,"automatic_retry":False,
        "parent_initial_rusage":parent_initial,"parent_rusage_start":None,
        "existing_cloud_jobs_modified":False,"prior_cloud_account":e["prior_cloud_account"],
        "cumulative_native_query_limit":28,"saved_inverse_comparison":None,"errors":[]}
    claim=Path(e["durable_claim"]);child=None;waited=False;start_wall=None;start_usage=None;retained=[]
    def alarm_handler(signum,frame):raise TimeoutError("independent parent 120-second wall envelope")
    def record_wait(pid,status,ru):
        nonlocal waited
        need(child is not None and pid==child.pid,"original child only")
        code=os.waitstatus_to_exitcode(status);child.returncode=code;waited=True
        receipt["child_wait4"]={"pid":pid,"raw_status":status,"rusage":{k:getattr(ru,k) for k in RU_FIELDS}}
        receipt["child_exit_code"]=code
    def kill_and_reap(reason):
        if child is None or waited:return
        receipt.setdefault("forced_stop_reasons",[]).append(reason)
        try:os.killpg(child.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        pid,status,ru=os.wait4(child.pid,0);record_wait(pid,status,ru)
    try:
        write_new(control/"ENVELOPE_FROZEN.json",raw)
        write_new(control/"PARENT_SOURCE.py",Path(__file__).read_bytes())
        python_path=Path(e["python"]);need(str(python_path)==e["python_pin"]["path"] and python_path.resolve()==Path(sys.executable).resolve(),"same pinned interpreter")
        checked(e["python_pin"]);checked(e["parent_pin"])
        need(Path(__file__).resolve()==Path(e["parent_pin"]["path"]),"frozen parent origin")
        for original in e["retained_reference_pins"].values():checked(original)
        comparison_raw=checked(e["comparison_source_pin"])
        comparison=types.ModuleType("old33_saved_inverse_parent_only")
        comparison.__file__=e["comparison_source_pin"]["path"]
        exec(compile(comparison_raw,comparison.__file__,"exec",dont_inherit=True),comparison.__dict__)
        for pin in e["input_pins"]:checked(pin)
        for pin in e["runtime_pins"].values():checked(pin)
        for pin in e["source_pins"].values():checked(pin)
        checked(e["entry_pin"]);protocol=json.loads(checked(e["protocol_pin"]))
        need(protocol["scientific_key"]==KEY and protocol["scientific_output_root"]==str(work/"scientific"),"exact output/key binding")
        need(all(name in protocol["zero_budgets"] for name in ("Actor","new_value_DP","BFS"))
             and protocol["limits"]["native_calls"]==28 and protocol["limits"]["native_rows"]==8932,
             "fixed complete319 inner28 workload only")
        inverse_reference=comparison.bind_saved_reference(e["saved_inverse_reference"],protocol,checked)
        receipt["saved_inverse_reference_binding"]=write_new(control/"SAVED_INVERSE_REFERENCE_BINDING.json",canonical(inverse_reference))
        need(time.process_time()<15,"metadata preflight CPU threshold")
        fs=os.statvfs(root);need(fs.f_bavail*fs.f_frsize>=e["minimum_free_bytes"],"sufficient actual execution volume space")
        allowed=sorted(os.sched_getaffinity(0));need(allowed,"available single CPU")
        affinity=[min(allowed)];receipt["chosen_affinity"]=affinity
        inherited={"CPU":resource.getrlimit(resource.RLIMIT_CPU),"AS":resource.getrlimit(resource.RLIMIT_AS),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE),"NOFILE":resource.getrlimit(resource.RLIMIT_NOFILE)}
        for name,required in (("CPU",math.floor(time.process_time())+91),("AS",1073741824),("FSIZE",71303168),("NOFILE",64)):
            need(inherited[name][1]==resource.RLIM_INFINITY or inherited[name][1]>=required,"parent inherited hard limit supports its frozen budget: "+name)
        receipt["parent_inherited_limits_before_child"]=inherited
        receipt["child_hard_CPU_not_greater_than_frozen_parent_hard_CPU"]=True
        receipt["space_before"]={"st_dev":os.stat(root).st_dev,"available_bytes":fs.f_bavail*fs.f_frsize,"required_bytes":e["minimum_free_bytes"]}
        claim_value={"scientific_key":KEY,"envelope_sha256":sha(raw),"execution_root":str(root),
            "process_launch_budget":1,"automatic_retry":False,"created_utc_seconds":time.time()}
        write_new(claim,canonical(claim_value))
        receipt["durable_claim"]=full_pin(claim)
        env={k:v for k,v in os.environ.items() if k in {"PATH","HOME","LANG","LC_ALL","TZ"}}
        env.update({k:"1" for k in THREAD_KEYS})
        env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",PYTHONHASHSEED="0",TMPDIR=str(work))
        def child_limits():
            resource.setrlimit(resource.RLIMIT_CPU,(45,46))
            resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
            resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
            resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            os.sched_setaffinity(0,set(affinity));os.setpriority(os.PRIO_PROCESS,0,15)
            signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(60)
        argv=[e["python"],"-I","-B","-u",e["entry_pin"]["path"]]
        receipt["exact_child_argv"]=argv
        write_new(control/"START_INTENT.json",canonical({"scientific_key":KEY,"argv":argv,"cwd":str(work),"limits":e["child_limits"],"actual_child_not_yet_confirmed":True}))
        stdout=os.open(control/"CHILD_STDOUT.log",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        stderr=os.open(control/"CHILD_STDERR.log",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            start_wall=time.monotonic();start_usage=snapshot(resource.RUSAGE_SELF);receipt["parent_rusage_start"]=start_usage
            receipt["child_launch_attempts"]=1
            child=subprocess.Popen(argv,cwd=work,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,preexec_fn=child_limits,start_new_session=True)
        finally:os.close(stdout);os.close(stderr)
        receipt["child_pid"]=child.pid
        write_new(control/"CHILD_STARTED.json",canonical({"pid":child.pid,"process_created":True,"scientific_entry_or_model_started_not_inferred":True}))
        # Parent limits apply after launch; its hard CPU and AS are no smaller than the child.
        # The initial inherited hard limits were already checked before the launch attempt.
        consumed=math.floor(time.process_time())
        resource.setrlimit(resource.RLIMIT_CPU,(consumed+90,consumed+91))
        resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
        resource.setrlimit(resource.RLIMIT_FSIZE,(71303168,71303168))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        os.sched_setaffinity(0,set(affinity));os.setpriority(os.PRIO_PROCESS,0,15)
        signal.signal(signal.SIGALRM,alarm_handler);signal.alarm(120)
        receipt["parent_limits_after_start"]={"cpu_absolute":list(resource.getrlimit(resource.RLIMIT_CPU)),"AS":1073741824,"FSIZE":71303168,"NOFILE":64,"wall_alarm_seconds":120,"same_affinity":affinity}
        while not waited:
            pid,status,ru=os.wait4(child.pid,os.WNOHANG)
            if pid:record_wait(pid,status,ru);break
            if time.monotonic()-start_wall>=60:
                receipt["timeout"]=True;kill_and_reap("parent observed 60-second child deadline");break
            time.sleep(.05)
        receipt["child_observed_wall_seconds"]=time.monotonic()-start_wall
        result_path=work/"scientific"/"RESULT.json"
        if result_path.exists():
            rp=full_pin(result_path,4*1024*1024);r=json.loads(result_path.read_bytes())
            receipt["scientific_result"]=rp;receipt["scientific_result_status"]=r.get("status")
            receipt["worker_body_completed"]=bool(r.get("scientific_completed") is True and
                r.get("finalization_complete") is True and not r.get("errors") and not r.get("denied_events")
                and not r.get("partial_streams"))
            entry_path=work/"ENTRY_RESULT.json"
            en=json.loads(entry_path.read_bytes());receipt["entry_result"]=full_pin(entry_path,4194304)
            need(en.get("scientific_key")==KEY and en.get("entry_exit_code")==0
                 and en.get("scientific_completed") is True and en.get("finalization_complete") is True
                 and not en.get("errors") and not en.get("runtime_denials_observed")
                 and en.get("all_input_source_runtime_bytes_unchanged_after") is True,
                 "entry fully completed without denied attempt")
            mpath=work/"scientific"/"OUTPUT_MANIFEST.json";mpin=full_pin(mpath,4194304)
            need(en["scientific_manifest"]["bytes"]==mpin["bytes"]
                 and en["scientific_manifest"]["sha256"]==mpin["sha256"]
                 and en["scientific_manifest"]["all_members_whole_byte_verified"] is True,
                 "actual entry manifest binding")
            manifest=json.loads(mpath.read_bytes());rows=manifest["files"]
            names=[v["path"] for v in rows]
            need(manifest.get("all_complete_records_closed") is True and not manifest.get("errors_present") and not manifest.get("partial_streams")
                 and len(names)==len(set(names)) and len(names)<=512 and "RESULT.json" in names,
                 "closed unique full scientific manifest")
            for row in rows:
                rel=Path(row["path"])
                need(not rel.is_absolute() and ".." not in rel.parts and "\\" not in row["path"],"local scientific member")
                actual=full_pin(work/"scientific"/row["path"],4194304)
                need(actual["bytes"]==row["bytes"] and actual["sha256"]==row["sha256"],"full original scientific member")
            actual_names=sorted(str(v.relative_to(work/"scientific")) for v in (work/"scientific").rglob("*") if v.is_file() or v.is_symlink())
            need(actual_names==sorted(names+["OUTPUT_MANIFEST.json"]),"complete scientific file namespace")
            receipt["full_scientific_manifest_verified"]=True;receipt["scientific_manifest"]=mpin
            receipt["scientific_completed"]=bool(receipt["child_exit_code"]==0 and receipt["worker_body_completed"]
                                                and not receipt["timeout"])
            receipt["sufficient_interval"]=r.get("interval")
            receipt["empty_interval_is_global_value_exclusion"]=False
            need(en.get("packet_retention",{}).get("byte_retention_complete") is True,"all fixed packets retained by entry")
            if receipt["scientific_completed"]:
                need(r["counts"]["native_head_call_intents"]<=28,"cumulative cloud0/local native cap")
                compared=comparison.compare_completed(r,inverse_reference)
                receipt["saved_inverse_comparison"]=write_new(work/"SAVED_INVERSE_COMPARISON.json",canonical(compared))
                receipt["saved_inverse_all_relations_true"]=compared["all_relations_true"]
                receipt["interval_comparison_not_a_native_query"]=True
        for pin in e["input_pins"]:checked(pin)
        for pin in e["runtime_pins"].values():checked(pin)
        for pin in e["source_pins"].values():checked(pin)
        checked(e["entry_pin"]);checked(e["protocol_pin"]);checked(e["parent_pin"])
        checked(e["comparison_source_pin"])
        for original in e["retained_reference_pins"].values():checked(original)
        receipt["all_pinned_bytes_unchanged_after"]=True
    except BaseException as error:
        receipt["errors"].append({"stage":"launch_or_wait","type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
        try:kill_and_reap("parent exception before final collection")
        except BaseException as stop_error:
            receipt["errors"].append({"stage":"reap","type":type(stop_error).__name__,"message":str(stop_error),"child_terminal_unknown":True})
    finally:
        try:
            paths=sorted(p for p in work.rglob("*") if p.is_file() or p.is_symlink())
            need(len(paths)<=600,"bounded full artifact namespace")
            total=0
            for p in paths:
                row=full_pin(p,4*1024*1024);row["relative_path"]=str(p.relative_to(work));total+=row["bytes"];retained.append(row)
            need(total<=67108864,"complete child output bounded by 64 MiB")
            outzip=control/"OUTPUTS.zip"
            with zipfile.ZipFile(outzip,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=False) as z:
                for row in retained:z.write(row["path"],row["relative_path"])
                z.writestr("PARENT_ARCHIVE_MEMBERS.json",canonical({"files":retained,"full_raw_bytes":total,"no_recursive_zip":True}))
            zpin=full_pin(outzip,71303168);need(total+zpin["bytes"]<=138412032,"raw plus archive <=132 MiB")
            with zipfile.ZipFile(outzip,"r") as z:
                need(z.namelist()==[r["relative_path"] for r in retained]+["PARENT_ARCHIVE_MEMBERS.json"],"full archive namespace")
                for row in retained:
                    b=z.read(row["relative_path"])
                    need(len(b)==row["bytes"] and sha(b)==row["sha256"],"all output members roundtripped")
            receipt["collection_complete"]=True;receipt["retained_outputs"]=retained
            receipt["raw_output_bytes"]=total;receipt["output_archive"]=zpin
        except BaseException as error:
            receipt["collection_complete"]=False;receipt["retained_outputs_verified_prefix"]=retained
            receipt["errors"].append({"stage":"full_collection","type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"raw_outputs_not_deleted":True})
        signal.alarm(0)
        after=snapshot(resource.RUSAGE_SELF);receipt["parent_final_rusage"]=after
        receipt["parent_cpu_total_seconds"]=after["ru_utime"]+after["ru_stime"]
        receipt["parent_cpu_increment_from_initial_seconds"]=cpu_delta(after,parent_initial)
        receipt["parent_cpu_increment_from_START_seconds"]=None if start_usage is None else cpu_delta(after,start_usage)
        receipt["parent_wall_total_seconds"]=time.monotonic()-total_wall0
        receipt["parent_wall_from_START_seconds"]=None if start_wall is None else time.monotonic()-start_wall
        receipt["supervisor_result_is_provider_attestation"]=False
        receipt["ENTRY_RESULT_is_independent_watchdog"]=False
        receipt["success"]=bool(receipt["scientific_completed"] and receipt["collection_complete"] and not receipt["errors"])
        for n in ("CHILD_STDOUT.log","CHILD_STDERR.log"):
            if (control/n).exists():
                try:receipt[n]=full_pin(control/n,4194304)
                except BaseException as error:receipt["errors"].append({"stage":"stdio_hash","type":type(error).__name__,"message":str(error)})
        receipt["success"]=bool(receipt["scientific_completed"] and receipt["collection_complete"] and not receipt["errors"])
        pin=write_new(control/"PROCESS_RECEIPT.json",canonical(receipt))
        if claim.exists():
            write_new(str(claim)+".terminal.json",canonical({"scientific_key":KEY,"process_receipt":pin,
                "actual_child_exit_code":receipt["child_exit_code"],"child_pid":receipt["child_pid"],"success":receipt["success"],"repeat_forbidden":True}))
        print(json.dumps({"process_receipt":pin,"success":receipt["success"],"child_exit_code":receipt["child_exit_code"],"scientific_completed":receipt["scientific_completed"],"collection_complete":receipt["collection_complete"]}),flush=True)
    return 0 if receipt["success"] else 2
if __name__=="__main__":raise SystemExit(main())

