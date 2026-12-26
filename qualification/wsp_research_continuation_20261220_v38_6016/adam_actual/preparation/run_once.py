"""One finite local shared-data Adam proposal around the reviewed entry.

Parent: stdlib byte verification, one Popen, process limits, original streams,
artifact pins. No scientific/numerical import, retry, cloud SDK, or cloud write.
"""
import hashlib,json,os,resource,signal,stat,subprocess,sys,time,traceback
from pathlib import Path

HERE=Path(__file__).resolve().parent
ENVELOPE_SHA256="3ddea076e3cc3b2fa6f1c99d522f6dd7e168163d6eabd1e26df056b414a80582"
START=time.monotonic()
CPU_START=time.process_time()
SELF_USAGE_START=resource.getrusage(resource.RUSAGE_SELF)
CHILD=None

def need(ok,message):
    if not ok: raise ValueError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()

def write(path,value):
    raw=value if isinstance(value,bytes) else encode(value)
    need(len(raw)<=4<<20,"bounded evidence file")
    with Path(path).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return {"name":Path(path).name,"bytes":len(raw),"sha256":sha(raw)}

def checked(path,item,private=False):
    path=Path(path);before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and not path.is_symlink(),"regular independent input")
    need(before.st_size==item["bytes"]<=4<<20,"input byte bound")
    if private: need(before.st_uid==os.geteuid() and before.st_mode&0o077==0,"private original owner")
    raw=path.read_bytes();after=path.lstat()
    for field in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"):
        need(getattr(before,field)==getattr(after,field),"stable full read")
    need(len(raw)==item["bytes"] and sha(raw)==item["sha256"],"complete original SHA")
    return raw

def input_check(e):
    root=Path(e["input_root"])
    need(root.is_dir() and root.resolve()==root and not root.is_symlink(),"original input directory")
    names={x["name"] for x in e["inputs"]}
    need(len(names)==10 and {p.name for p in root.iterdir()}==names,"exact ten files")
    need(sum(x["bytes"] for x in e["inputs"])==e["input_total_bytes"]<=8388608,"complete same ten input bytes")
    for item in e["inputs"]:
        need(Path(item["name"]).name==item["name"],"input leaf")
        checked(root/item["name"],item,True)

def usage(r):
    names=("ru_utime","ru_stime","ru_maxrss","ru_ixrss","ru_idrss","ru_isrss",
           "ru_minflt","ru_majflt","ru_nswap","ru_inblock","ru_oublock",
           "ru_msgsnd","ru_msgrcv","ru_nsignals","ru_nvcsw","ru_nivcsw")
    return {name:getattr(r,name) for name in names}

def setup_child(cpu):
    # One forked child, before exec of the original entry.
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{cpu});os.setpriority(os.PRIO_PROCESS,0,15)
    signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.signal(signal.SIGALRM,signal.SIG_DFL)
    signal.alarm(60)  # Child wall bound survives loss of the parent.
    os.write(2,encode({"schema":"hepta.local-fallback.pre-exec-resources.v1",
        "CPU":[45,46],"AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],
        "NOFILE":[64,64],"CORE":[0,0],"affinity":[cpu],"nice":15,
        "scientific_entry_not_yet_execed":True}))

def alarm(signum,frame): raise TimeoutError("whole parent wrapper wall75")

