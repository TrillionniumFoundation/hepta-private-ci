"""One local carrier for the frozen Q147 native sweep; no scientific imports.
One private child, original streams, exact wait4, bounded retained files.
"""
from pathlib import Path
import hashlib,json,os,resource,signal,stat,subprocess,sys,time,traceback

HERE=Path(__file__).resolve().parent
ENVELOPE_SHA256="3cf02a016265122e292aec0e06a704f6c87d135407e84bed4a840aab42160f95"
START,CPU0=time.monotonic(),time.process_time()
CHILD=None
WAIT_STATUS=None
WAIT_USAGE=None

def need(ok,why):
    if not ok:raise ValueError(why)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def read_regular(path,maximum,private=False,single_link=True):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path,"canonical original path")
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=maximum
             and (not single_link or before.st_nlink==1),"bounded original regular file")
        if private:
            need(before.st_uid==os.geteuid() and before.st_mode&0o077==0,"private original owner")
        chunks,remaining=[],before.st_size
        while remaining:
            block=os.read(fd,min(remaining,1<<20));need(block,"complete original file")
            chunks.append(block);remaining-=len(block)
        need(os.read(fd,1)==b"","no file growth")
        after,current=os.fstat(fd),path.lstat()
        fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
        need(all(getattr(before,k)==getattr(after,k)==getattr(current,k) for k in fields),"stable whole read")
        return b"".join(chunks)
    finally:os.close(fd)

def checked(item,maximum=4<<20,private=False,single_link=True):
    raw=read_regular(item["path"],maximum,private,single_link)
    need(len(raw)==item["bytes"] and sha(raw)==item["sha256"],"complete frozen pin")
    return raw

def write(path,value,maximum=131072):
    raw=value if isinstance(value,bytes) else encode(value)
    need(len(raw)<=maximum,"bounded original receipt")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);need(n>0,"complete receipt write");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    return {"bytes":len(raw),"sha256":sha(raw)}

def usage(v):
    return {"user_CPU_seconds":v.ru_utime,"system_CPU_seconds":v.ru_stime,
        "maxrss_KiB":v.ru_maxrss,"minor_faults":v.ru_minflt,"major_faults":v.ru_majflt,
        "voluntary_switches":v.ru_nvcsw,"involuntary_switches":v.ru_nivcsw}

def inputs(e):
    root=Path(e["private_input_root"])
    need(root.resolve()==root and root.is_dir() and not root.is_symlink(),"private source directory")
    names={i["name"] for i in e["private_inputs"]}
    need(len(names)==len(e["private_inputs"])==13 and {p.name for p in root.iterdir()}==names
         and sum(i["bytes"] for i in e["private_inputs"])==6757222,"all13 original inputs and exact total")
    for i in e["private_inputs"]:
        need(Path(i["name"]).name==i["name"],"private leaf")
        checked({"path":str(root/i["name"]),"bytes":i["bytes"],"sha256":i["sha256"]},private=True)

def sources_and_runtime(e):
    checked(e["entry"],262144);raw=checked(e["protocol"],65536)
    for i in e["runtime_file_pins"]:checked(i,32<<20,single_link=False)
    m=json.loads(checked(e["metadata_result"],65536))
    a=json.loads(checked(e["metadata_admission"],131072))
    need(m["status"]=="LOSSLESS_NATIVE_INPUT_METADATA_ADMITTED" and m["exit_code"]==0
         and m["error"] is None and m["counts"]["shared_decodes_returned"]==1
         and a["lossless_native_row_metadata_admission_passed"] is True
         and a["complete_shared_compilation_succeeded"] is True,"actual metadata gate, never rerun")
    p=json.loads(raw)
    need(p["scientific_key"]==e["scientific_key"] and p["target_calls"]==27 and p["sweeps"]==1
         and p["rows"]==13459 and p["dimension"]==147
         and p["execution_venue"]=="current_session_local_private_process"
         and p["official_cloud_attestation_claimed"] is False
         and p["collected_artifacts"]==e["collected_artifacts"]
         and p["private_input_total_bytes"]==e["private_input_total_bytes"]==6757222,
         "unchanged one-sweep scientific protocol and local venue")
    return p

def child_setup(cpu):
    for k,v in ((resource.RLIMIT_CPU,(45,46)),(resource.RLIMIT_AS,(1<<30,1<<30)),
                (resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),
                (resource.RLIMIT_CORE,(0,0))):resource.setrlimit(k,v)
    os.sched_setaffinity(0,{cpu});os.setpriority(os.PRIO_PROCESS,0,15)
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.alarm(60)
    os.write(2,encode({"schema":"hepta.local-native.preexec-resources.v1",
        "CPU":[45,46],"AS":[1<<30,1<<30],"FSIZE":[4<<20,4<<20],"NOFILE":[64,64],
        "CORE":[0,0],"affinity":[cpu],"nice":15,"child_alarm_seconds":60,"worker_not_yet_execed":True}))

