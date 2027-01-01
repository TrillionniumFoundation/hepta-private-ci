"""R17 source-only same-PID execution and complete archive; no ordinary inputs."""
import os,sys,time,signal,resource
START=time.monotonic()
ORIGIN=float(os.environ["HCSN_R17_ENTRY_MONOTONIC"])
if not 0<=START-ORIGIN<120:raise RuntimeError("Invalid original entry clock")
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.signal(signal.SIGTERM,signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL,120-(time.monotonic()-ORIGIN))
AS_LIMIT=256<<20
FS_LIMIT=4<<20
resource.setrlimit(resource.RLIMIT_AS,(AS_LIMIT,AS_LIMIT))
resource.setrlimit(resource.RLIMIT_CPU,(75,80))
resource.setrlimit(resource.RLIMIT_FSIZE,(FS_LIMIT,FS_LIMIT))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
ALLOWED=os.sched_getaffinity(0)
CPU=int(os.environ["HCSN_R17_CPU"])
if CPU not in ALLOWED:raise RuntimeError("CPU outside inherited affinity")
os.sched_setaffinity(0,{CPU})
for _key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[_key]="1"
import argparse,hashlib,json,runpy,stat,struct,traceback,zipfile
from contextlib import redirect_stdout,redirect_stderr
from pathlib import Path
from uuid import UUID,uuid4
REQUEST="hcsn-state-clock-transform-r17-20261231-v1"
SCIENCE_COMMIT="a38fbc612f75d3eee608ac9e146e5cc0f2682879"
DIRECTORY="tools/hcsn/state_clock_transform_20261231_r17"
BASE=Path.home()/"work/hcsn-audit-3c210f35677b"
SOURCE_MANIFEST_SHA="bbd1760b343668fc36628feac1d8b3c0923efc941708661bedb8fa83a05c3b37"
SOURCE_PATHS=("tools/hcsn/state_generator_20261230_r5/arithmetic.py",
    DIRECTORY+"/real_transform.py",DIRECTORY+"/qualify.py",
    DIRECTORY+"/JOINT_TRANSFORM_ZH.md",DIRECTORY+"/CORE_PROTOCOL_ZH.md",
    DIRECTORY+"/QUALIFICATION_PROTOCOL_ZH.md")
MODULE_PATHS={"r17_qualified_core":SOURCE_PATHS[1],"r17_qualified_reference":SOURCE_PATHS[0]}
SCIENCE_CHECKS={"actual_resource_and_arithmetic_ABI","six_source_identities",
    "independent_six_special_function_controls","fourteen_domain_rejections",
    "thirty_six_transforms_and_full_records","thirty_six_robin_comparisons",
    "nine_physical_renewal_readouts","forty_five_actual_vectors",
    "fixed_logical_counts","source_postflight","bounded_complete_artifacts",
    "original_sixty_second_scientific_clock"}
WRAPPER_CHECKS={"actual_resources","six_sources_before_entry","same_pid_bootstrap_and_payload",
    "result_and_request_identity","receipt_matches_result","all_twelve_science_gates",
    "complete_fixed_36_9_45_panel","complete_runpy_within_sixty_seconds",
    "zero_forbidden_scientific_calls","entry_exit_matches","actual_loaded_source_paths",
    "wrapper_postflight","complete_archive_readback","all_artifact_budget","whole_program_deadline"}
PART_CAP=3<<20
PARTS=12
RAW_CAP=31<<20
RAW_COUNT_CAP=192
ARCHIVE_CAP=31<<20
ARTIFACT_CAP=32<<20
SCIENCE_FILE_CAP=(3<<20)-8192
SCIENCE_TOTAL_CAP=30<<20
def require(condition,message):
    if not condition:raise RuntimeError(message)
def elapsed():return time.monotonic()-ORIGIN
def deadline():require(elapsed()<120,"Unextended whole-program one-hundred-twenty-second deadline")
def digest(raw):return hashlib.sha256(raw).hexdigest()
def identity(raw):return {"bytes":len(raw),"sha256":digest(raw)}
def strict(raw):
    def pairs(items):
        result={}
        for key,value in items:
            require(key not in result,"Duplicate JSON key");result[key]=value
        return result
    def bad(value):raise ValueError("Nonfinite JSON constant")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def stable_read(path,cap):
    path=Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink(),"Regular absolute file")
    for parent in path.parents:require(not parent.is_symlink(),"No symlink parent")
    before=path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1
        and 0<=before.st_size<=cap,"Bounded single-link file")
    raw=path.read_bytes();after=path.stat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
        (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
        and len(raw)==after.st_size,"Stable complete read")
    deadline()
    return raw
