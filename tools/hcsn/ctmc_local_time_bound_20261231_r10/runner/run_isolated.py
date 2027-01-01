"""Single-process R10 saved-arithmetic wrapper; no spawned scientific worker."""
import os
import signal
import sys
import time
START=time.monotonic()
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
if signal.SIGALRM in signal.pthread_sigmask(signal.SIG_BLOCK,set()):
    raise RuntimeError("SIGALRM must be unblocked")
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL,25.0)
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import runpy
import stat
from uuid import uuid4
import zipfile

REQUEST="hcsn-ctmc-local-time-r10-20261231-v1"
BASE=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b")
INPUT_BYTES=4624366
INPUT_SHA="a56cefea86d7c21bb3e9d45b73f08982b003c2cb1b17b8c2c9730c0a542b746f"
INPUT_UUID="8e74fdd6-8eae-4e2d-8980-3dddb5b58ebc"
SOURCE_MANIFEST_SHA="4f2bad69e823ddd4bd3054e3512b3757eac302dc638f6204fbb0ae2ceed50e5d"
AS_LIMIT=192*1024**2
CGROUP_LIMIT=256*1024**2
FS_LIMIT=32*1024**2
SOURCE_NAMES=("localize_saved.py","THEORY_ZH.md","PROTOCOL_ZH.md")
ALL_SOURCE_NAMES=SOURCE_NAMES+("SOURCE_MANIFEST.json",)

def require(condition,message):
    if not condition:raise RuntimeError(message)

def elapsed():
    return time.monotonic()-START

def deadline():
    require(elapsed()<25.0,"Whole wrapper including archive exceeded 25 seconds")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def stable_read(path,cap):
    require(path.is_absolute() and path.is_file() and not path.is_symlink(),"Regular absolute input")
    before=path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_size<=cap,"Bounded regular file")
    raw=path.read_bytes();after=path.stat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
            and len(raw)==after.st_size,"Stable source/input read")
    deadline()
    return raw

def atomic(path,obj):
    raw=(json.dumps(obj,indent=2,sort_keys=True)+"\n").encode()
    require(len(raw)<=FS_LIMIT,"Receipt file cap")
    tmp=path.with_name(path.name+".tmp."+uuid4().hex)
    with tmp.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def write_exact(path,raw):
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    require(stable_read(path,len(raw))==raw,"Written bytes readback")
    return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}

def unescape_mount(value):
    for before,after in (("\\040"," "),("\\011","\t"),("\\012","\n"),("\\134","\\")):
        value=value.replace(before,after)
    return value

def durable_mount(path):
    candidates=[]
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        front,back=line.split(" - ",1)
        mount=Path(unescape_mount(front.split()[4]))
        if path==mount or mount in path.parents:
            candidates.append((len(str(mount)),str(mount),back.split()[0],line))
    require(candidates,"Observed mount required")
    longest=max(x[0] for x in candidates)
    selected=[x for x in candidates if x[0]==longest]
    require(len(selected)==1,"Ambiguous longest mount rejected")
    _,mount,fstype,line=selected[0]
    require(fstype not in {"tmpfs","ramfs","devtmpfs","hugetlbfs","overlay"},
            "Non-RAM unambiguous persistent output mount")
    fs=os.statvfs(path);free=fs.f_bavail*fs.f_frsize
    require(free>=128*1024**2,"128 MiB output capacity preflight")
    return {"mountpoint":mount,"filesystem":fstype,"mountinfo_line":line,
            "available_bytes":free}

def cgroup_resources():
    rows=[line.split(":",2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
          if line.startswith("0::")]
    require(len(rows)==1,"One unified cgroup identity required")
    path=Path("/sys/fs/cgroup")/rows[0].lstrip("/")
    memory=(path/"memory.max").read_text().strip()
    cpu=(path/"cpu.max").read_text().strip()
    require(memory.isdigit() and int(memory)==CGROUP_LIMIT,"Actual H MemoryMax 256 MiB")
    q,p=cpu.split()
    require(q.isdigit() and p.isdigit() and int(q)==int(p)>0,"Actual H one CPU quota")
    return {"path":str(path),"memory_max":memory,"cpu_max":cpu}

def resources():
    before=sorted(os.sched_getaffinity(0))
    require(0 in before,"CPU0 available")
    os.sched_setaffinity(0,{0})
    require(os.sched_getaffinity(0)=={0},"Actual CPU0 affinity")
    resource.setrlimit(resource.RLIMIT_AS,(AS_LIMIT,AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU,(20,25))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FS_LIMIT,FS_LIMIT))
    record={"affinity_before":before,"affinity":sorted(os.sched_getaffinity(0)),
        "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "alarm_mask":[int(s) for s in signal.pthread_sigmask(signal.SIG_BLOCK,set())],
        "alarm_seconds_remaining":signal.getitimer(signal.ITIMER_REAL)[0],
        "cgroup":cgroup_resources()}
    require(record["rlimit_as"]==[AS_LIMIT,AS_LIMIT] and
            record["rlimit_cpu"]==[20,25] and
            record["rlimit_fsize"]==[FS_LIMIT,FS_LIMIT] and
            int(signal.SIGALRM) not in record["alarm_mask"],"Actual fixed resource contract")
    return record