def wait_owned(deadline):
    global WAIT_STATUS,WAIT_USAGE
    while WAIT_STATUS is None:
        pid,status,used=os.wait4(CHILD.pid,os.WNOHANG)
        if pid==CHILD.pid:
            WAIT_STATUS,WAIT_USAGE=status,used
            CHILD.returncode=os.waitstatus_to_exitcode(status);return True
        remaining=deadline-time.monotonic()
        if remaining<=0:return False
        time.sleep(min(0.02,remaining))
    return True

def kill_and_reap():
    if CHILD is None or WAIT_STATUS is not None:return
    try:os.killpg(CHILD.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    need(wait_owned(time.monotonic()+3),"bounded original child terminal not confirmed")

def alarm(_signal,_frame):raise TimeoutError("whole local native carrier wall75")

def main():
    global CHILD
    os.umask(0o077);signal.signal(signal.SIGALRM,alarm);signal.alarm(75)
    envelope_raw=read_regular(HERE/"LOCAL_ENVELOPE_FROZEN.json",65536)
    need(sha(envelope_raw)==ENVELOPE_SHA256,"actual frozen local envelope")
    e=json.loads(envelope_raw)
    need(e["schema"]=="hepta.q147.native-fixed-sweep.local-envelope.v1"
         and e["scientific_key"]=="wsp601614-q147-native-fixed-sweep-20261220-v1"
         and e["maximum_scientific_child_launches"]==1 and e["automatic_retry"] is False
         and e["official_cloud_attestation_claimed"] is False,"one local owning identity")
    claim,root=Path(e["claim_root"]),Path(e["execution_root"])
    need(claim.is_absolute() and root.is_absolute() and claim.parent.resolve()==claim.parent
         and root.parent.resolve()==root.parent and not claim.exists() and not root.exists(),
         "create-only persistent claim and execution root")
    claim.mkdir(mode=0o700)
    claim_pin=write(claim/"CLAIM.json",{"scientific_key":e["scientific_key"],
        "envelope_sha256":ENVELOPE_SHA256,"parent_pid":os.getpid(),"automatic_retry":False,
        "unknown_outcome_same_identity_reconciliation_only":True})
    root.mkdir(mode=0o700);control,work=root/"control",root/"work"
    control.mkdir(mode=0o700);work.mkdir(mode=0o700)
    write(control/"LOCAL_ENVELOPE_FROZEN.json",envelope_raw)
    write(control/"run_once.py",read_regular(Path(__file__).resolve(),65536))
    result={"schema":"hepta.q147.local-native-controller-result.v1","scientific_key":e["scientific_key"],
        "envelope_sha256":ENVELOPE_SHA256,"claim":claim_pin,"subprocess_launch_attempts":0,
        "Popen_returned":False,"scientific_child_launches":0,"child_pid":None,"child_exit_code":None,
        "child_timed_out":False,"child_terminal_confirmed":False,
        "input_and_source_bytes_unchanged_after":False,"official_cloud_attestation_claimed":False,
        "metadata_gate_reexecuted":False,"scientific_success_inferred_from_presence":False,
        "automatic_retry":False,"native_quality_or_deployment_admission":False}
    code,launch_time=2,None
    try:
        need(sys.flags.isolated==1 and str(Path(sys.executable).resolve())==e["python"],"fixed isolated interpreter")
        need(not any(n in sys.modules for n in ("numpy","run_native_q147","native_sweep")),"parent import isolation")
        inputs(e);sources_and_runtime(e);cpu=e["selected_cpu"]
        need(cpu in os.sched_getaffinity(0),"same selected available CPU")
        write(work/"local-input-bytes.json",{"schema":"hepta.local-input-bytes.v1",
            "official_provider_attestation":False,"complete_original_bytes_verified":True,
            "private_inputs":e["private_inputs"],"total_bytes":6757222,"entry":e["entry"],
            "protocol":e["protocol"],"prior_actual_metadata_result":e["metadata_result"],
            "prior_actual_metadata_admission":e["metadata_admission"]},65536)
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
             "HEPTA_PRIVATE_INPUT_ROOT":e["private_input_root"]}
        for n in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
                  "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):env[n]="1"
        argv=[e["python"],"-I","-S","-B","-u",e["entry"]["path"]]
        write(control/"LAUNCH_INTENT.json",{"argv":argv,"cwd":str(work),"selected_cpu":cpu,
            "maximum_launches":1,"new_native_target_cap":27,"new_sweeps":1,
            "child_wall_seconds_including_launch":60})
        print(json.dumps({"stage":"native_launch_intent_durable","key":e["scientific_key"]}),flush=True)
        with (control/"stdout.log").open("xb") as stdout,(control/"stderr.log").open("xb") as stderr:
            launch_time=time.monotonic();result["subprocess_launch_attempts"]=1
            CHILD=subprocess.Popen(argv,cwd=work,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                close_fds=True,start_new_session=True,preexec_fn=lambda:child_setup(cpu))
            result.update(Popen_returned=True,scientific_child_launches=1,child_pid=CHILD.pid)
            resource.setrlimit(resource.RLIMIT_CPU,(10,12));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
            write(control/"CHILD_CREATED.json",{"pid":CHILD.pid,"process_group":CHILD.pid,
                "launch_monotonic":launch_time,"native_entry_success_not_inferred":True})
            if not wait_owned(launch_time+60):result["child_timed_out"]=True;kill_and_reap()
            stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        result.update(child_exit_code=CHILD.returncode,child_terminal_confirmed=True,
                      child_wall_seconds=time.monotonic()-launch_time)
        inputs(e);sources_and_runtime(e);result["input_and_source_bytes_unchanged_after"]=True
        actual_path=work/"scientific/RESULT.json"
        if actual_path.exists():
            actual_raw=read_regular(actual_path,131072,private=True);actual=json.loads(actual_raw)
            result["original_worker_result"]={"bytes":len(actual_raw),"sha256":sha(actual_raw)}
            result["worker_execution_completed"]=actual.get("execution_completed") is True
            result["worker_evidence_complete"]=actual.get("evidence_complete") is True
            result["worker_resource_gate_passed"]=actual.get("resource_gate_passed") is True
            if CHILD.returncode==0 and not result["child_timed_out"]:
                need(actual["scientific_key"]==e["scientific_key"] and actual["exit_code"]==0
                     and actual["scientific_steps_completed"] is True and result["worker_execution_completed"]
                     and result["worker_evidence_complete"] and result["worker_resource_gate_passed"]
                     and actual["native_counts"]["target_call_intents"]==27
                     and actual["native_counts"]["target_calls_returned"]==27,
                     "actual complete original sweep independent of primal feasibility")
                code=0
    except BaseException as error:
        result.update(error_type=type(error).__name__,error=str(error)[:4000],traceback=traceback.format_exc()[-16000:]);code=2
    finally:
        signal.alarm(0)
        try:kill_and_reap()
        except BaseException as error:
            result["cleanup_error"]={"type":type(error).__name__,"message":str(error)};code=2
        if WAIT_STATUS is not None:
            result.update(child_terminal_confirmed=True,child_exit_code=CHILD.returncode,
                          child_wait4_status=WAIT_STATUS,child_wait4_resources=usage(WAIT_USAGE))
        else:result["child_terminal_confirmed"]=False;code=2
        process_receipt=dict(result,parent_CPU_seconds_before_collection=time.process_time()-CPU0,
            parent_wall_seconds_before_collection=time.monotonic()-START,
            actual_scientific_resource_contract=e["scientific_resource"],
            receipt_scope="actual local wait4 and byte recheck; final collection/controller receipt still required",
            final_collection_success_not_claimed_here=True)
        try:
            write(work/"local-process-resources.json",process_receipt,65536)
            files,total=[],0
            need(len(e["collected_artifacts"])==len(set(e["collected_artifacts"]))==17
                 and set(e["artifact_caps"])==set(e["collected_artifacts"]),"closed17 output slots")
            for name in e["collected_artifacts"]:
                relative=Path(name);need(not relative.is_absolute() and ".." not in relative.parts,"safe output")
                path=work/relative
                if path.exists():
                    raw=read_regular(path,e["artifact_caps"][name],private=True);total+=len(raw)
                    need(total<=e["artifact_total_cap_bytes"]==32<<20,"actual32MiB collection cap")
                    files.append({"path":name,"present":True,"bytes":len(raw),"sha256":sha(raw)})
                else:files.append({"path":name,"present":False})
            result["all17_declared_artifacts_present"]=all(i["present"] for i in files)
            result["retained_declared_artifact_bytes"]=total
            result["local_artifact_manifest"]=write(control/"LOCAL_ARTIFACT_MANIFEST.json",
                {"schema":"hepta.local-native-retained-artifacts.v1","files":files,"total_bytes":total,
                 "official_provider_manifest":False,"presence_is_not_scientific_success":True})
            if not result["all17_declared_artifacts_present"]:code=2
        except BaseException as error:
            result["collection_error"]={"type":type(error).__name__,"message":str(error)};code=2
        for name in ("stdout.log","stderr.log"):
            path=control/name
            if path.exists():
                raw=read_regular(path,4<<20,private=True);result[name]={"bytes":len(raw),"sha256":sha(raw)}
        result.update(parent_exit_code=code,parent_CPU_seconds=time.process_time()-CPU0,
            whole_wrapper_wall_seconds=time.monotonic()-START,parent_resources_after=usage(resource.getrusage(resource.RUSAGE_SELF)),
            outer_process_wait4_not_claimed=True,posterior_feasibility_not_used_to_fabricate_execution_success=True)
        final_pin=write(control/"PROCESS_RECEIPT.json",result);write(claim/"PROCESS_RECEIPT.json",result)
        print(json.dumps({"stage":"local_native_terminal","key":e["scientific_key"],"exit_code":code,
            "child_exit_code":result["child_exit_code"],"child_terminal_confirmed":result["child_terminal_confirmed"],
            "receipt":final_pin},sort_keys=True),flush=True)
    return code

if __name__=="__main__":raise SystemExit(main())
