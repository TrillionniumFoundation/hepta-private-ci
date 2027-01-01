"""Prepare one plain-source payload and one complete ordinary input; no science."""
import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.signal(signal.SIGTERM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})
signal.setitimer(signal.ITIMER_REAL,25)
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_CPU,(20,23))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import argparse,ast,hashlib,json,stat,traceback
from pathlib import Path
from uuid import uuid4
DIRECTORY="tools/hcsn/ctmc_uniform_arithmetic_20261231_r16"
REQUEST="hcsn-ctmc-uniform-arithmetic-r16-20261231-v1"
BASE="/home/qian-qi/work/hcsn-audit-3c210f35677b"
SOURCE_MANIFEST_SHA="d393776a3b3eb8752e92d2d41a5227745992ba3cbc03893a772c85ae99179ee4"
RUNNER_MANIFEST_SHA="3f45f2f5bddce1cc98a35bd089cee2063849b97313ee0d68dee445b183a1f1d6"
INPUT_NAME="R10_RESULTS.json"
INPUT_PIN={"bytes":3738658,"sha256":"961301cf881eb132a0588cf6a1481eac84b77ac68d96ffa0db95facf498e4221"}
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

BOOTSTRAP_PREFIX="\"\"\"R16 plain-source bootstrap: one process, same-PID exec, no numerical imports.\"\"\"\nimport os,sys,time,signal,resource\nENTRY=time.monotonic()\nsignal.signal(signal.SIGALRM,signal.SIG_DFL)\nsignal.signal(signal.SIGTERM,signal.SIG_DFL)\nsignal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})\nsignal.setitimer(signal.ITIMER_REAL,60)\nresource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))\nresource.setrlimit(resource.RLIMIT_CPU,(45,50))\nresource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))\nresource.setrlimit(resource.RLIMIT_CORE,(0,0))\nCPU=min(os.sched_getaffinity(0))\nos.sched_setaffinity(0,{CPU})\nos.environ[\"HCSN_R16_CPU\"]=str(CPU)\nos.environ[\"HCSN_R16_ENTRY_MONOTONIC\"]=repr(ENTRY)\nfor key in (\"OMP_NUM_THREADS\",\"MKL_NUM_THREADS\",\"OPENBLAS_NUM_THREADS\",\"NUMEXPR_NUM_THREADS\"):\n    os.environ[key]=\"1\"\nimport hashlib,json,stat,traceback,zipfile\nfrom pathlib import Path\nfrom uuid import uuid4\ndef need(value,message):\n    if not value:raise RuntimeError(message)\ndef elapsed():return time.monotonic()-ENTRY\ndef deadline():need(elapsed()<60,\"Original bootstrap sixty-second deadline\")\ndef digest(raw):return hashlib.sha256(raw).hexdigest()\ndef identity(raw):return {\"bytes\":len(raw),\"sha256\":digest(raw)}\ndef read(path,cap):\n    path=Path(path)\n    need(path.is_absolute() and path.is_file() and not path.is_symlink(),\"Absolute regular source/input\")\n    for parent in path.parents:need(not parent.is_symlink(),\"No symlink parent\")\n    a=path.stat()\n    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,\"Bounded single-link input\")\n    raw=path.read_bytes();b=path.stat()\n    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns)\n        and len(raw)==b.st_size,\"Stable full read\")\n    deadline();return raw\ndef syncdir(path):\n    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)\n    try:os.fsync(fd)\n    finally:os.close(fd)\ndef put(path,raw):\n    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)\n    with path.open(\"xb\") as out:\n        need(out.write(raw)==len(raw),\"Full exclusive source write\");out.flush();os.fsync(out.fileno())\n    syncdir(path.parent);need(read(path,len(raw))==raw,\"Full written source readback\")\ndef snapshot(path,value):\n    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+\"\\n\").encode()\n    need(len(raw)<=128<<10,\"Bootstrap metadata cap\")\n    temporary=path.with_name(path.name+\".pending\")\n    put(temporary,raw);os.replace(temporary,path);syncdir(path.parent)\n    need(read(path,len(raw))==raw,\"Bootstrap receipt readback\")\n"
BOOTSTRAP_SUFFIX="\nCWD=Path.cwd().resolve(strict=True)\nRECEIPT=CWD/\"R16_BOOTSTRAP_RECEIPT.json\"\nneed(not RECEIPT.exists(),\"Existing bootstrap receipt: recover original request\")\nneed(PROVIDER in {\"hepta-runtime-colab-private-cpu600\",\"hepta-runtime-rog-cpu\"},\"Frozen provider\")\nPARENT=CWD if PROVIDER==\"hepta-runtime-colab-private-cpu600\" else Path(BASE)\nPACKAGE=PARENT/(REQUEST+\"-bootstrap\")\nboot={\"schema\":\"hepta.hcsn.r16.same-pid-bootstrap.v1\",\"request_id\":REQUEST,\n    \"bootstrap_execution_id\":str(uuid4()),\"provider\":PROVIDER,\"status\":\"started\",\n    \"entry_monotonic\":ENTRY,\"pid\":os.getpid(),\"ppid\":os.getppid(),\"child_processes_started\":0,\n    \"scientific_source_imports\":0,\"new_numeric_calls\":0,\"exec_attempted\":False,\"files\":[],\n    \"writes_attempted\":0,\"writes_completed\":0,\"failures\":[],\n    \"runtime\":{\"python\":sys.version,\"sys_platform\":sys.platform,\n        \"uname\":dict(zip((\"sysname\",\"nodename\",\"release\",\"version\",\"machine\"),os.uname()))}}\nowned=False\ntry:\n    need(PARENT.is_dir() and PARENT.resolve(strict=True)==PARENT,\"Canonical parent\")\n    if PROVIDER==\"hepta-runtime-colab-private-cpu600\":\n        need(str(CWD).startswith(\"/content/\"),\"Formal Colab working directory\")\n        inputs=Path(os.environ[\"HEPTA_PRIVATE_INPUT_ROOT\"]).resolve(strict=True)\n    else:\n        need(CPU==0 and PARENT==Path(BASE) and PARENT in CWD.parents,\"ROG owned path and CPU0\")\n        inputs=Path(FALLBACK_INPUT_ROOT).resolve(strict=True)\n        need(PARENT in inputs.parents,\"Persistent ordinary ROG input\")\n    need(not PACKAGE.exists(),\"Existing request package: no replay\")\n    PACKAGE.mkdir(mode=0o700);owned=True\n    snapshot(PACKAGE/\"BOOTSTRAP_STARTED.json\",boot);snapshot(RECEIPT,boot)\n    payload_path=Path(__file__).resolve(strict=True)\n    payload_raw=read(payload_path,262144)\n    boot[\"payload\"]={\"path\":str(payload_path),**identity(payload_raw)}\n    input_path=inputs/INPUT_NAME\n    original=read(input_path,INPUT_PIN[\"bytes\"])\n    boot[\"ordinary_input\"]={\"path\":str(input_path),**identity(original)}\n    need(identity(original)==INPUT_PIN,\"Whole original R10 ordinary input\")\n    if PROVIDER==\"hepta-runtime-colab-private-cpu600\":\n        att_path=Path(os.environ[\"HEPTA_PRIVATE_INPUT_ATTESTATION\"]).resolve(strict=True)\n        process_path=att_path.with_name(\"hepta-process-resources.json\")\n        att_raw=read(att_path,65536);process_raw=read(process_path,65536)\n        att=json.loads(att_raw);process=json.loads(process_raw)\n        need(att[\"schema\"]==\"hepta-colab-private-input-attestation-cpu600-v1\"\n            and att[\"router_binding\"][\"task_id\"]==REQUEST\n            and att[\"all_file_bytes_verified_before_child\"] is True\n            and att[\"total_bytes\"]==INPUT_PIN[\"bytes\"] and len(att[\"files\"])==1,\n            \"Formal complete one-file input contract\")\n        inventory={row[\"name\"]:{\"bytes\":row[\"bytes\"],\"sha256\":row[\"sha256\"]} for row in att[\"files\"]}\n        need(inventory=={INPUT_NAME:INPUT_PIN},\"Exact authenticated input\")\n        need(process[\"schema\"]==\"hepta-colab-private-process-resource-cpu600-v1\"\n            and process[\"code_sha256\"]==digest(payload_raw)\n            and process[\"identity\"]=={key:att[key] for key in\n                (\"job_id\",\"payload_sha256\",\"endpoint\",\"kernel_id\",\"session_id\")},\n            \"Formal payload/input/process binding\")\n        boot[\"platform\"]={\"input_attestation\":identity(att_raw),\"process_attestation\":identity(process_raw),\n            \"job_id\":att[\"job_id\"],\"router_binding\":att[\"router_binding\"],\n            \"system_artifacts_are_added_by_provider\":True}\n    else:\n        boot[\"platform\"]={\"colab_attestation_claimed\":False}\n    source_root=PACKAGE/\"repo\";source_root.mkdir(mode=0o700)\n    need(set(FILES)==set(SOURCE_PINS) and len(FILES)==11,\"Eleven fixed materialized files\")\n    for relative,text in FILES.items():\n        path=Path(relative)\n        need(not path.is_absolute() and \"..\" not in path.parts,\"Relative source namespace\")\n        raw=text.encode(\"utf-8\")\n        row={\"path\":relative,\"status\":\"started\",\"expected\":SOURCE_PINS[relative]}\n        boot[\"files\"].append(row);boot[\"writes_attempted\"]+=1;snapshot(RECEIPT,boot)\n        need(identity(raw)==SOURCE_PINS[relative],\"Plain embedded source identity\")\n        put(source_root/path,raw)\n        row.update(status=\"completed\",actual=identity(raw));boot[\"writes_completed\"]+=1\n        snapshot(RECEIPT,boot)\n    need(identity(read(input_path,INPUT_PIN[\"bytes\"]))==INPUT_PIN,\"Input unchanged before exec\")\n    for relative,pin in SOURCE_PINS.items():\n        need(identity(read(source_root/relative,pin[\"bytes\"]))==pin,\"All materialized source postflight\")\n    need(not any(n==\"tools\" or n.startswith(\"tools.hcsn\") or n==\"numpy\" for n in sys.modules),\n        \"No scientific import before exec\")\n    boot[\"resources\"]={\"affinity\":sorted(os.sched_getaffinity(0)),\n        \"AS\":list(resource.getrlimit(resource.RLIMIT_AS)),\"CPU\":list(resource.getrlimit(resource.RLIMIT_CPU)),\n        \"FSIZE\":list(resource.getrlimit(resource.RLIMIT_FSIZE)),\n        \"blocked_signals\":sorted(int(s) for s in signal.pthread_sigmask(signal.SIG_BLOCK,set())),\n        \"remaining_alarm\":list(signal.getitimer(signal.ITIMER_REAL))}\n    need(boot[\"resources\"][\"affinity\"]==[CPU] and boot[\"resources\"][\"AS\"]==[192<<20,192<<20]\n        and boot[\"resources\"][\"CPU\"]==[45,50] and boot[\"resources\"][\"FSIZE\"]==[4<<20,4<<20],\n        \"Actual bootstrap resource limits\")\n    need(int(signal.SIGALRM) not in boot[\"resources\"][\"blocked_signals\"]\n        and int(signal.SIGTERM) not in boot[\"resources\"][\"blocked_signals\"]\n        and signal.getsignal(signal.SIGALRM)==signal.SIG_DFL\n        and signal.getsignal(signal.SIGTERM)==signal.SIG_DFL,\"Default unblocked termination\")\n    wrapper=source_root/DIRECTORY/\"runner/run_isolated.py\"\n    executable=Path(sys.executable)\n    need(executable.is_absolute() and executable.is_file(),\"Absolute interpreter\")\n    argv=[str(executable),\"-I\",\"-B\",str(wrapper),\"--source-root\",str(source_root),\n        \"--input\",str(input_path),\"--work-parent\",str(PARENT),\"--artifacts\",str(CWD),\n        \"--provider\",PROVIDER,\"--runner-manifest-sha\",RUNNER_MANIFEST_SHA]\n    if PROVIDER==\"hepta-runtime-colab-private-cpu600\":argv.extend((\"--payload-path\",str(payload_path)))\n    boot.update(status=\"exec_intent_persisted\",exec_attempted=True,exec_argv=argv,\n        preparation_seconds=elapsed(),same_pid_exec=True,original_clock_preserved=True,\n        wrapper_terminal_and_collection_still_required=True)\n    snapshot(PACKAGE/\"BOOTSTRAP_READY.json\",boot);snapshot(RECEIPT,boot)\n    deadline()\n    signal.setitimer(signal.ITIMER_REAL,60-elapsed())\n    os.execv(str(executable),argv)\nexcept BaseException as error:\n    boot.update(status=\"failed\",elapsed_seconds=elapsed())\n    boot[\"failures\"].append({\"type\":type(error).__name__,\"message\":str(error),\n        \"traceback\":traceback.format_exc()})\n    try:\n        if owned:snapshot(PACKAGE/\"BOOTSTRAP_FAILURE.json\",boot)\n        snapshot(RECEIPT,boot)\n        for i in range(12):\n            part=CWD/(\"R16_ARTIFACT_%02d.zip\"%i)\n            if not part.exists():\n                with zipfile.ZipFile(part,\"x\",compression=zipfile.ZIP_STORED):pass\n        final=CWD/\"R16_RECEIPT.json\"\n        if not final.exists():\n            snapshot(final,{\"request_id\":REQUEST,\"status\":\"bootstrap_failed\",\"acceptance\":False,\n                \"entry_attempted\":False,\"same_pid_exec_returned_error\":boot[\"exec_attempted\"],\n                \"bootstrap_execution_id\":boot[\"bootstrap_execution_id\"]})\n    except BaseException as save_error:\n        boot[\"failure_record_error\"]=repr(save_error)\n    print(json.dumps({\"request_id\":REQUEST,\"status\":\"bootstrap_failed\",\"acceptance\":False,\n        \"elapsed_seconds\":elapsed(),\"child_processes_started\":0,\n        \"record_failure\":boot.get(\"failure_record_error\")},sort_keys=True),flush=True)\n    raise\n"

