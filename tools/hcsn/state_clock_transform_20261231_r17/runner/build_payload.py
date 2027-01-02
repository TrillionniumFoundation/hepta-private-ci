"""Build one fixed R17 plain-source payload; no scientific imports or execution."""
import time
START=time.monotonic()
import os,sys,signal,resource
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.signal(signal.SIGTERM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})
signal.setitimer(signal.ITIMER_REAL,25-(time.monotonic()-START))
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_CPU,(20,23))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import argparse,ast,hashlib,json,stat,traceback
from pathlib import Path
from uuid import uuid4
DIRECTORY="tools/hcsn/state_clock_transform_20261231_r17"
REQUEST="hcsn-state-clock-transform-r17-20261231-v1"
SOURCE_MANIFEST_SHA="bbd1760b343668fc36628feac1d8b3c0923efc941708661bedb8fa83a05c3b37"
RUNNER_MANIFEST_SHA="a17598cbaa0a26411770dd75eb83b7050665d5815beed110aa8f602b2714c5e7"
SOURCE_MAX=262144
def need(value,message):
    if not value:raise RuntimeError(message)
def deadline():need(time.monotonic()-START<25,"Material preparation 25-second deadline")
def digest(raw):return hashlib.sha256(raw).hexdigest()
def identity(raw):return {"bytes":len(raw),"sha256":digest(raw)}
def body(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def read(path,cap):
    path=Path(path)
    need(path.is_absolute() and path.is_file() and not path.is_symlink(),"Absolute regular file")
    for parent in path.parents:need(not parent.is_symlink(),"No symlink input/source parent")
    a=path.stat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"Bounded regular input/source")
    raw=path.read_bytes();b=path.stat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns)
        and len(raw)==b.st_size,"Complete stable material read")
    deadline();return raw
def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def put(path,raw):
    with path.open("xb") as out:
        need(out.write(raw)==len(raw),"Complete material write")
        out.flush();os.fsync(out.fileno())
    syncdir(path.parent);need(read(path,len(raw))==raw,"Material byte readback")
def checkpoint(dest,result):
    result["elapsed_seconds"]=time.monotonic()-START
    raw=body(result);need(len(raw)<=128<<10,"Build receipt cap")
    pending=dest/"BUILD_RECEIPT.json.pending"
    put(pending,raw);os.replace(pending,dest/"BUILD_RECEIPT.json");syncdir(dest)
    need(read(dest/"BUILD_RECEIPT.json",len(raw))==raw,"Build receipt readback")

