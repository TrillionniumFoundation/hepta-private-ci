"""Build plain source and four ordinary private CPU600 inputs; no science."""
import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,25)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import argparse,ast,hashlib,json,stat,uuid
from pathlib import Path
DIRECTORY="tools/hcsn/parameter_taylor_field_20261231_r14"
REQUEST="hcsn-r14-parameter-field-20261231-v1"
SCIENCE_COMMIT="28e6a28054dbdcdb446c5d527f0d41247f6f9549"
SCIENCE_MANIFEST_SHA="c4d10f4cc6e05eb609cb0d80ffdd3ba49b636cf58f1885f275f33edc632415ef"
WRAPPER_SHA="58cc040e44ec2c13a7f7f8f7645b595820c2d5bbada335f84ead4e5afd7c7a18"
SOURCE_MAX=262144
def need(v,m):
    if not v:raise ValueError(m)
def digest(body):return hashlib.sha256(body).hexdigest()
def identity(body):return {"bytes":len(body),"sha256":digest(body)}
def read(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),"Regular file")
    st=path.stat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Single regular file")
    for parent in path.parents:need(not parent.is_symlink(),"No symlink path")
    return path.read_bytes()
def put(path,body):
    path=Path(path)
    with path.open("xb") as stream:
        need(stream.write(body)==len(body),"Full source/data write")
        stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600)
    need(read(path)==body,"Exact local readback")
def json_body(value):return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()

