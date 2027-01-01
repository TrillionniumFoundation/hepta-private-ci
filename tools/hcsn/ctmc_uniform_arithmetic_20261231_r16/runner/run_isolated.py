"""R16 single-process qualification; immutable complete input stays ordinary."""
import os,sys,time,signal,resource
START=time.monotonic()
ORIGIN=float(os.environ.get("HCSN_R16_ENTRY_MONOTONIC",repr(START)))
if not 0<=START-ORIGIN<60:raise RuntimeError("Invalid original entry clock")
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.signal(signal.SIGTERM,signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL,60-(time.monotonic()-ORIGIN))
AS_LIMIT=192<<20
FS_LIMIT=4<<20
resource.setrlimit(resource.RLIMIT_AS,(AS_LIMIT,AS_LIMIT))
resource.setrlimit(resource.RLIMIT_CPU,(45,50))
resource.setrlimit(resource.RLIMIT_FSIZE,(FS_LIMIT,FS_LIMIT))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
ALLOWED=os.sched_getaffinity(0)
CPU=int(os.environ.get("HCSN_R16_CPU",str(min(ALLOWED))))
if CPU not in ALLOWED:raise RuntimeError("CPU outside inherited affinity")
os.sched_setaffinity(0,{CPU})
for _key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[_key]="1"
import argparse,hashlib,json,runpy,stat,traceback,zipfile
from contextlib import redirect_stdout,redirect_stderr
from pathlib import Path
from uuid import UUID,uuid4
REQUEST="hcsn-ctmc-uniform-arithmetic-r16-20261231-v1"
SCIENCE_COMMIT="e793d03d54cda792fd7f1e3da968bb2ba7a1db3f"
DIRECTORY="tools/hcsn/ctmc_uniform_arithmetic_20261231_r16"
BASE=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b")
INPUT_BYTES=3738658
INPUT_SHA="961301cf881eb132a0588cf6a1481eac84b77ac68d96ffa0db95facf498e4221"
INPUT_UUID="40b82263-4eaa-448c-95f6-bc57149694c1"
INPUT_NAME="R10_RESULTS.json"
INPUT_GIT_COMMIT="44bd56b4254a079c9e5274866e53c2ae9612b92d"
INPUT_GIT_PATH="tools/hcsn/ctmc_local_time_bound_20261231_r10/results_v1/raw/science/RESULTS.json"
INPUT_GIT_BLOB="a1eee87564e51c84a878401ab5d101f66e78d193"
SOURCE_MANIFEST_SHA="d393776a3b3eb8752e92d2d41a5227745992ba3cbc03893a772c85ae99179ee4"
SOURCE_PATHS=("tools/hcsn/state_generator_20261230_r5/arithmetic.py",
    "tools/hcsn/state_generator_20261230_r5/model.py",
    DIRECTORY+"/uniform_bounds.py",DIRECTORY+"/poisson_any.py",DIRECTORY+"/qualify.py",
    DIRECTORY+"/UNIFORM_NUMERICS_ZH.md",DIRECTORY+"/PROTOCOL_ZH.md")
MODULE_PATHS={
    "tools.hcsn.state_generator_20261230_r5.arithmetic":SOURCE_PATHS[0],
    "tools.hcsn.ctmc_uniform_arithmetic_20261231_r16.uniform_bounds":SOURCE_PATHS[2],
    "tools.hcsn.ctmc_uniform_arithmetic_20261231_r16.poisson_any":SOURCE_PATHS[3]}
SCIENCE_CHECKS={"python_arithmetic_environment","fixed_sources_and_input",
    "both_uniform_numeric_and_tail_bounds","eight_domain_controls",
    "six_active_time_sets","twelve_coefficient_tables",
    "six_channels_768_original_cells_composed","exact_completed_counts",
    "source_postflight","input_postflight","bounded_output_prefix","scientific_thirty_seconds"}