BOOTSTRAP_PREFIX="\"\"\"R17 plain-source bootstrap: one process, same-PID exec, no numerical imports.\"\"\"\nimport time\nENTRY=time.monotonic()\nimport os,sys,signal,resource\nsignal.signal(signal.SIGALRM,signal.SIG_DFL)\nsignal.signal(signal.SIGTERM,signal.SIG_DFL)\nsignal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})\nsignal.setitimer(signal.ITIMER_REAL,120-(time.monotonic()-ENTRY))\nresource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))\nresource.setrlimit(resource.RLIMIT_CPU,(75,80))\nresource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))\nresource.setrlimit(resource.RLIMIT_CORE,(0,0))\nCPU=min(os.sched_getaffinity(0))\nos.sched_setaffinity(0,{CPU})\nos.environ[\"HCSN_R17_CPU\"]=str(CPU)\nos.environ[\"HCSN_R17_ENTRY_MONOTONIC\"]=repr(ENTRY)\nfor key in (\"OMP_NUM_THREADS\",\"MKL_NUM_THREADS\",\"OPENBLAS_NUM_THREADS\",\"NUMEXPR_NUM_THREADS\"):\n    os.environ[key]=\"1\"\nimport hashlib,json,stat,traceback,zipfile\nfrom pathlib import Path\nfrom uuid import uuid4\ndef need(value,message):\n    if not value:raise RuntimeError(message)\ndef elapsed():return time.monotonic()-ENTRY\ndef deadline():need(elapsed()<120,\"Original bootstrap one-hundred-twenty-second deadline\")\ndef digest(raw):return hashlib.sha256(raw).hexdigest()\ndef identity(raw):return {\"bytes\":len(raw),\"sha256\":digest(raw)}\ndef read(path,cap):\n    path=Path(path)\n    need(path.is_absolute() and path.is_file() and not path.is_symlink(),\"Absolute regular source/input\")\n    for parent in path.parents:need(not parent.is_symlink(),\"No symlink parent\")\n    a=path.stat()\n    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,\"Bounded single-link input\")\n    raw=path.read_bytes();b=path.stat()\n    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns)\n        and len(raw)==b.st_size,\"Stable full read\")\n    deadline();return raw\ndef syncdir(path):\n    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)\n    try:os.fsync(fd)\n    finally:os.close(fd)\ndef put(path,raw):\n    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)\n    with path.open(\"xb\") as out:\n        need(out.write(raw)==len(raw),\"Full exclusive source write\");out.flush();os.fsync(out.fileno())\n    syncdir(path.parent);need(read(path,len(raw))==raw,\"Full written source readback\")\ndef snapshot(path,value):\n    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+\"\\n\").encode()\n    need(len(raw)<=128<<10,\"Bootstrap metadata cap\")\n    temporary=path.with_name(path.name+\".pending\")\n    put(temporary,raw);os.replace(temporary,path);syncdir(path.parent)\n    need(read(path,len(raw))==raw,\"Bootstrap receipt readback\")\n"
BOOTSTRAP_SUFFIX="\nCWD=Path.cwd().resolve(strict=True)\nBASE=Path.home()/\"work/hcsn-audit-3c210f35677b\"\nRECEIPT=CWD/\"R17_BOOTSTRAP_RECEIPT.json\"\nneed(not RECEIPT.exists(),\"Existing bootstrap receipt: recover original request\")\nneed(PROVIDER in {\"colab\",\"rog\"},\"Frozen provider\")\nPARENT=CWD if PROVIDER==\"colab\" else BASE\nPACKAGE=PARENT/(REQUEST+\"-bootstrap\")\nproc_ticks=int(Path(\"/proc/self/stat\").read_text().rsplit(\")\",1)[1].split()[19])\nboot={\"schema\":\"hepta.hcsn.r17.same-pid-bootstrap.v1\",\"request_id\":REQUEST,\n    \"bootstrap_execution_id\":str(uuid4()),\"provider\":PROVIDER,\"status\":\"started\",\n    \"entry_monotonic\":ENTRY,\"pid\":os.getpid(),\"ppid\":os.getppid(),\n    \"proc_start_ticks\":proc_ticks,\"child_processes_started\":0,\n    \"ordinary_input_count\":0,\"scientific_source_imports\":0,\"new_numeric_calls\":0,\n    \"exec_attempted\":False,\"files\":[],\"writes_attempted\":0,\"writes_completed\":0,\n    \"runner_manifest_sha256\":RUNNER_MANIFEST_SHA,\"source_AST_calls\":0,\"failures\":[],\n    \"runtime\":{\"python\":sys.version,\"sys_platform\":sys.platform,\n        \"uname\":dict(zip((\"sysname\",\"nodename\",\"release\",\"version\",\"machine\"),os.uname()))}}\nowned=False\ntry:\n    need(sys.platform.startswith(\"linux\") and sys.implementation.name==\"cpython\"\n        and sys.version_info.major==3 and 12<=sys.version_info.minor<=14,\n        \"Registered Linux CPython\")\n    need(PARENT.is_dir() and PARENT.resolve(strict=True)==PARENT,\"Canonical parent\")\n    need(not os.environ.get(\"HEPTA_PRIVATE_INPUT_ROOT\")\n        and not os.environ.get(\"HEPTA_PRIVATE_INPUT_ATTESTATION\"),\n        \"No private-input protocol on public source-only route\")\n    if PROVIDER==\"colab\":\n        need(str(CWD).startswith(\"/content/\"),\"Formal public Colab working directory\")\n    else:\n        need(CPU==0 and (CWD==PARENT or PARENT in CWD.parents),\"ROG owned path and CPU0\")\n    need(not PACKAGE.exists(),\"Existing request package: no replay\")\n    PACKAGE.mkdir(mode=0o700);owned=True\n    snapshot(PACKAGE/\"BOOTSTRAP_STARTED.json\",boot);snapshot(RECEIPT,boot)\n    payload_path=Path(__file__).resolve(strict=True)\n    payload_raw=read(payload_path,262144)\n    boot[\"payload\"]={\"path\":str(payload_path),**identity(payload_raw)}\n    boot[\"platform\"]={\"public_source_only\":True,\"ordinary_inputs\":0,\n        \"private_attestations_claimed\":False,\"formal_external_plan_still_required\":True}\n    source_root=PACKAGE/\"repo\";source_root.mkdir(mode=0o700)\n    need(set(FILES)==set(SOURCE_PINS) and len(FILES)==10,\"Ten fixed materialized files\")\n    started=elapsed()\n    for relative,text in FILES.items():\n        path=Path(relative)\n        need(not path.is_absolute() and \"..\" not in path.parts,\"Relative source namespace\")\n        raw=text.encode(\"utf-8\")\n        row={\"path\":relative,\"status\":\"started\",\"expected\":SOURCE_PINS[relative]}\n        boot[\"files\"].append(row);boot[\"writes_attempted\"]+=1;snapshot(RECEIPT,boot)\n        need(identity(raw)==SOURCE_PINS[relative],\"Plain embedded source identity\")\n        put(source_root/path,raw)\n        row.update(status=\"completed\",actual=identity(raw));boot[\"writes_completed\"]+=1\n        snapshot(RECEIPT,boot)\n    for relative,pin in SOURCE_PINS.items():\n        need(identity(read(source_root/relative,pin[\"bytes\"]))==pin,\"All materialized source postflight\")\n    boot[\"materialization_seconds\"]=elapsed()-started\n    need(not any(n.startswith(\"r17_qualified_\") or n==\"numpy\" for n in sys.modules),\n        \"No scientific import before exec\")\n    boot[\"resources\"]={\"affinity\":sorted(os.sched_getaffinity(0)),\n        \"AS\":list(resource.getrlimit(resource.RLIMIT_AS)),\n        \"CPU\":list(resource.getrlimit(resource.RLIMIT_CPU)),\n        \"FSIZE\":list(resource.getrlimit(resource.RLIMIT_FSIZE)),\n        \"CORE\":list(resource.getrlimit(resource.RLIMIT_CORE)),\n        \"blocked_signals\":sorted(int(s) for s in signal.pthread_sigmask(signal.SIG_BLOCK,set())),\n        \"remaining_alarm\":list(signal.getitimer(signal.ITIMER_REAL))}\n    need(boot[\"resources\"][\"affinity\"]==[CPU] and boot[\"resources\"][\"AS\"]==[256<<20,256<<20]\n        and boot[\"resources\"][\"CPU\"]==[75,80] and boot[\"resources\"][\"FSIZE\"]==[4<<20,4<<20]\n        and boot[\"resources\"][\"CORE\"]==[0,0],\"Actual bootstrap resource limits including CORE\")\n    need(int(signal.SIGALRM) not in boot[\"resources\"][\"blocked_signals\"]\n        and int(signal.SIGTERM) not in boot[\"resources\"][\"blocked_signals\"]\n        and signal.getsignal(signal.SIGALRM)==signal.SIG_DFL\n        and signal.getsignal(signal.SIGTERM)==signal.SIG_DFL\n        and 0<boot[\"resources\"][\"remaining_alarm\"][0]<=120\n        and boot[\"resources\"][\"remaining_alarm\"][1]==0,\"Default unblocked one-shot termination\")\n    wrapper=source_root/DIRECTORY/\"runner/run_isolated.py\"\n    executable=Path(sys.executable)\n    need(executable.is_absolute() and executable.is_file(),\"Absolute interpreter\")\n    argv=[str(executable),\"-I\",\"-B\",str(wrapper),\"--source-root\",str(source_root),\n        \"--work-parent\",str(PARENT),\"--artifacts\",str(CWD),\"--provider\",PROVIDER,\n        \"--runner-manifest-sha\",RUNNER_MANIFEST_SHA,\"--payload-path\",str(payload_path),\n        \"--bootstrap-receipt\",str(RECEIPT)]\n    boot.update(status=\"exec_intent_persisted\",exec_attempted=True,exec_argv=argv,\n        preparation_seconds=elapsed(),same_pid_exec=True,original_clock_preserved=True,\n        wrapper_terminal_and_collection_still_required=True)\n    snapshot(PACKAGE/\"BOOTSTRAP_READY.json\",boot);snapshot(RECEIPT,boot)\n    deadline()\n    signal.setitimer(signal.ITIMER_REAL,120-elapsed())\n    os.execv(str(executable),argv)\nexcept BaseException as error:\n    boot.update(status=\"failed\",elapsed_seconds=elapsed())\n    boot[\"failures\"].append({\"type\":type(error).__name__,\"message\":str(error),\n        \"traceback\":traceback.format_exc()})\n    try:\n        if owned:snapshot(PACKAGE/\"BOOTSTRAP_FAILURE.json\",boot)\n        snapshot(RECEIPT,boot)\n        for i in range(12):\n            part=CWD/(\"R17_ARTIFACT_%02d.zip\"%i)\n            if not part.exists():\n                with zipfile.ZipFile(part,\"x\",compression=zipfile.ZIP_STORED):pass\n        final=CWD/\"R17_RECEIPT.json\"\n        if not final.exists():\n            snapshot(final,{\"request_id\":REQUEST,\"status\":\"bootstrap_failed\",\"acceptance\":False,\n                \"entry_attempted\":False,\"same_pid_exec_returned_error\":boot[\"exec_attempted\"],\n                \"bootstrap_execution_id\":boot[\"bootstrap_execution_id\"]})\n    except BaseException as save_error:\n        boot[\"failure_record_error\"]=repr(save_error)\n    print(json.dumps({\"request_id\":REQUEST,\"status\":\"bootstrap_failed\",\"acceptance\":False,\n        \"elapsed_seconds\":elapsed(),\"child_processes_started\":0,\n        \"record_failure\":boot.get(\"failure_record_error\")},sort_keys=True),flush=True)\n    raise\n"