def build(args,result):
    repo=Path(args.source_root).resolve(strict=True)
    original_input=Path(args.input).resolve(strict=True)
    dest=Path(args.destination).absolute()
    need(dest.parent.resolve(strict=True)==dest.parent,"Canonical existing material parent")
    need(not dest.exists(),"Existing material directory: recover, do not repeat")
    free=os.statvfs(dest.parent)
    need(free.f_bavail*free.f_frsize>=16<<20,"16 MiB preparation capacity")
    dest.mkdir(mode=0o700);result["destination"]=str(dest)
    checkpoint(dest,result);(dest/"inputs").mkdir(mode=0o700)
    files={};pins={}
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
    need(digest(manifest_raw)==SOURCE_MANIFEST_SHA,"Seven-source immutable manifest")
    manifest=json.loads(manifest_raw)
    need(manifest["schema"]=="hepta.hcsn.r16.source-manifest.v1"
        and manifest["request_id"]==REQUEST and len(manifest["files"])==7,"Seven-source schema")
    for row in manifest["files"]:source(row["path"],{"bytes":row["bytes"],"sha256":row["sha256"]})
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
    need(len(files)==11,"Eleven payload source/manifest/doc files")
    row={"path":str(original_input),"status":"started","expected":INPUT_PIN}
    result["input"]=row;checkpoint(dest,result)
    original=read(original_input,INPUT_PIN["bytes"]);row["actual"]=identity(original)
    need(row["actual"]==INPUT_PIN,"Complete frozen R10 input")
    row["copy_status"]="started";checkpoint(dest,result)
    put(dest/"inputs"/INPUT_NAME,original)
    row.update(status="completed",copy_status="completed",copy=str(dest/"inputs"/INPUT_NAME))
    declaration={"schema":"hepta-private-input-manifest-v1","owning_task":REQUEST,
        "is_private":True,"license_name":"Private-Research","total_bytes":INPUT_PIN["bytes"],
        "files":[{"name":INPUT_NAME,"path":str(dest/"inputs"/INPUT_NAME),**INPUT_PIN}]}
    need(INPUT_PIN["bytes"]<=4<<20 and declaration["total_bytes"]<=8<<20,
        "Complete ordinary input fits formal per-file and total limits")
    put(dest/"PRIVATE_INPUT_MANIFEST.json",body(declaration));checkpoint(dest,result)
    provider={"colab_cpu600":"hepta-runtime-colab-private-cpu600",
        "rog_fallback":"hepta-runtime-rog-cpu"}[args.provider]
    fallback=str(dest/"inputs") if args.provider=="rog_fallback" else ""
    if fallback:need(Path(BASE) in dest.parents,"Persistent ROG material path")
    assignments={"REQUEST":REQUEST,"DIRECTORY":DIRECTORY,"BASE":BASE,"PROVIDER":provider,
        "FALLBACK_INPUT_ROOT":fallback,"INPUT_NAME":INPUT_NAME,"INPUT_PIN":INPUT_PIN,
        "SOURCE_PINS":pins,"RUNNER_MANIFEST_SHA":RUNNER_MANIFEST_SHA,"FILES":files}
    payload=BOOTSTRAP_PREFIX+"\n"
    for name,value in assignments.items():payload+=name+"="+repr(value)+"\n"
    payload+=BOOTSTRAP_SUFFIX
    payload_raw=payload.encode("utf-8")
    need(len(payload_raw)<=SOURCE_MAX,"Formal plain source 256 KiB limit")
    result["payload_ast"]={"status":"started"};checkpoint(dest,result)
    ast.parse(payload,filename="R16_PAYLOAD.py")
    result["payload_ast"].update(status="completed",calls=1)
    put(dest/"R16_PAYLOAD.py",payload_raw)
    source_manifest={"schema":"hepta.hcsn.r16.payload-source-inventory.v1",
        "request_id":REQUEST,"files":pins,"source_manifest_sha256":SOURCE_MANIFEST_SHA,
        "runner_manifest_sha256":RUNNER_MANIFEST_SHA,"ordinary_input":INPUT_PIN}
    put(dest/"PAYLOAD_SOURCE_MANIFEST.json",body(source_manifest))
    artifacts=["R16_ARTIFACT_%02d.zip"%i for i in range(12)]
    artifacts.extend(("R16_RECEIPT.json","R16_BOOTSTRAP_RECEIPT.json"))
    result.update(provider=provider,payload=identity(payload_raw),
        private_input_manifest=identity(read(dest/"PRIVATE_INPUT_MANIFEST.json",65536)),
        payload_source_manifest=identity(read(dest/"PAYLOAD_SOURCE_MANIFEST.json",65536)),
        source_pins=pins,user_artifacts=artifacts,user_artifact_count=14,
        reserved_artifacts_added_by_provider=["hepta-input-attestation.json","hepta-process-resources.json"]
            if args.provider=="colab_cpu600" else [],
        combined_colab_artifact_count=16 if args.provider=="colab_cpu600" else None,
        formal_profile="private-ml-cpu600-as16g-art96m-v1" if args.provider=="colab_cpu600" else None,
        formal_wall_seconds=600 if args.provider=="colab_cpu600" else None,
        whole_owned_seconds=60,plain_source_limit=SOURCE_MAX,
        compressed_source=False,input_embedded_in_source=False,network_fetch_required=False,
        same_pid_exec=True,original_entry_clock_preserved=True)
    result["source_postflight"]=[]
    for relative,pin in pins.items():
        row={"path":relative,"status":"started"};result["source_postflight"].append(row)
        actual=identity(read(repo/relative,pin["bytes"]));row["actual"]=actual
        need(actual==pin,"Preparation source unchanged")
        row["status"]="completed"
    need(identity(read(original_input,INPUT_PIN["bytes"]))==INPUT_PIN,"Original input unchanged")
    need(identity(read(dest/"inputs"/INPUT_NAME,INPUT_PIN["bytes"]))==INPUT_PIN,"Copied input unchanged")
    need(identity(read(dest/"R16_PAYLOAD.py",SOURCE_MAX))==result["payload"],"Full plain payload readback")
    result.update(status="completed",acceptance=True)
    checkpoint(dest,result)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True);parser.add_argument("--input",required=True)
    parser.add_argument("--destination",required=True)
    parser.add_argument("--provider",choices=("colab_cpu600","rog_fallback"),required=True)
    args=parser.parse_args()
    result={"schema":"hepta.hcsn.r16.plain-source-build.v1","request_id":REQUEST,
        "execution_id":str(uuid4()),"status":"started","acceptance":False,
        "source_reads":[],"new_scientific_calls":0,"model_source_imports":0,
        "wrapper_runtime_executions":0,"bootstrap_runtime_executions":0,"child_processes_started":0,
        "failures":[],"resources":{"affinity":sorted(os.sched_getaffinity(0)),
            "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
            "CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE))},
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