WRAPPER_CHECKS={"actual_resources","full_inputs_and_sources_before_entry",
    "result_and_request_identity","receipt_matches_result","all_twelve_science_gates",
    "complete_fixed_table_and_cell_panel","complete_runpy_within_thirty_seconds",
    "zero_new_model_calls","entry_exit_matches","actual_loaded_source_paths",
    "wrapper_postflight","complete_archive_readback","whole_program_deadline"}
PART_CAP=3<<20
PARTS=12
RAW_CAP=31<<20
ARCHIVE_CAP=31<<20
SCIENCE_FILE_CAP=(3<<20)-8192
SCIENCE_TOTAL_CAP=30<<20
def require(condition,message):
    if not condition:raise RuntimeError(message)
def elapsed():return time.monotonic()-ORIGIN
def deadline():require(elapsed()<60,"Unextended whole-program sixty-second deadline")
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
        require(memory.isdigit() and int(memory)==256<<20,"H MemoryMax 256 MiB")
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
       "cgroup":cgroup_record(provider=="hepta-runtime-rog-cpu")}
    require(r["affinity"]==[CPU] and r["AS"]==[AS_LIMIT,AS_LIMIT]
        and r["CPU"]==[45,50] and r["FSIZE"]==[FS_LIMIT,FS_LIMIT]
        and r["CORE"]==[0,0] and r["python_isolated"]==1
        and r["python_no_bytecode"] and not sys.flags.optimize,"Actual fixed resources")
    require(int(signal.SIGALRM) not in mask and int(signal.SIGTERM) not in mask
        and r["alarm_handler_default"] and r["term_handler_default"]
        and 0<r["alarm"][0]<=60 and r["alarm"][1]==0,"Unblocked default one-shot termination")
    if provider=="hepta-runtime-rog-cpu":require(CPU==0,"Declared ROG CPU0")
    deadline()
    return r
def formal_provider(args,input_path,parent):
    if args.provider=="hepta-runtime-rog-cpu":
        require(parent==BASE and BASE.resolve(strict=True)==BASE,"Canonical persistent ROG parent")
        return {"provider":args.provider,"cloud_attestation_claimed":False},{}
    require(args.provider=="hepta-runtime-colab-private-cpu600","Registered provider")
    require(str(parent).startswith("/content/"),"Formal Colab work root")
    input_root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve(strict=True)
    require(input_path.parent==input_root and input_path.name==INPUT_NAME,"Single ordinary authenticated input")
    att_path=Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).resolve(strict=True)
    process_path=att_path.with_name("hepta-process-resources.json")
    att_raw=stable_read(att_path,65536);process_raw=stable_read(process_path,65536)
    att,process=strict(att_raw),strict(process_raw)
    require(att["schema"]=="hepta-colab-private-input-attestation-cpu600-v1"
        and att["router_binding"]["task_id"]==REQUEST
        and att["all_file_bytes_verified_before_child"] is True
        and att["total_bytes"]==INPUT_BYTES,"Formal complete input attestation")
    require(len(att["files"])==1,"One original input, not a split/compressed surrogate")
    observed={r["name"]:{"bytes":r["bytes"],"sha256":r["sha256"]} for r in att["files"]}
    require(observed=={INPUT_NAME:{"bytes":INPUT_BYTES,"sha256":INPUT_SHA}},"Authenticated exact inventory")
    require(args.payload_path is not None,"Actual formal plain-source payload required")
    payload=stable_read(Path(args.payload_path).resolve(strict=True),262144)
    require(process["schema"]=="hepta-colab-private-process-resource-cpu600-v1"
        and process["code_sha256"]==digest(payload)
        and process["identity"]=={key:att[key] for key in
            ("job_id","payload_sha256","endpoint","kernel_id","session_id")}
        and process["actual_rlimits"]["FSIZE"]==[FS_LIMIT,FS_LIMIT],"Formal payload/input/resource identity")
    return {"provider":args.provider,"input_attestation":identity(att_raw),
        "process_attestation":identity(process_raw),"payload":identity(payload),
        "formal_job_id":att["job_id"],"router_binding":att["router_binding"],
        "persistence_claimed":False,"collection_still_required":True},{
        "PLATFORM_INPUT_ATTESTATION.json":att_raw,
        "PLATFORM_PROCESS_ATTESTATION.json":process_raw}