def build(args,result):
    repo=Path(args.source_root).resolve(strict=True)
    dest=Path(args.destination).absolute()
    need(dest.parent.resolve(strict=True)==dest.parent,"Canonical existing material parent")
    need(not dest.exists(),"Existing material directory: recover, do not repeat")
    free=os.statvfs(dest.parent)
    need(free.f_bavail*free.f_frsize>=16<<20,"16 MiB preparation capacity")
    dest.mkdir(mode=0o700);result["destination"]=str(dest);checkpoint(dest,result)
    files={};pins={};source_started=time.monotonic()
    def source(relative,pin):
        row={"path":relative,"status":"started","expected":pin}
        result["source_reads"].append(row);checkpoint(dest,result)
        raw=read(repo/relative,pin["bytes"])
        row["actual"]=identity(raw)
        need(row["actual"]==pin,"Frozen source identity "+relative)
        files[relative]=raw.decode("utf-8");pins[relative]=pin
        row["status"]="completed";checkpoint(dest,result)
        return raw
    manifest_path=DIRECTORY+"/SOURCE_MANIFEST.json"
    manifest_raw=read(repo/manifest_path,65536)
    need(digest(manifest_raw)==SOURCE_MANIFEST_SHA,"Six-source immutable manifest")
    manifest=json.loads(manifest_raw)
    need(manifest["schema"]=="hepta.hcsn.r17.science-sources.v1"
        and manifest["request_id"]==REQUEST and len(manifest["files"])==6,"Six-source schema")
    for row in manifest["files"]:
        relative=Path(row["path"])
        need(not relative.is_absolute() and ".." not in relative.parts,"Confined source namespace")
        source(row["path"],{"bytes":row["bytes"],"sha256":row["sha256"]})
    source(manifest_path,identity(manifest_raw))
    runner_root=DIRECTORY+"/runner/"
    runner_raw=read(repo/(runner_root+"RUNNER_MANIFEST.json"),65536)
    need(digest(runner_raw)==RUNNER_MANIFEST_SHA,"Immutable single-process runner manifest")
    runner=json.loads(runner_raw)
    need(runner["source_manifest_sha256"]==SOURCE_MANIFEST_SHA
        and runner["request_id"]==REQUEST,"Runner/science manifest binding")
    for kind in ("runner","resource_contract"):
        pin=runner[kind];source(runner_root+pin["path"],{"bytes":pin["bytes"],"sha256":pin["sha256"]})
    source(runner_root+"RUNNER_MANIFEST.json",identity(runner_raw))
    need(len(files)==10,"Ten payload source/manifest/doc files")
    result["template_identities"]={}
    for name,text in (("bootstrap_prefix.py.txt",BOOTSTRAP_PREFIX),
                      ("bootstrap_suffix.py.txt",BOOTSTRAP_SUFFIX)):
        raw=read(repo/(runner_root+name),65536)
        need(raw==text.encode("utf-8"),"Published template equals executed payload fragment")
        result["template_identities"][name]=identity(raw)
    result["timings"]["source_and_template_read_seconds"]=time.monotonic()-source_started
    source_ast_started=time.monotonic();result["source_AST"]=[]
    for name,text in files.items():
        if name.endswith(".py"):
            row={"path":name,"status":"started"};result["source_AST"].append(row)
            checkpoint(dest,result);ast.parse(text,filename=name);row["status"]="completed"
    result["timings"]["source_AST_seconds"]=time.monotonic()-source_ast_started
    assignments={"REQUEST":REQUEST,"DIRECTORY":DIRECTORY,"PROVIDER":args.provider,
        "SOURCE_PINS":pins,"RUNNER_MANIFEST_SHA":RUNNER_MANIFEST_SHA,"FILES":files}
    payload=BOOTSTRAP_PREFIX+"\n"
    for name,value in assignments.items():payload+=name+"="+repr(value)+"\n"
    payload+=BOOTSTRAP_SUFFIX
    payload_raw=payload.encode("utf-8")
    need(len(payload_raw)<=SOURCE_MAX,"Formal plain source 256 KiB limit")
    result["payload_ast"]={"status":"started"};checkpoint(dest,result)
    ast_started=time.monotonic();ast.parse(payload,filename="R17_PAYLOAD.py")
    result["payload_ast"].update(status="completed",calls=1,seconds=time.monotonic()-ast_started)
    put(dest/"R17_PAYLOAD.py",payload_raw)
    source_manifest={"schema":"hepta.hcsn.r17.payload-source-inventory.v1",
        "request_id":REQUEST,"files":pins,"source_manifest_sha256":SOURCE_MANIFEST_SHA,
        "runner_manifest_sha256":RUNNER_MANIFEST_SHA,"ordinary_inputs":[]}
    put(dest/"PAYLOAD_SOURCE_MANIFEST.json",body(source_manifest))
    artifacts=["R17_ARTIFACT_%02d.zip"%i for i in range(12)]
    artifacts.extend(("R17_RECEIPT.json","R17_BOOTSTRAP_RECEIPT.json"))
    result.update(provider=args.provider,payload=identity(payload_raw),
        payload_source_manifest=identity(read(dest/"PAYLOAD_SOURCE_MANIFEST.json",65536)),
        source_pins=pins,user_artifacts=artifacts,user_artifact_count=14,
        reserved_artifacts_added_by_provider=[],expected_collected_artifact_count=14,
        formal_profile="public-ml-600s-work1g-art32m-v1" if args.provider=="colab" else None,
        requested_formal_timeout_seconds=120,public_profile_timeout_maximum=600
            if args.provider=="colab" else None,
        ordinary_input_count=0,whole_owned_seconds=120,complete_science_seconds=60,
        plain_source_limit=SOURCE_MAX,compressed_source=False,network_fetch_required=False,
        same_pid_exec=True,original_entry_clock_preserved=True)
    result["source_postflight"]=[]
    for relative,pin in pins.items():
        row={"path":relative,"status":"started"};result["source_postflight"].append(row)
        actual=identity(read(repo/relative,pin["bytes"]));row["actual"]=actual
        need(actual==pin,"Preparation source unchanged");row["status"]="completed"
    for name,text in (("bootstrap_prefix.py.txt",BOOTSTRAP_PREFIX),
                      ("bootstrap_suffix.py.txt",BOOTSTRAP_SUFFIX)):
        need(read(repo/(runner_root+name),65536)==text.encode("utf-8"),"Template postflight")
    need(identity(read(dest/"R17_PAYLOAD.py",SOURCE_MAX))==result["payload"],"Full plain payload byte readback")
    need(not any(n.startswith("r17_qualified_") or n=="numpy" for n in sys.modules),
        "No scientific imports during build")
    result.update(status="completed",acceptance=True)
    checkpoint(dest,result)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True)
    parser.add_argument("--destination",required=True)
    parser.add_argument("--provider",choices=("colab","rog"),required=True)
    args=parser.parse_args()
    result={"schema":"hepta.hcsn.r17.plain-source-build.v1","request_id":REQUEST,
        "execution_id":str(uuid4()),"status":"started","acceptance":False,
        "source_reads":[],"new_scientific_calls":0,"model_source_imports":0,
        "wrapper_runtime_executions":0,"bootstrap_runtime_executions":0,
        "child_processes_started":0,"ordinary_input_count":0,"timings":{},
        "failures":[],"resources":{"affinity":sorted(os.sched_getaffinity(0)),
            "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
            "CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "CORE":list(resource.getrlimit(resource.RLIMIT_CORE))},
        "python":sys.version}
    try:build(args,result)
    except BaseException as error:
        result.update(status="failed",acceptance=False)
        result["failures"].append({"type":type(error).__name__,"message":str(error),
            "traceback":traceback.format_exc()})
        if "destination" in result:
            try:checkpoint(Path(result["destination"]),result)
            except BaseException as save_error:result["receipt_error"]=repr(save_error)
    result["elapsed_seconds"]=time.monotonic()-START
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    return 0 if result["acceptance"] else 2
if __name__=="__main__":raise SystemExit(main())