def main():
    global CHILD
    os.umask(0o077);signal.signal(signal.SIGALRM,alarm);signal.alarm(75)
    raw=(HERE/"EXECUTION_ENVELOPE_FROZEN.json").read_bytes()
    need(sha(raw)==ENVELOPE_SHA256,"frozen envelope")
    e=json.loads(raw)
    need(e["scientific_key"]=="wsp601614-q147-same939b-adam-20261220-v1"
         and e["maximum_scientific_child_launches"]==1 and e["automatic_retry"] is False,"one owning key")
    root=Path(e["execution_root"])
    need(root.is_absolute() and ".." not in root.parts and not root.exists(),"create-only execution root")
    root.mkdir(mode=0o700);control=root/"control";work=root/"work"
    control.mkdir(mode=0o700);work.mkdir(mode=0o700)
    write(control/"CLAIM.json",{"scientific_key":e["scientific_key"],"parent_pid":os.getpid(),
        "envelope_sha256":ENVELOPE_SHA256,"monotonic_ns":time.monotonic_ns(),"automatic_retry":False})
    write(control/"EXECUTION_ENVELOPE_FROZEN.json",raw)
    write(control/"run_once.py",Path(__file__).read_bytes())
    result={"schema":"hepta.q147.local-shared-adam-process-receipt.v1","scientific_key":e["scientific_key"],
        "subprocess_launch_attempts":0,"scientific_child_launches":0,"child_exit_code":None,
        "child_timed_out":False,"launch_error":None,"input_bytes_unchanged_after":False,
        "official_Colab_attestation_claimed":False,"cloud_identity_replayed":False,
        "original_cloud_business_state_modified":False,"automatic_retry":False}
    code=2;child_wall=None;before=resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        need(sys.executable==e["python"],"selected normal interpreter")
        need("numpy" not in sys.modules and "q147_shared_adam_worker" not in sys.modules,"parent import isolation")
        input_check(e);entry=Path(e["entry"]["path"]);checked(entry,e["entry"])
        proof=json.loads(checked(e["common_process_receipt"]["path"],e["common_process_receipt"]))
        need(proof["schema"]=="hepta.q147.local-fallback-process-receipt.v1"
             and proof["scientific_key"]=="wsp601614-q147-same939b-common-20261220-v1"
             and proof["parent_exit_code"]==proof["child_exit_code"]==0
             and proof["scientific_child_launches"]==1
             and proof["input_bytes_unchanged_after"] is True
             and proof["official_Colab_attestation_claimed"] is False,"actual completed local common process")
        metadata=json.loads(checked(e["shared_metadata_admission"]["path"],e["shared_metadata_admission"]))
        metadata_result=json.loads(checked(e["shared_metadata_result"]["path"],e["shared_metadata_result"]))
        need(metadata_result["exit_code"]==0
             and metadata_result["status"]=="LOSSLESS_NATIVE_INPUT_METADATA_ADMITTED"
             and metadata["lossless_native_row_metadata_admission_passed"] is True
             and metadata["complete_shared_compilation_succeeded"] is True,
             "unique completed shared byte admission")
        protocol=json.loads((Path(e["input_root"])/"PROTOCOL_FROZEN.json").read_bytes())
        need(protocol["scientific_key"]==e["scientific_key"]
             and protocol["all_venues_combined_scientific_executions"]==1
             and protocol["maximum_common_compilations"]==0
             and protocol["training_steps"]==1000
             and metadata["decode_expectations"]==protocol["shared_decoder_expected"]
             and metadata["upstream_actual_result"]=={k:protocol["admitted_common_result"][k]
                                                        for k in ("bytes","sha256")},
             "same completed shared problem and fixed training contract")
        write(control/"LOCAL_INPUT_ATTESTATION_BEFORE.json",{"schema":"hepta.local-input-byte-attestation.v1",
            "official_provider_attestation":False,"files":e["inputs"],"entry":e["entry"],
            "protocol":e["scientific_protocol"],"complete_original_bytes_verified":True})
        available=sorted(os.sched_getaffinity(0));need(bool(available),"available original CPU affinity")
        cpu=available[0]
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
             "HEPTA_PRIVATE_INPUT_ROOT":e["input_root"]}
        for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
            env[name]="1"
        argv=[e["python"],"-I","-B","-u",str(entry)]
        write(control/"LAUNCH_INTENT.json",{"argv":argv,"cwd":str(work),"selected_cpu":cpu,
            "child_wall_seconds_including_launch":60,"maximum_launches":1,
            "parent_post_fork_CPU_soft_hard":[10,12],"parent_post_fork_AS_bytes":268435456})
        print(json.dumps({"stage":"launch_intent_durable","scientific_key":e["scientific_key"]}),flush=True)
        with (control/"stdout.log").open("xb") as out,(control/"stderr.log").open("xb") as err:
            child_wall=time.monotonic();result["subprocess_launch_attempts"]=1
            CHILD=subprocess.Popen(argv,cwd=work,env=env,stdin=subprocess.DEVNULL,
                stdout=out,stderr=err,close_fds=True,start_new_session=True,
                preexec_fn=lambda:setup_child(cpu))
            result["scientific_child_launches"]=1;result["child_pid"]=CHILD.pid
            # Applied after fork: parent caps cannot reduce or relax child caps.
            resource.setrlimit(resource.RLIMIT_CPU,(10,12))
            resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
            write(control/"CHILD_CREATED.json",{"pid":CHILD.pid,"process_group":CHILD.pid,
                "launch_monotonic":child_wall,"entry_execution_success_not_inferred":True})
            try: CHILD.wait(timeout=max(0.0,60-(time.monotonic()-child_wall)))
            except subprocess.TimeoutExpired:
                result["child_timed_out"]=True
                os.killpg(CHILD.pid,signal.SIGKILL);CHILD.wait(timeout=3)
            out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
        result["child_exit_code"]=CHILD.returncode
        result["child_wall_seconds"]=time.monotonic()-child_wall
        input_check(e);checked(entry,e["entry"]);result["input_bytes_unchanged_after"]=True
        artifacts=[];total=0
        for name in protocol["artifact_names"]:
            relative=Path(name)
            need(not relative.is_absolute() and ".." not in relative.parts,"relative declared artifact")
            path=work/relative
            if path.exists():
                info=path.lstat()
                need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and not path.is_symlink()
                     and info.st_size<=4<<20,"regular bounded retained artifact")
                data=path.read_bytes();need(len(data)==info.st_size,"complete retained file")
                total+=len(data);need(total<=12582912,"fixed 12MiB collection cap")
                artifacts.append({"path":name,"present":True,"bytes":len(data),"sha256":sha(data)})
            else: artifacts.append({"path":name,"present":False})
        write(control/"LOCAL_ARTIFACT_MANIFEST.json",{"schema":"hepta.local-retained-artifacts.v1",
            "official_provider_manifest":False,"files":artifacts,"total_bytes":total,
            "presence_is_not_scientific_success":True})
        result["declared_artifacts_present"]=sum(x["present"] for x in artifacts)
        result["retained_declared_artifact_bytes"]=total
        result["scientific_status_must_be_read_from_original_RESULT"]=True
        code=0 if CHILD.returncode==0 and not result["child_timed_out"] else 2
    except BaseException as exc:
        result.update(error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
        if CHILD is None:result["launch_error"]=type(exc).__name__
        code=2
    finally:
        signal.alarm(0)
        if CHILD is not None and CHILD.poll() is None:
            try:os.killpg(CHILD.pid,signal.SIGKILL);CHILD.wait(timeout=3)
            except BaseException as exc:result["cleanup_error_type"]=type(exc).__name__
        if CHILD is not None:result["child_exit_code"]=CHILD.returncode
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        self_after=resource.getrusage(resource.RUSAGE_SELF)
        result.update(parent_exit_code=code,parent_CPU_seconds=time.process_time()-CPU_START,
            whole_wrapper_wall_seconds=time.monotonic()-START,
            child_user_CPU_seconds=after.ru_utime-before.ru_utime,
            child_system_CPU_seconds=after.ru_stime-before.ru_stime,
            children_resources_after=usage(after),
            children_resources_before=usage(before),
            parent_resources_at_START=usage(SELF_USAGE_START),
            parent_resources_after=usage(self_after),
            parent_user_CPU_since_START=self_after.ru_utime-SELF_USAGE_START.ru_utime,
            parent_system_CPU_since_START=self_after.ru_stime-SELF_USAGE_START.ru_stime,
            rusage_snapshot_precedes_stream_hashing_and_final_receipt=True,
            envelope_sha256=ENVELOPE_SHA256,
            supervisory_costs_separate_from_scientific_counts=True)
        for name in ("stdout.log","stderr.log"):
            path=control/name
            if path.exists():
                data=path.read_bytes();result[name]={"bytes":len(data),"sha256":sha(data)}
        receipt=write(control/"PROCESS_RECEIPT.json",result)
        print(json.dumps({"stage":"parent_terminal","exit_code":code,
            "scientific_child_launches":result["scientific_child_launches"],
            "child_exit_code":result["child_exit_code"],"receipt":receipt},sort_keys=True),flush=True)
    return code

if __name__=="__main__":raise SystemExit(main())