def bundle(source_root,runner_root,record):
    record["status"]="started"
    manifest_raw=stable_read(source_root/"SOURCE_MANIFEST.json",32768)
    require(sha(manifest_raw)==SOURCE_MANIFEST_SHA,"Frozen scientific manifest")
    manifest=json.loads(manifest_raw)
    require(manifest["schema"]=="hepta.hcsn.ctmc-local-time-source.v1"
            and manifest["request_id"]==REQUEST
            and {x["path"] for x in manifest["files"]}==set(SOURCE_NAMES)
            and len(manifest["files"])==3,"Exact source manifest")
    data={"SOURCE_MANIFEST.json":manifest_raw};record["files"]=[]
    for item in manifest["files"]:
        value=stable_read(source_root/item["path"],1048576)
        actual={"path":item["path"],"bytes":len(value),"sha256":sha(value)}
        record["files"].append(actual)
        require(actual==item,"Scientific identity before execution")
        data[item["path"]]=value
    runner_manifest_raw=stable_read(runner_root/"RUNNER_MANIFEST.json",32768)
    rm=json.loads(runner_manifest_raw)
    require(rm["request_id"]==REQUEST and rm["source_manifest_sha256"]==SOURCE_MANIFEST_SHA,
            "Runner manifest science binding")
    self_raw=stable_read(Path(__file__).resolve(),1048576)
    require(rm["runner"]=={"path":"run_isolated.py","bytes":len(self_raw),
            "sha256":sha(self_raw)},"Actual runner identity")
    contract=stable_read(runner_root/"RESOURCE_CONTRACT_ZH.md",1048576)
    require(rm["resource_contract"]=={"path":"RESOURCE_CONTRACT_ZH.md",
            "bytes":len(contract),"sha256":sha(contract)},"Actual resource contract")
    record.update(status="completed",manifest_sha256=sha(manifest_raw),
        runner_manifest_sha256=sha(runner_manifest_raw),runner_sha256=sha(self_raw))
    return data,{"run_isolated.py":self_raw,"RUNNER_MANIFEST.json":runner_manifest_raw,
                 "RESOURCE_CONTRACT_ZH.md":contract}