def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def write_exact(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as out:
        require(out.write(raw)==len(raw),"Complete owned write")
        out.flush();os.fsync(out.fileno())
    syncdir(path.parent)
    require(stable_read(path,len(raw))==raw,"Complete written-file readback")
    return {"path":str(path),**identity(raw)}
def atomic(path,obj,cap=256<<10):
    raw=(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    require(len(raw)<=cap,"Wrapper record cap")
    temporary=path.with_name(path.name+".pending")
    require(not temporary.exists(),"Unreconciled pending wrapper write")
    with temporary.open("xb") as out:
        require(out.write(raw)==len(raw),"Complete wrapper write")
        out.flush();os.fsync(out.fileno())
    os.replace(temporary,path);syncdir(path.parent)
    require(stable_read(path,cap)==raw,"Wrapper readback")
    return identity(raw)
def unescape_mount(value):
    for old,new in (("\\040"," "),("\\011","\t"),("\\012","\n"),("\\134","\\")):
        value=value.replace(old,new)
    return value
def mount_record(path,persistent):
    candidates=[]
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        front,back=line.split(" - ",1);mount=Path(unescape_mount(front.split()[4]))
        if path==mount or mount in path.parents:
            candidates.append((len(str(mount)),str(mount),back.split()[0],line))
    require(candidates,"Observed output mount")
    longest=max(row[0] for row in candidates)
    selected=[row for row in candidates if row[0]==longest]
    require(len(selected)==1,"Unambiguous longest output mount")
    _,mount,filesystem,line=selected[0]
    if persistent:
        require(filesystem not in {"tmpfs","ramfs","devtmpfs","hugetlbfs","overlay"},
                "Persistent non-RAM ROG mount")
    fs=os.statvfs(path);available=fs.f_bavail*fs.f_frsize
    require(available>=128<<20,"128 MiB writable capacity before entry")
    return {"mountpoint":mount,"filesystem":filesystem,"mountinfo_line":line,
            "available_bytes":available,"persistence_claimed":persistent}
def cgroup_record(require_rog):
    rows=[line.split(":",2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
          if line.startswith("0::")]
    if not rows:
        require(not require_rog,"ROG unified cgroup required")
        return {"scope":"No aggregate cgroup asserted for Colab"}
    require(len(rows)==1,"Single unified cgroup path")
    path=Path("/sys/fs/cgroup")/rows[0].lstrip("/")
    try:
        memory=(path/"memory.max").read_text().strip()
        cpu=(path/"cpu.max").read_text().strip()
    except OSError as error:
        if require_rog:raise
        return {"path":str(path),"aggregate_required":False,"observation_error":repr(error)}
    if require_rog:
        require(memory.isdigit() and int(memory)==384<<20,"H MemoryMax 384 MiB")
        quota,period=cpu.split()
        require(quota.isdigit() and period.isdigit() and int(quota)==int(period)>0,"H one CPU quota")
    return {"path":str(path),"memory_max":memory,"cpu_max":cpu,"aggregate_required":require_rog}
def resources(provider):
    mask=sorted(int(s) for s in signal.pthread_sigmask(signal.SIG_BLOCK,set()))
    r={"affinity":sorted(os.sched_getaffinity(0)),
       "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
       "CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
       "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
       "CORE":list(resource.getrlimit(resource.RLIMIT_CORE)),
       "blocked_signals":mask,"alarm":list(signal.getitimer(signal.ITIMER_REAL)),
       "alarm_handler_default":signal.getsignal(signal.SIGALRM)==signal.SIG_DFL,
       "term_handler_default":signal.getsignal(signal.SIGTERM)==signal.SIG_DFL,
       "python_isolated":sys.flags.isolated,"python_no_bytecode":sys.dont_write_bytecode,
       "cgroup":cgroup_record(provider=="rog")}
    require(r["affinity"]==[CPU] and r["AS"]==[AS_LIMIT,AS_LIMIT]
        and r["CPU"]==[75,80] and r["FSIZE"]==[FS_LIMIT,FS_LIMIT]
        and r["CORE"]==[0,0] and r["python_isolated"]==1
        and r["python_no_bytecode"] and not sys.flags.optimize,"Actual fixed resources")
    require(int(signal.SIGALRM) not in mask and int(signal.SIGTERM) not in mask
        and r["alarm_handler_default"] and r["term_handler_default"]
        and 0<r["alarm"][0]<=120 and r["alarm"][1]==0,"Unblocked default one-shot termination")
    if provider=="rog":require(CPU==0,"Declared ROG CPU0")
    deadline()
    return r

def proc_start_ticks():
    tail=Path("/proc/self/stat").read_text().rsplit(")",1)[1].split()
    return int(tail[19])
def provider_evidence(args,parent):
    require(not os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
        and not os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION"),"No ordinary/private inputs in public source-only task")
    if args.provider=="rog":
        require(parent==BASE and BASE.resolve(strict=True)==BASE,"Canonical persistent ROG parent")
    else:
        require(args.provider=="colab" and str(parent).startswith("/content/"),
            "Formal public Colab working directory")
    payload_path=Path(args.payload_path).resolve(strict=True)
    payload=stable_read(payload_path,262144)
    bootstrap_path=Path(args.bootstrap_receipt).resolve(strict=True)
    require(bootstrap_path==Path(args.artifacts).resolve(strict=True)/"R17_BOOTSTRAP_RECEIPT.json",
        "Bootstrap receipt is the same declared returned artifact")
    bootstrap_raw=stable_read(bootstrap_path,128<<10);boot=strict(bootstrap_raw)
    require(boot["schema"]=="hepta.hcsn.r17.same-pid-bootstrap.v1"
        and boot["request_id"]==REQUEST and boot["provider"]==args.provider
        and boot["status"]=="exec_intent_persisted"
        and boot["pid"]==os.getpid() and boot["proc_start_ticks"]==proc_start_ticks()
        and boot["entry_monotonic"]==ORIGIN and boot["child_processes_started"]==0
        and boot["ordinary_input_count"]==0 and boot["new_numeric_calls"]==0
        and boot["writes_attempted"]==boot["writes_completed"]==10,
        "Same process, original clock, complete source-only bootstrap")
    require(boot["payload"]["bytes"]==len(payload)
        and boot["payload"]["sha256"]==digest(payload)
        and boot["runner_manifest_sha256"]==args.runner_manifest_sha,
        "Actual payload and frozen wrapper binding")
    return {"provider":args.provider,"ordinary_input_count":0,
        "payload":identity(payload),"bootstrap_receipt":identity(bootstrap_raw),
        "bootstrap_execution_id":boot["bootstrap_execution_id"],"same_pid":True,
        "same_start_ticks":True,"bootstrap_preparation_seconds":boot["preparation_seconds"],
        "bootstrap_materialization_seconds":boot["materialization_seconds"],
        "external_plan_and_terminal_still_required":True,
        "private_attestations_claimed":False},payload,bootstrap_raw

def bundle(repo,runner_root,manifest_pin,record):
    record.update(status="started",files=[])
    raw=stable_read(repo/DIRECTORY/"SOURCE_MANIFEST.json",65536)
    require(digest(raw)==SOURCE_MANIFEST_SHA,"Frozen six-file science manifest")
    manifest=strict(raw)
    require(manifest["schema"]=="hepta.hcsn.r17.science-sources.v1"
        and manifest["request_id"]==REQUEST and len(manifest["files"])==6
        and {r["path"] for r in manifest["files"]}==set(SOURCE_PATHS),"Exact science/proof namespace")
    sources={DIRECTORY+"/SOURCE_MANIFEST.json":raw}
    for row in manifest["files"]:
        rel=Path(row["path"])
        require(not rel.is_absolute() and ".." not in rel.parts
            and (repo/rel).resolve(strict=True).is_relative_to(repo),"Confined source")
        body=stable_read(repo/rel,1<<20);actual={"path":row["path"],**identity(body)}
        record["files"].append(actual);require(actual==row,"Frozen source bytes")
        sources[row["path"]]=body
    mr=stable_read(runner_root/"RUNNER_MANIFEST.json",65536)
    require(len(manifest_pin)==64 and digest(mr)==manifest_pin,"Externally pinned runner manifest")
    rm=strict(mr)
    require(rm["schema"]=="hepta.hcsn.r17.runner-manifest.v1" and rm["request_id"]==REQUEST
        and rm["science_commit"]==SCIENCE_COMMIT
        and rm["source_manifest_sha256"]==SOURCE_MANIFEST_SHA,"Runner/source binding")
    runner=stable_read(Path(__file__).resolve(),1<<20)
    contract=stable_read(runner_root/"RESOURCE_CONTRACT_ZH.md",1<<20)
    require(rm["runner"]=={"path":"run_isolated.py",**identity(runner)}
        and rm["resource_contract"]=={"path":"RESOURCE_CONTRACT_ZH.md",**identity(contract)},
        "Bound wrapper and resource contract")
    record.update(status="completed",source_manifest=identity(raw),
        runner_manifest=identity(mr),runner=identity(runner))
    return sources,{"run_isolated.py":runner,"RESOURCE_CONTRACT_ZH.md":contract,"RUNNER_MANIFEST.json":mr}

def initialize_artifacts(path):
    path=Path(path).resolve()
    require(path.is_dir() and not path.is_symlink(),"Actual artifact directory")
    names=["R17_ARTIFACT_%02d.zip"%i for i in range(PARTS)]+["R17_RECEIPT.json"]
    require(all(not (path/name).exists() for name in names),"Existing identity: recover, never replay")
    for i in range(PARTS):
        with zipfile.ZipFile(path/("R17_ARTIFACT_%02d.zip"%i),"x",
                             compression=zipfile.ZIP_STORED,allowZip64=False):pass
    return path

def artifact_inventory(artifacts):
    names=["R17_ARTIFACT_%02d.zip"%i for i in range(PARTS)]
    names+=["R17_RECEIPT.json","R17_BOOTSTRAP_RECEIPT.json"]
    rows=[]
    for name in names:
        raw=stable_read(artifacts/name,PART_CAP if name.endswith(".zip") else 256<<10)
        rows.append({"name":name,**identity(raw)})
    require(sum(r["bytes"] for r in rows)<ARTIFACT_CAP,"All fourteen artifacts strictly below32MiB")
    return rows
def archive(root,artifacts,record):
    record.update(status="started",members=[],parts=[])
    paths=[];total=0
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(),"No archive symlink")
        if path.is_dir() or (artifacts.is_relative_to(root) and path.is_relative_to(artifacts)):continue
        raw=stable_read(path,FS_LIMIT)
        require(len(raw)<=SCIENCE_FILE_CAP,"Unsplit raw member must fit bounded ZIP")
        total+=len(raw)
        require(total<=RAW_CAP and len(paths)<RAW_COUNT_CAP,"Complete raw archive budget")
        paths.append((path,path.relative_to(root).as_posix(),identity(raw)))
    part=0;opened=None
    try:
        for path,name,pin in paths:
            cost=pin["bytes"]+2*len(name.encode())+128
            require(cost+22<=PART_CAP,"Whole member must fit one archive")
            while True:
                require(part<PARTS,"Fixed twelve archive parts")
                dest=artifacts/("R17_ARTIFACT_%02d.zip"%part)
                if opened is None:
                    opened=zipfile.ZipFile(dest,"a",compression=zipfile.ZIP_STORED,allowZip64=False)
                opened.fp.flush()
                directory_bytes=22+sum(46+len(i.filename.encode())+len(i.extra)+len(i.comment)
                                       for i in opened.filelist)
                if opened.fp.tell()+directory_bytes+cost<=PART_CAP:break
                opened.close();opened=None;part+=1
            raw=stable_read(path,SCIENCE_FILE_CAP)
            require(identity(raw)==pin,"Unchanged member during archive")
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
            record["members"].append({"part":part,"name":name,**pin,"status":"writing"})
            opened.writestr(info,raw)
            record["members"][-1]["status"]="written";deadline()
    finally:
        if opened is not None:opened.close()
    for i in range(PARTS):
        path=artifacts/("R17_ARTIFACT_%02d.zip"%i)
        fd=os.open(path,os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
        raw=stable_read(path,PART_CAP)
        row={"name":path.name,**identity(raw),"status":"readback_started"}
        record["parts"].append(row)
        expected=[r for r in record["members"] if r["part"]==i]
        with zipfile.ZipFile(path,"r") as z:
            require(z.namelist()==[r["name"] for r in expected],"Exact ZIP member namespace")
            for member in expected:
                with z.open(member["name"],"r") as stream:
                    h,size=hashlib.sha256(),0
                    for chunk in iter(lambda:stream.read(65536),b""):
                        size+=len(chunk);h.update(chunk)
                require(size==member["bytes"] and h.hexdigest()==member["sha256"],
                        "Every archived byte read back")
                member["status"]="verified";deadline()
        row["status"]="verified"
    require(sum(r["bytes"] for r in record["parts"])<=ARCHIVE_CAP,"Archives total at most31MiB")
    record.update(status="completed",raw_bytes=total,all_members_verified=True,
                  compression="ZIP_STORED",ordinary_inputs=0)

def inspect_science(root,status):
    science=root/"science"
    raw=stable_read(science/"RESULTS.json",SCIENCE_FILE_CAP);result=strict(raw)
    receipt=strict(stable_read(science/"EXECUTION_RECEIPT.json",65536))
    uid=UUID(result["execution_id"]);gates=status["gates"]
    status["scientific_result"]={**identity(raw),"execution_id":result["execution_id"],
        "status":result["status"],"accepted":result["accepted"],
        "qualified_operator_vectors":result["qualified_operator_vectors"]}
    status["scientific_receipt"]=receipt
    gates["result_and_request_identity"]=(
        uid.version==4 and str(uid)==result["execution_id"] and result["request_id"]==REQUEST
        and result["schema"]=="hepta.hcsn.r17.real-axis-qualification.v1"
        and result["provider"]==status["provider"]
        and result["source_before"]==result["source_after"]
        and result["source_before"]["manifest"]["sha256"]==SOURCE_MANIFEST_SHA)
    gates["receipt_matches_result"]=(
        receipt["schema"]=="hepta.hcsn.r17.scientific-execution-receipt.v1"
        and receipt["request_id"]==REQUEST and receipt["execution_id"]==result["execution_id"]
        and receipt["pid"]==os.getpid() and receipt["provider"]==status["provider"]
        and receipt["result"]=={"name":"RESULTS.json",**identity(raw)}
        and receipt["accepted_by_scientific_driver"] is result["accepted"]
        and receipt["qualified_operator_vectors"]==result["qualified_operator_vectors"])
    gates["all_twelve_science_gates"]=(
        result["status"]=="accepted" and result["accepted"] is True and not result["failures"]
        and set(result["checks"])==SCIENCE_CHECKS
        and all(v is True for v in result["checks"].values()))
    complete=list(result.get("transforms",[]))+list(result.get("renewals",[]))
    artifacts=[];vector_bytes=0
    for row in complete:
        pair={}
        for kind in ("artifact","vector"):
            pin=row[kind];require(Path(pin["name"]).name==pin["name"],"Flat numeric/vector member")
            body=stable_read(science/pin["name"],SCIENCE_FILE_CAP)
            require(pin=={"name":pin["name"],**identity(body)},"Full numeric/vector identity")
            artifacts.append(pin);pair[kind]=body
        stored=strict(pair["artifact"]);vector=pair["vector"]
        require(stored["status"]=="completed" and stored["local_checks_accepted"] is True
            and stored["encoding"]["status"]=="completed" and stored["encoding"]["accepted"] is True
            and len(stored["encoding"]["components"])==6 and len(vector)==48
            and vector.hex()==stored["encoding"]["actual_bytes_hex"]
            and all(r["accepted"] is True for r in stored["encoding"]["components"]),
            "Complete actual vector and all saved component gates")
        vector_bytes+=len(vector)
    status["scientific_artifacts_verified"]=artifacts
    gates["complete_fixed_36_9_45_panel"]=(
        len(result.get("transforms",[]))==36 and len(result.get("renewals",[]))==9
        and len(complete)==45 and vector_bytes==2160
        and len(result.get("final_vector_readbacks",[]))==45
        and result["qualified_operator_vectors"]==45
        and len(result["negative_controls"])==14
        and all(r["accepted"] is True for r in result["negative_controls"])
        and all(result["logical_count_identities"].values())
        and result["budget"]["counts"]["encoded_vectors"]==45
        and result["budget"]["counts"]["encoded_components"]==270)
    gates["complete_runpy_within_sixty_seconds"]=(
        0<=status["entry_finished_seconds"]-status["entry_started_seconds"]<=60
        and 0<=receipt["elapsed_through_final_result_write"]<=60
        and result["elapsed_before_final_result_write"]<=60)
    gates["zero_forbidden_scientific_calls"]=(all(result[k]==0 for k in (
        "new_ODE_solves","new_stochastic_paths","BP_calls","gradient_descent_steps",
        "new_parameter_fields","child_processes_started_by_qualification"))
        and result["runtime_adopted"] is False)
    gates["entry_exit_matches"]=status["entry_exit_code"]==(0 if result["accepted"] else 2)
    status["scientific_io_scope"]="Read saved complete numeric/vector bytes and flags; no transform, ODE or interval recomputation."
    files=[]
    for path in science.iterdir():
        require(path.is_file() and not path.is_symlink(),"Flat scientific output")
        body=stable_read(path,SCIENCE_FILE_CAP);files.append({"name":path.name,**identity(body)})
    require(len(files)<=157 and sum(r["bytes"] for r in files)<=SCIENCE_TOTAL_CAP,
            "Original scientific output budget")
    status["scientific_complete_file_inventory"]=files
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True)
    parser.add_argument("--work-parent",required=True)
    parser.add_argument("--artifacts",required=True)
    parser.add_argument("--provider",choices=("rog","colab"),required=True)
    parser.add_argument("--runner-manifest-sha",required=True)
    parser.add_argument("--payload-path",required=True)
    parser.add_argument("--bootstrap-receipt",required=True)
    args=parser.parse_args()
    repo=Path(args.source_root).resolve(strict=True)
    parent=Path(args.work_parent).resolve(strict=True)
    runner_root=Path(__file__).resolve().parent
    root=parent/REQUEST
    owned=False;source_bytes=runner_bytes=None;artifacts=None
    status={"schema":"hepta.hcsn.r17.single-process-wrapper.v1",
        "request_id":REQUEST,"wrapper_execution_id":str(uuid4()),"provider":args.provider,
        "science_commit":SCIENCE_COMMIT,"status":"started","acceptance":False,
        "entry_attempted":False,"entry_returned":False,"single_process_runpy":True,
        "child_processes_started":0,"ordinary_input_count":0,
        "quiescence_requires_external_terminal":True,"source":{},"writes":[],
        "gates":{},"failures":[],"postflight_failures":[],"timings":{},
        "runtime":{"python":sys.version,"sys_platform":sys.platform,
            "uname":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
            "pid":os.getpid(),"ppid":os.getppid(),"proc_start_ticks":proc_start_ticks()},
        "persistence_scope":"Fsynced prefixes and original files; default-signal/OS kill can lose the unwritten RAM suffix. No child is spawned."}
    try:
        require(parent.is_dir() and not parent.is_symlink(),"Existing canonical parent")
        status["storage"]=mount_record(parent,args.provider=="rog")
        root.mkdir(mode=0o700,exist_ok=False);owned=True
        atomic(root/"OWNED_REQUEST.json",status)
        status["resources"]=resources(args.provider);status["gates"]["actual_resources"]=True
        atomic(root/"RESOURCE_LIMITS.json",status["resources"])
        artifacts=initialize_artifacts(Path(args.artifacts).resolve(strict=True))
        atomic(artifacts/"R17_RECEIPT.json",{"request_id":REQUEST,
            "wrapper_execution_id":status["wrapper_execution_id"],"status":"started",
            "acceptance":False,"entry_attempted":False})
        evidence,payload,bootstrap=provider_evidence(args,parent)
        status["provider_evidence"]=evidence
        status["gates"]["same_pid_bootstrap_and_payload"]=True
        write_exact(root/"ORIGINAL_PAYLOAD.py",payload)
        write_exact(root/"BOOTSTRAP_BEFORE_EXEC.json",bootstrap)
        copy_started=elapsed()
        source_bytes,runner_bytes=bundle(repo,runner_root,args.runner_manifest_sha,status["source"])
        for folder in ("sources","runner"):(root/folder).mkdir(mode=0o700)
        for folder,entries in (("sources",source_bytes),("runner",runner_bytes)):
            for name,raw in entries.items():
                row={"path":folder+"/"+name,"status":"started"};status["writes"].append(row)
                atomic(root/"WRAPPER_PROGRESS.json",status)
                row.update(write_exact(root/folder/name,raw));row["status"]="completed"
        status["timings"]["wrapper_source_verification_and_copy_seconds"]=elapsed()-copy_started
        require(not any(n=="numpy" or n.startswith("r17_qualified_") for n in sys.modules),
                "No scientific module import before entry")
        status["gates"]["six_sources_before_entry"]=True
        status["elapsed_before_entry_seconds"]=elapsed()
        atomic(root/"WRAPPER_BEFORE_ENTRY.json",status)
        qualifier=root/"sources"/DIRECTORY/"qualify.py"
        status["entry_attempted"]=True
        atomic(root/"WRAPPER_ENTRY_STARTED.json",status)
        saved_argv=sys.argv[:]
        sys.argv=[str(qualifier),"--output",str(root/"science"),"--provider",args.provider]
        status["entry_started_seconds"]=elapsed()
        try:
            with (root/"STDOUT.log").open("x") as out,(root/"STDERR.log").open("x") as err:
                with redirect_stdout(out),redirect_stderr(err):
                    try:
                        runpy.run_path(str(qualifier),run_name="__main__")
                        status["entry_exit_code"]=0
                    except SystemExit as ending:
                        status["entry_exit_code"]=ending.code if type(ending.code) is int else 3
                    finally:
                        out.flush();err.flush()
                        os.fsync(out.fileno());os.fsync(err.fileno())
            status["entry_returned"]=True
        finally:
            sys.argv=saved_argv;status["entry_finished_seconds"]=elapsed()
        status["timings"]["complete_runpy_and_stdio_seconds"]=(
            status["entry_finished_seconds"]-status["entry_started_seconds"])
        review_started=elapsed()
        inspect_science(root,status)
        status["timings"]["saved_result_review_seconds"]=elapsed()-review_started
        status["status"]="computed"
    except BaseException as error:
        status["status"]="failed"
        status["failures"].append({"phase":"execution_or_saved_review","type":type(error).__name__,
            "message":str(error),"traceback":traceback.format_exc()})
    finally:
        if owned:
            post_started=elapsed();status["postflight"]={"sources":[]}
            for label,folder,entries in (
                ("original_science",repo,source_bytes),("copied_science",root/"sources",source_bytes),
                ("original_runner",runner_root,runner_bytes),("copied_runner",root/"runner",runner_bytes)):
                if entries is None:
                    status["postflight_failures"].append({"kind":label,"error":"preflight incomplete"})
                    continue
                for name,expected in entries.items():
                    row={"kind":label,"path":name,"status":"started"}
                    status["postflight"]["sources"].append(row)
                    try:
                        actual=stable_read(folder/name,len(expected));row.update(identity(actual))
                        require(actual==expected,"Original/copied source unchanged");row["status"]="completed"
                    except BaseException as error:
                        row.update(status="failed",error=repr(error))
                        status["postflight_failures"].append(dict(row))
            status["scientific_modules_after"]={}
            for name,relative in MODULE_PATHS.items():
                module=sys.modules.get(name)
                actual=None if module is None else str(Path(module.__file__).resolve())
                expected=str((root/"sources"/relative).resolve())
                status["scientific_modules_after"][name]={
                    "imported":module is not None,"actual_path":actual,"expected_path":expected}
            status["gates"]["actual_loaded_source_paths"]=(
                status["entry_attempted"] and all(r["imported"] and r["actual_path"]==r["expected_path"]
                    for r in status["scientific_modules_after"].values()) and "numpy" not in sys.modules)
            try:
                status["postflight"]["resources"]=resources(args.provider)
                require(status["postflight"]["resources"]["affinity"]==status["resources"]["affinity"],
                        "Affinity unchanged")
                require(proc_start_ticks()==status["runtime"]["proc_start_ticks"],"Original process identity")
                current_payload=stable_read(Path(args.payload_path).resolve(strict=True),262144)
                require(identity(current_payload)==status["provider_evidence"]["payload"],"Payload unchanged")
                current_bootstrap=stable_read(Path(args.bootstrap_receipt).resolve(strict=True),128<<10)
                require(identity(current_bootstrap)==status["provider_evidence"]["bootstrap_receipt"],
                        "Original bootstrap receipt unchanged")
                require(stable_read(root/"BOOTSTRAP_BEFORE_EXEC.json",128<<10)==current_bootstrap,
                        "Archived pre-exec receipt equals the returned original receipt")
            except BaseException as error:
                status["postflight_failures"].append({"kind":"resources_or_payload","error":repr(error)})
            status["gates"]["wrapper_postflight"]=not status["postflight_failures"]
            status["timings"]["postflight_seconds"]=elapsed()-post_started
            status["elapsed_before_archive_seconds"]=elapsed()
            try:atomic(root/"WRAPPER_PRE_ARCHIVE.json",status)
            except BaseException as error:
                status["failures"].append({"phase":"pre_archive_checkpoint","error":repr(error)})
            status["archive"]={"status":"pending"};archive_started=elapsed()
            try:
                require(artifacts is not None,"Artifact slots were not created")
                archive(root,artifacts,status["archive"])
                status["gates"]["complete_archive_readback"]=True
            except BaseException as error:
                status["archive"].update(status="failed",error=repr(error))
                status["gates"]["complete_archive_readback"]=False
                status["failures"].append({"phase":"archive","error":repr(error)})
            status["timings"]["archive_and_all_member_readback_seconds"]=elapsed()-archive_started
            try:
                sizes=artifact_inventory(artifacts)
                require(sum(r["bytes"] for r in status["archive"]["parts"])+(384<<10)<ARTIFACT_CAP,
                        "Fixed room for two bounded receipts")
                status["gates"]["all_artifact_budget"]=True
                status["artifact_inventory_before_final_receipt"]=sizes
            except BaseException as error:
                status["gates"]["all_artifact_budget"]=False
                status["failures"].append({"phase":"all_artifact_budget","error":repr(error)})
            for key in WRAPPER_CHECKS:status["gates"].setdefault(key,False)
            status["elapsed_before_final_write_seconds"]=elapsed()
            status["gates"]["whole_program_deadline"]=elapsed()<120
            status["acceptance"]=(status["status"]=="computed" and status["entry_returned"]
                and not status["failures"] and not status["postflight_failures"]
                and set(status["gates"])==WRAPPER_CHECKS and all(status["gates"].values()))
            status["status"]="completed" if status["acceptance"] else "failed"
            usage=resource.getrusage(resource.RUSAGE_SELF)
            status["usage"]={"user_seconds":usage.ru_utime,"system_seconds":usage.ru_stime,
                "max_rss_bytes":usage.ru_maxrss*1024}
            status["external_authoritative_terminal_and_collection_still_required"]=True
            final_identity=None
            try:
                atomic(root/"WRAPPER_STATUS.json",status)
                require(artifacts is not None,"Final artifact destination exists")
                final_identity=atomic(artifacts/"R17_RECEIPT.json",status)
                after=artifact_inventory(artifacts)
                require(sum(r["bytes"] for r in after)<ARTIFACT_CAP,"Final actual artifact total")
                deadline()
            except BaseException as error:
                status["acceptance"]=False;status["status"]="failed"
                status["failures"].append({"phase":"final_receipt_or_total","error":repr(error)})
                try:
                    if artifacts is not None:final_identity=atomic(artifacts/"R17_RECEIPT.json",status)
                except BaseException as nested:
                    status["final_failure_record_error"]=repr(nested)
        else:final_identity=None
        print(json.dumps({"schema":"hepta.hcsn.r17.post-zip-collection.v1","request_id":REQUEST,
            "wrapper_execution_id":status["wrapper_execution_id"],
            "provider":args.provider,"status":status["status"],"acceptance":status["acceptance"],
            "elapsed_seconds_after_final_receipt":elapsed(),"receipt_identity":final_identity,
            "child_processes_started":0,"pid":os.getpid(),"entry_returned":status["entry_returned"],
            "stdout_not_in_ZIP":True,"external_terminal_and_collect_still_required":True},
            sort_keys=True),flush=True)
    deadline()
    return 0 if status["acceptance"] else 2
if __name__=="__main__":raise SystemExit(main())