BOOTSTRAP_PREFIX=r'''import os,sys,time,signal,resource
ENTRY=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,420)
hard=resource.getrlimit(resource.RLIMIT_AS)[1]
if hard!=resource.RLIM_INFINITY and hard<768*(1<<20):
    raise RuntimeError("Profile AS cannot admit owned worker")
resource.setrlimit(resource.RLIMIT_AS,(256*(1<<20),hard))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
cpu=min(os.sched_getaffinity(0))
os.sched_setaffinity(0,{cpu})
os.environ["HCSN_R14_CPU"]=str(cpu)
os.environ["HCSN_R14_ENTRY_MONOTONIC"]=repr(ENTRY)
import hashlib,json,runpy,stat,traceback,uuid,zipfile
from pathlib import Path
def need(v,m):
    if not v:raise RuntimeError(m)
def digest(body):return hashlib.sha256(body).hexdigest()
def identity(path):
    raw=Path(path).read_bytes()
    return {"bytes":len(raw),"sha256":digest(raw)}
def put(path,body):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        need(stream.write(body)==len(body),"Full package write")
        stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600)
    need(path.read_bytes()==body,"Package exact readback")
def write(path,value):
    put(path,(json.dumps(value,sort_keys=True,indent=2)+"\n").encode())
'''
BOOTSTRAP_SUFFIX=r'''
CWD=Path.cwd().resolve()
bootstrap_receipt=CWD/"R14_BOOTSTRAP_RECEIPT.json"
need(not bootstrap_receipt.exists(),"Existing bootstrap receipt: recover prior request")
def sync_receipt(value):
    temporary=bootstrap_receipt.with_name(bootstrap_receipt.name+".pending")
    body=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    need(len(body)<=128*1024,"Bootstrap receipt metadata budget")
    put(temporary,body)
    os.replace(temporary,bootstrap_receipt)
package=CWD/("hcsn-r14-owned-"+REQUEST_ID)
need(not package.exists(),"Existing logical request: recover, do not replay")
package.mkdir(mode=0o700)
boot={"request_id":REQUEST_ID,"execution_id":str(uuid.uuid4()),"provider":PROVIDER,
      "status":"started","bootstrap_scientific_calls":0,"entry_monotonic":ENTRY,"files":[]}
write(package/"BOOTSTRAP_STARTED.json",boot)
sync_receipt(boot)
try:
    if PROVIDER=="HeptaRuntime Colab private CPU600":
        need(str(CWD).startswith("/content/"),"Formal Colab work root")
        inputs=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
        att_path=Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).resolve()
        need(att_path.stat().st_size<=65536,"Formal input attestation size")
        att=json.loads(att_path.read_bytes())
        receipt_path=att_path.with_name("hepta-process-resources.json")
        need(receipt_path.stat().st_size<=65536,"Formal process attestation size")
        process=json.loads(receipt_path.read_bytes())
        need(att["schema"]=="hepta-colab-private-input-attestation-cpu600-v1"
            and att["router_binding"]["task_id"]==REQUEST_ID
            and att["all_file_bytes_verified_before_child"] is True
            and att["total_bytes"]==1790802,"Formal ordinary-input attestation")
        inventory={row["name"]:{"bytes":row["bytes"],"sha256":row["sha256"]} for row in att["files"]}
        need(inventory==INPUT_PINS,"Exact formal input inventory")
        need(process["schema"]=="hepta-colab-private-process-resource-cpu600-v1"
            and process["code_sha256"]==digest(Path(__file__).read_bytes())
            and process["identity"]=={k:att[k] for k in
                ("job_id","payload_sha256","endpoint","kernel_id","session_id")},
            "Platform source/process/input binding")
        boot["platform_attestations"]={"input":identity(att_path),"process":identity(receipt_path),
            "job_id":att["job_id"],"router_binding":att["router_binding"],
            "formal_profile":process["profile"],"actual_profile_limits":process["actual_rlimits"]}
    else:
        need(PROVIDER=="HeptaRuntime ROG CPU fallback","Registered provider label")
        inputs=Path(FALLBACK_INPUT_ROOT).resolve()
        need(str(CWD).startswith("/home/qian-qi/work/hcsn-audit-3c210f35677b/")
            and str(inputs).startswith("/home/qian-qi/work/hcsn-audit-3c210f35677b/"),
            "Owned persistent ROG paths")
        boot["platform_attestations"]={"status":"ROG fallback; no Colab attestation claimed"}
    need(inputs.is_dir() and not inputs.is_symlink(),"Ordinary input directory")
    for name,pin in INPUT_PINS.items():
        path=inputs/name
        need(path.is_file() and not path.is_symlink() and identity(path)==pin,"Ordinary input SHA")
    root=package/"source";root.mkdir()
    for relative,text in FILES.items():
        path=Path(relative)
        need(not path.is_absolute() and ".." not in path.parts,"Source relative namespace")
        body=text.encode();put(root/path,body)
        boot["files"].append({"path":relative,"bytes":len(body),"sha256":digest(body)})
    boot["status"]="source_and_inputs_ready"
    boot["preparation_seconds"]=time.monotonic()-ENTRY
    write(package/"BOOTSTRAP_READY.json",boot)
    sync_receipt(boot)
    wrapper=root/DIRECTORY/"run_isolated.py"
    sys.argv=[str(wrapper),"--root",str(root),"--inputs",str(inputs),
        "--work",str(package/"run"),"--artifacts",str(CWD),"--provider",PROVIDER,
        "--execution-manifest-sha",EXECUTION_MANIFEST_SHA]
    boot["wrapper_invoked"]=True
    sync_receipt(boot)
    runpy.run_path(str(wrapper),run_name="__main__")
except SystemExit as error:
    boot.update(status="wrapper_returned",wrapper_exit_code=error.code,
                entry_elapsed=time.monotonic()-ENTRY)
    sync_receipt(boot)
    raise
except BaseException as error:
    boot.update(status="failed",failure={"type":type(error).__name__,"message":str(error),
        "traceback":traceback.format_exc()},entry_elapsed=time.monotonic()-ENTRY)
    write(package/"BOOTSTRAP_FAILURE.json",boot)
    sync_receipt(boot)
    for i in range(12):
        artifact=CWD/("R14_ARTIFACT_%02d.zip"%i)
        if not artifact.exists():
            with zipfile.ZipFile(artifact,"x",compression=zipfile.ZIP_STORED):pass
    if not (CWD/"R14_RECEIPT.json").exists():
        write(CWD/"R14_RECEIPT.json",{"request_id":REQUEST_ID,"science_accepted":False,
            "status":"bootstrap_failure","worker_state":"unknown if wrapper_invoked, otherwise not launched by bootstrap",
            "wrapper_invoked":boot.get("wrapper_invoked",False)})
    print(json.dumps({"request_id":REQUEST_ID,"accepted":False,"scope":"bootstrap failure",
                      "message":str(error)},sort_keys=True),flush=True)
    raise
'''