def archive(root,record):
    deadline()
    record.update(status="started",members=[])
    destination=root/"R10_LOCAL_TIME_V1.zip"
    with zipfile.ZipFile(destination,"x",compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6,allowZip64=False) as z:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path==destination:continue
            require(not path.is_symlink(),"No archive symlinks")
            raw=stable_read(path,FS_LIMIT)
            info={"path":str(path.relative_to(root)),"bytes":len(raw),"sha256":sha(raw)}
            record["members"].append(info)
            z.writestr(info["path"],raw);deadline()
    body=stable_read(destination,FS_LIMIT)
    record.update(status="completed",bytes=len(body),sha256=sha(body))
    with zipfile.ZipFile(destination,"r") as z:
        require(z.namelist()==[x["path"] for x in record["members"]],"Full archive member order")
        for item in record["members"]:
            raw=z.read(item["path"])
            require(len(raw)==item["bytes"] and sha(raw)==item["sha256"],
                    "Every original archive member readback")
            deadline()
    record["all_members_verified"]=True

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True)
    parser.add_argument("--input",required=True)
    parser.add_argument("--provider",choices=("hepta-runtime-rog-cpu",),required=True)
    args=parser.parse_args()
    source_root=Path(args.source_root).resolve(strict=True)
    input_path=Path(args.input).resolve(strict=True)
    runner_root=Path(__file__).resolve().parent
    owned=False;root=BASE/REQUEST;source_bytes=None;runner_bytes=None;original=None
    status={"schema":"hepta.hcsn.ctmc-local-time-wrapper.v1","request_id":REQUEST,
        "wrapper_execution_id":str(uuid4()),"provider":args.provider,
        "status":"started","acceptance":False,"entry_attempted":False,
        "scientific_module_imported_before_gate":False,"spawned_child_count":0,
        "single_process_runpy":True,"quiescence_requires_external_terminal":True,
        "sources":{},"writes":[],"gates":{},"postflight_failures":[],
        "runtime":{"python":sys.version,"platform":platform.platform(),
                   "pid":os.getpid(),"ppid":os.getppid()},
        "persistence_scope":"Fsynced stage files and core 16-cell snapshots; "
            "SIGALRM/OS kill may lose newer RAM prefixes. No child process exists to orphan."}
    try:
        require(BASE.is_absolute() and BASE.resolve(strict=True)==BASE,
                "Canonical existing persistent parent")
        status["storage"]=durable_mount(BASE)
        root.mkdir(mode=0o700,exist_ok=False);owned=True
        atomic(root/"OWNED_REQUEST.json",status)
        status["resources"]=resources()
        status["gates"]["actual_resources"]=True
        atomic(root/"RESOURCE_LIMITS.json",status["resources"])
        source_bytes,runner_bytes=bundle(source_root,runner_root,status["sources"])
        original=stable_read(input_path,INPUT_BYTES)
        status["input"]={"path":str(input_path),"bytes":len(original),"sha256":sha(original)}
        require(len(original)==INPUT_BYTES and sha(original)==INPUT_SHA,"Complete fixed R9 input")
        for name in ("sources","runner","inputs"):
            (root/name).mkdir(mode=0o700)
        for dirname,items in (("sources",source_bytes),("runner",runner_bytes)):
            for name,raw in items.items():
                event={"path":dirname+"/"+name,"status":"started"};status["writes"].append(event)
                atomic(root/"WRAPPER_PROGRESS.json",status)
                event.update(write_exact(root/dirname/name,raw));event["status"]="completed"
        event={"path":"inputs/R9_RESULTS.json","status":"started"};status["writes"].append(event)
        atomic(root/"WRAPPER_PROGRESS.json",status)
        event.update(write_exact(root/"inputs"/"R9_RESULTS.json",original));event["status"]="completed"
        status["gates"]["full_inputs_and_sources_before_entry"]=True
        atomic(root/"WRAPPER_BEFORE_ENTRY.json",status)
        status["entry_attempted"]=True
        status["entry_started_seconds"]=elapsed()
        atomic(root/"WRAPPER_ENTRY_STARTED.json",status)
        saved_argv=sys.argv[:]
        sys.argv=[str(root/"sources"/"localize_saved.py"),
            "--input",str(root/"inputs"/"R9_RESULTS.json"),
            "--output",str(root/"science"),"--provider",args.provider]
        from contextlib import redirect_stdout,redirect_stderr
        try:
            with (root/"STDOUT.log").open("x") as out,(root/"STDERR.log").open("x") as err:
                with redirect_stdout(out),redirect_stderr(err):
                    try:
                        runpy.run_path(str(root/"sources"/"localize_saved.py"),run_name="__main__")
                        status["entry_exit_code"]=0
                    except SystemExit as ending:
                        status["entry_exit_code"]=ending.code
                    finally:
                        out.flush();err.flush()
                        os.fsync(out.fileno());os.fsync(err.fileno())
        finally:
            sys.argv=saved_argv
            status["entry_finished_seconds"]=elapsed()
        result_raw=stable_read(root/"science"/"RESULTS.json",16*1024**2)
        result=json.loads(result_raw)
        receipt=json.loads(stable_read(root/"science"/"EXECUTION_RECEIPT.json",32768))
        status["result"]={"bytes":len(result_raw),"sha256":sha(result_raw),
            "execution_id":result.get("execution_id"),"status":result.get("status"),
            "acceptance":result.get("acceptance"),"science_seconds":result.get("science_seconds")}
        status["core_receipt"]=receipt
        checks=status["gates"]
        checks["result_identity"]=(result["request_id"]==REQUEST and
            result["schema"]=="hepta.hcsn.ctmc-local-time-bound.v1" and
            result["input"]["execution_id"]==INPUT_UUID and
            result["input"]["sha256"]==INPUT_SHA and
            result["sources"]["manifest_sha256"]==SOURCE_MANIFEST_SHA and
            result["original_R9_acceptance"] is False and
            result["original_R9_rejection_preserved"] is True)
        checks["receipt_matches_full_result"]=(receipt["request_id"]==REQUEST and
            receipt["execution_id"]==result["execution_id"] and
            receipt["result_bytes"]==len(result_raw) and receipt["result_sha256"]==sha(result_raw)
            and receipt["acceptance"] is result["acceptance"]
            and receipt["status"]==result["status"])
        checks["full_fixed_panel_completed"]=(result["completed_cell_count"]==768 and
            result["completed_channel_count"]==6 and len(result["rows"])==3 and
            all(len(row["channels"])==2 and all(len(ch["cells"])==128
                for ch in row["channels"]) for row in result["rows"]))
        checks["all_localized_error_gates"]=(result["acceptance"] is True and
            result["status"]=="completed" and all(
                cell["gate"] is True for row in result["rows"]
                for ch in row["channels"] for cell in ch["cells"]))
        checks["core_resource_and_postflight_gates"]=(result["science_seconds"]<=15.0 and
            result["input_postflight"]["status"]=="completed" and
            result["source_postflight"]["status"]=="completed" and
            not result["postflight_failures"] and not result["budget"]["failures"])
        checks["zero_new_core_calls"]=all(result[key]==0 for key in (
            "new_transform_jets","new_transcendental_calls","new_time_centers",
            "new_ode_solves","new_financial_calls","new_gaussian_reference_calls",
            "new_trajectory_simulations","parameter_fields_written"))
        checks["no_runtime_adoption"]=result["runtime_adopted"] is False
        checks["entry_exit_matches"]=status["entry_exit_code"]==(0 if result["acceptance"] else 2)
        status["status"]="completed" if all(checks.values()) else "saved_bound_or_contract_rejected"
    except BaseException as error:
        status.update(status="failed",acceptance=False,error=repr(error))
    finally:
        if owned:
            status["postflight"]={"sources":[],"input":[],"resources":{}}
            for label,folder,values in (
                ("original_source",source_root,source_bytes),
                ("copied_source",root/"sources",source_bytes),
                ("original_runner",runner_root,runner_bytes),
                ("copied_runner",root/"runner",runner_bytes)):
                if values is None:
                    status["postflight_failures"].append({"kind":label,"error":"preflight incomplete"})
                    continue
                for name,expected in values.items():
                    event={"kind":label,"path":name,"status":"started"}
                    status["postflight"]["sources"].append(event)
                    try:
                        actual=stable_read(folder/name,len(expected))
                        event.update(bytes=len(actual),sha256=sha(actual))
                        require(actual==expected,"Source/runner bytes unchanged")
                        event["status"]="completed"
                    except BaseException as error:
                        event.update(status="failed",error=repr(error))
                        status["postflight_failures"].append(dict(event))
            for label,path in (("original",input_path),("copied",root/"inputs"/"R9_RESULTS.json")):
                event={"kind":label,"status":"started"};status["postflight"]["input"].append(event)
                try:
                    value=stable_read(path,INPUT_BYTES)
                    event.update(bytes=len(value),sha256=sha(value))
                    require(len(value)==INPUT_BYTES and sha(value)==INPUT_SHA,"Input remains unchanged")
                    event["status"]="completed"
                except BaseException as error:
                    event.update(status="failed",error=repr(error))
                    status["postflight_failures"].append(dict(event))
            try:
                actual={"affinity":sorted(os.sched_getaffinity(0)),
                    "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
                    "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
                    "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                    "alarm_mask":[int(x) for x in signal.pthread_sigmask(signal.SIG_BLOCK,set())],
                    "cgroup":cgroup_resources()}
                status["postflight"]["resources"]=actual
                require(actual["affinity"]==[0] and actual["rlimit_as"]==[AS_LIMIT,AS_LIMIT]
                    and actual["rlimit_cpu"]==[20,25] and actual["rlimit_fsize"]==[FS_LIMIT,FS_LIMIT]
                    and int(signal.SIGALRM) not in actual["alarm_mask"],"Resources remain enforced")
            except BaseException as error:
                status["postflight_failures"].append({"kind":"resources","error":repr(error)})
            status["gates"]["wrapper_postflight"]=not status["postflight_failures"]
            if status["postflight_failures"]:status["status"]="failed"
            status["elapsed_before_archive_seconds"]=elapsed()
            atomic(root/"WRAPPER_PRE_ARCHIVE.json",status)
            status["archive"]={"status":"pending"}
            try:
                archive(root,status["archive"])
                status["gates"]["complete_archive_readback"]=True
            except BaseException as error:
                status["archive"].update(status="failed",error=repr(error))
                status["gates"]["complete_archive_readback"]=False
                status["status"]="failed"
            status["elapsed_before_final_write_seconds"]=elapsed()
            status["gates"]["whole_wrapper_deadline"]=elapsed()<25.0
            status["acceptance"]=(status["status"]=="completed" and
                all(status["gates"].values()) and status["entry_attempted"] is True)
            status["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            atomic(root/"WRAPPER_STATUS.json",status)
            deadline()
        print(json.dumps({"request_id":REQUEST,"wrapper_execution_id":status["wrapper_execution_id"],
            "owned_root":str(root) if owned else None,"status":status["status"],
            "acceptance":status["acceptance"],"elapsed_seconds":elapsed(),
            "error":status.get("error"),"spawned_child_count":0},sort_keys=True),flush=True)
    return 0 if status["acceptance"] else 2

if __name__=="__main__":
    raise SystemExit(main())