def bundle(repo,runner_root,manifest_pin,record):
    record.update(status="started",files=[])
    raw=stable_read(repo/DIRECTORY/"SOURCE_MANIFEST.json",65536)
    require(digest(raw)==SOURCE_MANIFEST_SHA,"Frozen seven-file manifest")
    manifest=strict(raw)
    require(manifest["schema"]=="hepta.hcsn.r16.source-manifest.v1"
        and manifest["request_id"]==REQUEST and len(manifest["files"])==7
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
    require(rm["schema"]=="hepta.hcsn.r16.runner-manifest.v1" and rm["request_id"]==REQUEST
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
    names=["R16_ARTIFACT_%02d.zip"%i for i in range(PARTS)]+["R16_RECEIPT.json"]
    require(all(not (path/name).exists() for name in names),"Existing identity: recover, never replay")
    for i in range(PARTS):
        with zipfile.ZipFile(path/("R16_ARTIFACT_%02d.zip"%i),"x",
                             compression=zipfile.ZIP_STORED,allowZip64=False):pass
    return path
def archive(root,artifacts,copied_input,record):
    record.update(status="started",members=[],parts=[])
    paths=[];total=0
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(),"No archive symlink")
        if path.is_dir() or path==copied_input or (artifacts.is_relative_to(root) and path.is_relative_to(artifacts)):continue
        raw=stable_read(path,FS_LIMIT)
        require(len(raw)<=SCIENCE_FILE_CAP,"Unsplit raw member must fit bounded ZIP")
        total+=len(raw)
        require(total<=RAW_CAP and len(paths)<160,"Complete raw archive budget")
        paths.append((path,path.relative_to(root).as_posix(),identity(raw)))
    record["excluded_input"]={"path":str(copied_input),
        "reason":"Complete immutable input referenced, not re-archived",
        "bytes":INPUT_BYTES,"sha256":INPUT_SHA,"git_commit":INPUT_GIT_COMMIT,
        "git_path":INPUT_GIT_PATH,"git_blob":INPUT_GIT_BLOB}
    part=0;opened=None
    try:
        for path,name,pin in paths:
            cost=pin["bytes"]+2*len(name.encode())+128
            require(cost+22<=PART_CAP,"Whole member must fit one archive")
            while True:
                require(part<PARTS,"Fixed twelve archive parts")
                dest=artifacts/("R16_ARTIFACT_%02d.zip"%part)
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
        path=artifacts/("R16_ARTIFACT_%02d.zip"%i)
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
                  compression="ZIP_STORED",input_reincluded=False)