def build(args,result,checkpoint):
    root=Path(args.source_root).resolve();input_root=Path(args.input_root).resolve()
    dest=Path(args.destination).resolve()
    need(not dest.exists(),"Exclusive payload build directory; recover old identity")
    need(os.statvfs(dest.parent).f_bavail*os.statvfs(dest.parent).f_frsize>=5*(1<<20),
         "Five MiB free before ordinary input preparation")
    dest.mkdir(mode=0o700);(dest/"inputs").mkdir(mode=0o700)
    result["destination"]=str(dest);checkpoint(dest)
    smraw=read(root/DIRECTORY/"SCIENCE_SOURCE_MANIFEST.json")
    need(digest(smraw)==SCIENCE_MANIFEST_SHA,"Fixed science manifest")
    science=json.loads(smraw)
    files={};source_pins={}
    for name,pin in science["sources"].items():
        relative=DIRECTORY+"/"+name;raw=read(root/relative)
        result["source_read_attempts"]+=1
        need(identity(raw)==pin,"Frozen science source "+name)
        ast.parse(raw.decode(),filename=relative)
        files[relative]=raw.decode();source_pins[relative]=pin
        result["source_reads_completed"]+=1
    raw=read(root/DIRECTORY/"run_isolated.py")
    need(digest(raw)==WRAPPER_SHA,"Frozen isolated wrapper")
    ast.parse(raw.decode(),filename="run_isolated.py")
    files[DIRECTORY+"/run_isolated.py"]=raw.decode()
    source_pins[DIRECTORY+"/run_isolated.py"]=identity(raw)
    files[DIRECTORY+"/SCIENCE_SOURCE_MANIFEST.json"]=smraw.decode()
    source_pins[DIRECTORY+"/SCIENCE_SOURCE_MANIFEST.json"]=identity(smraw)
    execution={"schema":"hepta.hcsn.r14.execution-sources.v1","request_id":REQUEST,
               "science_commit":SCIENCE_COMMIT,"files":source_pins,
               "ordinary_input_pins":science["inputs"],"numeric_dependencies":[]}
    execution_raw=json_body(execution)
    files[DIRECTORY+"/EXECUTION_SOURCE_MANIFEST.json"]=execution_raw.decode()
    declaration={"schema":"hepta-private-input-manifest-v1","owning_task":REQUEST,
        "is_private":True,"license_name":"Private-Research","total_bytes":0,"files":[]}
    for name,pin in science["inputs"].items():
        row={"name":name,"status":"reading","input":str(input_root/name)}
        result["inputs"].append(row);result["input_read_attempts"]+=1;checkpoint(dest)
        raw=read(input_root/name)
        row.update(observed=identity(raw),status="read")
        need(row["observed"]==pin,"Frozen ordinary input "+name)
        target=dest/"inputs"/name
        result["input_write_attempts"]+=1;checkpoint(dest)
        put(target,raw)
        result["input_writes_completed"]+=1;result["input_bytes_copied"]+=len(raw)
        row.update(output=str(target),status="copied_readback")
        declaration["files"].append({"name":name,"path":str(target),**pin})
        declaration["total_bytes"]+=len(raw);checkpoint(dest)
    need(len(declaration["files"])==4 and declaration["total_bytes"]==1790802,"Four complete ordinary inputs")
    need(all(row["bytes"]<=4*(1<<20) for row in declaration["files"])
         and declaration["total_bytes"]<=8*(1<<20),"Official private CPU600 ordinary input budget")
    put(dest/"PRIVATE_INPUT_MANIFEST.json",json_body(declaration))
    provider=("HeptaRuntime Colab private CPU600" if args.provider=="colab_cpu600"
              else "HeptaRuntime ROG CPU fallback")
    fallback=str((dest/"inputs").resolve()) if args.provider=="rog_fallback" else ""
    if fallback:
        need(str(dest).startswith("/home/qian-qi/work/hcsn-audit-3c210f35677b/"),
             "ROG fallback build must bind owned persistent path")
    assignments={"REQUEST_ID":REQUEST,"DIRECTORY":DIRECTORY,"PROVIDER":provider,
        "FALLBACK_INPUT_ROOT":fallback,"EXECUTION_MANIFEST_SHA":digest(execution_raw),
        "INPUT_PINS":science["inputs"],"FILES":files}
    source=BOOTSTRAP_PREFIX+"\n"
    for name,value in assignments.items():
        source+=name+"="+repr(value)+"\n"
    source+=BOOTSTRAP_SUFFIX
    body=source.encode()
    need(len(body)<=SOURCE_MAX,"Plain source exceeds formal source budget")
    ast.parse(source,filename="R14_PAYLOAD.py")
    put(dest/"R14_PAYLOAD.py",body)
    put(dest/"EXECUTION_SOURCE_MANIFEST.json",execution_raw)
    artifacts=["R14_ARTIFACT_%02d.zip"%i for i in range(12)]
    artifacts+=["R14_RECEIPT.json","R14_BOOTSTRAP_RECEIPT.json"]
    if args.provider=="colab_cpu600":
        artifacts+=["hepta-input-attestation.json","hepta-process-resources.json"]
    result.update(provider=provider,payload=identity(body),
        private_input_manifest=identity(read(dest/"PRIVATE_INPUT_MANIFEST.json")),
        execution_manifest=identity(execution_raw),ordinary_input_total=1790802,
        sources=source_pins,artifacts=artifacts,artifact_count=len(artifacts),
        formal_input_schema="hepta-colab-private-inputs-cpu600-v1",
        plan_timeout=600,profile="private-ml-cpu600-as16g-art96m-v1",
        source_limit=SOURCE_MAX,contains_compressed_source=False,downloads_required=False,
        parameter_fields_created=0,coefficient_fields_created=0,new_ODE=0)
    after={relative:identity(read(root/relative)) for relative in source_pins}
    need(after==source_pins,"Build source postflight")
    for row in result["inputs"]:
        need(identity(read(row["input"]))==row["observed"],"Input source postflight")
    result.update(status="completed",accepted=True,source_input_unchanged=True)
    checkpoint(dest)
    return dest
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True);parser.add_argument("--input-root",required=True)
    parser.add_argument("--destination",required=True)
    parser.add_argument("--provider",choices=("colab_cpu600","rog_fallback"),required=True)
    args=parser.parse_args()
    result={"schema":"hepta.hcsn.r14.payload-build.v1","execution_id":str(uuid.uuid4()),
        "request_id":REQUEST,"status":"started","accepted":False,"inputs":[],
        "source_read_attempts":0,"source_reads_completed":0,"input_read_attempts":0,
        "input_write_attempts":0,"input_writes_completed":0,"input_bytes_copied":0,
        "new_ODE":0,"new_model_imports":0,"wrapper_runtime_executions":0}
    def checkpoint(dest):
        result["elapsed_seconds"]=time.monotonic()-START
        result["resources"]={"affinity":sorted(os.sched_getaffinity(0)),
            "rlimit_as":resource.getrlimit(resource.RLIMIT_AS),
            "max_rss":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        path=dest/"BUILD_RECEIPT.json";temporary=dest/"BUILD_RECEIPT.json.pending"
        put(temporary,json_body(result));os.replace(temporary,path)
    try:
        dest=build(args,result,checkpoint)
    except BaseException as error:
        result.update(status="failed",accepted=False,failure={"type":type(error).__name__,"message":str(error)})
        dest=Path(args.destination).resolve()
        if result.get("destination")==str(dest) and dest.is_dir():
            try:checkpoint(dest)
            except BaseException:pass
        print(json.dumps(result,sort_keys=True),flush=True)
        return 2
    print(json.dumps({"accepted":True,"request_id":REQUEST,"execution_id":result["execution_id"],
        "destination":str(dest),"payload":result["payload"],"elapsed_seconds":time.monotonic()-START},
        sort_keys=True),flush=True)
    return 0
if __name__=="__main__":raise SystemExit(main())