def inspect_science(root,status):
    science=root/"science"
    raw=stable_read(science/"RESULTS.json",SCIENCE_FILE_CAP)
    result=strict(raw);receipt=strict(stable_read(science/"EXECUTION_RECEIPT.json",65536))
    uid=UUID(result["execution_id"])
    status["scientific_result"]={**identity(raw),"execution_id":result["execution_id"],
        "status":result["status"],"acceptance":result["acceptance"],
        "scientific_seconds_before_final_result":result["scientific_seconds_before_final_result"]}
    status["scientific_receipt"]=receipt
    gates=status["gates"]
    gates["result_and_request_identity"]=(
        uid.version==4 and str(uid)==result["execution_id"] and result["request_id"]==REQUEST
        and result["schema"]=="hepta.hcsn.ctmc-uniform-arithmetic-qualification.v1"
        and result["provider"]==status["provider"]
        and result["input_before"]==result["input_after"]=={"bytes":INPUT_BYTES,"sha256":INPUT_SHA}
        and result["source_before"]==result["source_after"]
        and result["source_before"]["manifest"]["sha256"]==SOURCE_MANIFEST_SHA)
    gates["receipt_matches_result"]=(
        receipt["schema"]=="hepta.hcsn.r16.execution-receipt.v1"
        and receipt["request_id"]==REQUEST and receipt["execution_id"]==result["execution_id"]
        and receipt["result"]=={"name":"RESULTS.json",**identity(raw)}
        and receipt["acceptance"] is result["acceptance"] and receipt["status"]==result["status"])
    gates["all_twelve_science_gates"]=(
        result["status"]=="completed" and result["acceptance"] is True and not result["failures"]
        and set(result["checks"])==SCIENCE_CHECKS
        and all(v is True for v in result["checks"].values()))
    artifacts=[]
    for row in result.get("tables",[]):
        item=row["artifact"]
        require(Path(item["name"]).name==item["name"],"Flat coefficient artifact")
        body=stable_read(science/item["name"],SCIENCE_FILE_CAP)
        require(item=={"name":item["name"],**identity(body)},"Full coefficient identity")
        stored=strict(body)
        require(stored["status"]=="completed" and len(stored["weights"])==row["weights"]
            and stored["uniform_bound_checks_accepted"] is row["accepted"],"Whole table terminal record")
        artifacts.append(item)
    cell_count=0
    for row in result.get("r10_composition",[]):
        item=row["artifact"]
        require(Path(item["name"]).name==item["name"],"Flat composition artifact")
        body=stable_read(science/item["name"],SCIENCE_FILE_CAP)
        require(item=={"name":item["name"],**identity(body)},"Full composition identity")
        stored=strict(body)
        require(stored["status"]=="completed" and len(stored["cells"])==128
            and all(c["gate"] is True for c in stored["cells"]),"All original cells retained")
        cell_count+=len(stored["cells"]);artifacts.append(item)
    status["scientific_artifacts_verified"]=artifacts
    gates["complete_fixed_table_and_cell_panel"]=(
        len(result["tables"])==12 and sum(r["weights"] for r in result["tables"])==4236
        and result["new_poisson_table_attempts"]==result["admitted_poisson_tables"]==
            result["completed_poisson_tables"]==12
        and result["new_positive_time_exp_seed_attempts"]==
            result["completed_positive_time_exp_seeds"]==10
        and len(result["r10_composition"])==6 and cell_count==768
        and result["budget"]["counts"]==result["budget"]["limits"]
        and len(result["bound_attempts"])==2
        and all(r["status"]=="completed" for r in result["bound_attempts"]))
    gates["complete_runpy_within_thirty_seconds"]=(
        0<=status["entry_finished_seconds"]-status["entry_started_seconds"]<=30
        and 0<=receipt["elapsed_through_result_write_seconds"]<=30
        and result["scientific_seconds_before_final_result"]<=30)
    gates["zero_new_model_calls"]=(all(result[k]==0 for k in (
        "new_ctmc_generators","new_ctmc_powers","new_ODE_solves","new_financial_evaluations",
        "new_transcendental_library_calls","new_stochastic_paths","BP_calls",
        "gradient_descent_steps","child_processes_started")) and result["runtime_adopted"] is False)
    gates["entry_exit_matches"]=status["entry_exit_code"]==(0 if result["acceptance"] else 2)
    status["scientific_io_scope"]="Read saved identities/flags only; no coefficient or bound recomputation"
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True)
    parser.add_argument("--input",required=True)
    parser.add_argument("--work-parent",required=True)
    parser.add_argument("--artifacts")
    parser.add_argument("--provider",choices=("hepta-runtime-rog-cpu",
        "hepta-runtime-colab-private-cpu600"),required=True)
    parser.add_argument("--runner-manifest-sha",required=True)
    parser.add_argument("--payload-path")
    args=parser.parse_args()
    repo=Path(args.source_root).resolve(strict=True)
    input_path=Path(args.input).resolve(strict=True)
    parent=Path(args.work_parent).resolve(strict=True)
    runner_root=Path(__file__).resolve().parent
    root=parent/REQUEST
    owned=False;source_bytes=runner_bytes=original=None;artifacts=None
    copied_input=root/"inputs"/INPUT_NAME
    status={"schema":"hepta.hcsn.r16.single-process-wrapper.v1",
        "request_id":REQUEST,"wrapper_execution_id":str(uuid4()),"provider":args.provider,
        "science_commit":SCIENCE_COMMIT,"status":"started","acceptance":False,
        "entry_attempted":False,"scientific_module_imported_before_gate":False,
        "single_process_runpy":True,"child_processes_started":0,
        "quiescence_requires_external_terminal":True,"source":{},"writes":[],
        "gates":{},"failures":[],"postflight_failures":[],
        "runtime":{"python":sys.version,"sys_platform":sys.platform,"uname":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),"pid":os.getpid(),"ppid":os.getppid()},
        "persistence_scope":"Fsynced stages and complete tables/channels. Default-alarm/OS kill "
            "may lose the latest RAM suffix or final archive. No child process is spawned."}
    try:
        require(parent.is_dir() and not parent.is_symlink(),"Existing canonical parent")
        status["storage"]=mount_record(parent,args.provider=="hepta-runtime-rog-cpu")
        root.mkdir(mode=0o700,exist_ok=False);owned=True
        atomic(root/"OWNED_REQUEST.json",status)
        status["resources"]=resources(args.provider)
        status["gates"]["actual_resources"]=True
        atomic(root/"RESOURCE_LIMITS.json",status["resources"])
        artifact_path=Path(args.artifacts).resolve(strict=True) if args.artifacts else root/"artifacts"
        if not args.artifacts:artifact_path.mkdir(mode=0o700)
        artifacts=initialize_artifacts(artifact_path)
        atomic(artifacts/"R16_RECEIPT.json",{"request_id":REQUEST,
            "wrapper_execution_id":status["wrapper_execution_id"],"status":"started",
            "acceptance":False,"entry_attempted":False})
        provider,attestation_files=formal_provider(args,input_path,parent)
        status["provider_evidence"]=provider
        for name,raw in attestation_files.items():write_exact(root/name,raw)
        source_bytes,runner_bytes=bundle(repo,runner_root,args.runner_manifest_sha,status["source"])
        original=stable_read(input_path,INPUT_BYTES)
        status["input"]={"original_path":str(input_path),**identity(original),"execution_id":INPUT_UUID}
        require(identity(original)=={"bytes":INPUT_BYTES,"sha256":INPUT_SHA},"Whole immutable R10 input")
        for folder in ("sources","runner","inputs"):(root/folder).mkdir(mode=0o700)
        for folder,entries in (("sources",source_bytes),("runner",runner_bytes)):
            for name,raw in entries.items():
                row={"path":folder+"/"+name,"status":"started"};status["writes"].append(row)
                atomic(root/"WRAPPER_PROGRESS.json",status)
                row.update(write_exact(root/folder/name,raw));row["status"]="completed"
        row={"path":"inputs/"+INPUT_NAME,"status":"started"};status["writes"].append(row)
        atomic(root/"WRAPPER_PROGRESS.json",status)
        row.update(write_exact(copied_input,original));row["status"]="completed"
        atomic(root/"INPUT_REFERENCE.json",{"original_path":str(input_path),
            "execution_copy":str(copied_input),"bytes":INPUT_BYTES,"sha256":INPUT_SHA,
            "execution_id":INPUT_UUID,"repository":"TrillionniumFoundation/hepta-private-ci",
            "commit":INPUT_GIT_COMMIT,"path":INPUT_GIT_PATH,"git_blob":INPUT_GIT_BLOB,
            "full_git_input_already_retained":True,
            "archive_exclusion_is_not_an_input_admission_bypass":True})
        status["scientific_module_imported_before_gate"]=any(n=="tools" or n.startswith("tools.hcsn") for n in sys.modules)
        status["numpy_imported_before_gate"]="numpy" in sys.modules
        require(not status["scientific_module_imported_before_gate"]
            and not status["numpy_imported_before_gate"],"No scientific imports before gate")
        status["gates"]["full_inputs_and_sources_before_entry"]=True
        atomic(root/"WRAPPER_BEFORE_ENTRY.json",status)
        qualifier=root/"sources"/DIRECTORY/"qualify.py"
        status["entry_attempted"]=True
        atomic(root/"WRAPPER_ENTRY_STARTED.json",status)
        saved_argv=sys.argv[:]
        sys.argv=[str(qualifier),"--input",str(copied_input),
            "--output",str(root/"science"),"--provider",args.provider]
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
        finally:
            sys.argv=saved_argv;status["entry_finished_seconds"]=elapsed()
        inspect_science(root,status)
        status["status"]="computed"
    except BaseException as error:
        status["status"]="failed"
        status["failures"].append({"phase":"execution_or_result_review","type":type(error).__name__,
            "message":str(error),"traceback":traceback.format_exc()})
    finally:
        if owned:
            status["postflight"]={"sources":[],"inputs":[]}
            for label,folder,entries in (
                ("original_science",repo,source_bytes),
                ("copied_science",root/"sources",source_bytes),
                ("original_runner",runner_root,runner_bytes),
                ("copied_runner",root/"runner",runner_bytes)):
                if entries is None:
                    status["postflight_failures"].append({"kind":label,"error":"preflight incomplete"})
                    continue
                for name,expected in entries.items():
                    row={"kind":label,"path":name,"status":"started"}
                    status["postflight"]["sources"].append(row)
                    try:
                        actual=stable_read(folder/name,len(expected));row.update(identity(actual))
                        require(actual==expected,"Original/copied source/runner unchanged")
                        row["status"]="completed"
                    except BaseException as error:
                        row.update(status="failed",error=repr(error))
                        status["postflight_failures"].append(dict(row))
            for label,path in (("original",input_path),("copied",copied_input)):
                row={"kind":label,"status":"started"};status["postflight"]["inputs"].append(row)
                try:
                    raw=stable_read(path,INPUT_BYTES);row.update(identity(raw))
                    require(identity(raw)=={"bytes":INPUT_BYTES,"sha256":INPUT_SHA},
                            "Complete original/copied input unchanged")
                    row["status"]="completed"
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
            except BaseException as error:
                status["postflight_failures"].append({"kind":"resources","error":repr(error)})
            status["gates"]["wrapper_postflight"]=not status["postflight_failures"]
            status["elapsed_before_archive_seconds"]=elapsed()
            try:atomic(root/"WRAPPER_PRE_ARCHIVE.json",status)
            except BaseException as error:
                status["failures"].append({"phase":"pre_archive_checkpoint","error":repr(error)})
            status["archive"]={"status":"pending"}
            try:
                require(artifacts is not None,"Artifact slots were not created")
                archive(root,artifacts,copied_input,status["archive"])
                status["gates"]["complete_archive_readback"]=True
            except BaseException as error:
                status["archive"].update(status="failed",error=repr(error))
                status["gates"]["complete_archive_readback"]=False
                status["failures"].append({"phase":"archive","error":repr(error)})
            status["elapsed_before_final_write_seconds"]=elapsed()
            status["gates"]["whole_program_deadline"]=elapsed()<60
            status["acceptance"]=(status["status"]=="computed" and not status["failures"]
                and not status["postflight_failures"] and set(status["gates"])==WRAPPER_CHECKS
                and all(v is True for v in status["gates"].values()))
            status["status"]="completed" if status["acceptance"] else "failed"
            status["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            status["external_authoritative_terminal_and_collection_still_required"]=True
            try:atomic(root/"WRAPPER_STATUS.json",status)
            except BaseException as error:
                status["acceptance"]=False;status["status"]="failed"
                status["failures"].append({"phase":"final_status_write","error":repr(error)})
            if artifacts is not None:
                try:atomic(artifacts/"R16_RECEIPT.json",status)
                except BaseException as error:
                    status["acceptance"]=False;status["status"]="failed"
                    status["failures"].append({"phase":"final_artifact_receipt","error":repr(error)})
            deadline()
        print(json.dumps({"request_id":REQUEST,"wrapper_execution_id":status["wrapper_execution_id"],
            "owned_root":str(root) if owned else None,"provider":args.provider,"status":status["status"],
            "acceptance":status["acceptance"],"elapsed_seconds":elapsed(),
            "child_processes_started":0},sort_keys=True),flush=True)
    return 0 if status["acceptance"] else 2
if __name__=="__main__":raise SystemExit(main())
