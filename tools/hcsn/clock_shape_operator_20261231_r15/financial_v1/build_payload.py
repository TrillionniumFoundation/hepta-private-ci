"""Build frozen financial source plus four ordinary inputs; zero numerics."""
import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,25)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(15,20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import argparse,ast,hashlib,json,stat,uuid
from pathlib import Path
DIRECTORY="tools/hcsn/clock_shape_operator_20261231_r15/financial_v1"
REQUEST="hcsn-r15-financial-five-moment-20261231-v1"
SCIENCE_COMMIT="b95356dba05084d4cecd4fb625b8f62ca908c05c"
MANIFEST_COMMIT="17aadd450bf148b8dd76c1d4599a04c341af171b"
SCIENCE_MANIFEST_SHA="133106f63bf17144539383d4eacd8ca0bcce6ea6599ec3ec8c260a5415df299a"
WRAPPER_SHA="f2cf209eafaac8dbc718a88ac1b3fa24fff7da6d0b1de6d68e3fbf832e3e2236"
SOURCE_MAX=262144
def need(v,m):
    if not v:raise ValueError(m)
def digest(body):return hashlib.sha256(body).hexdigest()
def identity(body):return {"bytes":len(body),"sha256":digest(body)}
def read(path):
    path=Path(path);st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Unaliased regular input/source")
    for parent in path.parents:need(not parent.is_symlink(),"No input/source path symlink")
    return path.read_bytes()
def put(path,body):
    path=Path(path)
    with path.open("xb") as stream:
        need(stream.write(body)==len(body),"Full source/data write")
        stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600);need(read(path)==body,"Exact local readback")
def json_body(value):return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()

BOOTSTRAP_PREFIX=r'''import os,sys,time,signal,resource
ENTRY=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,240)
hard=resource.getrlimit(resource.RLIMIT_AS)[1]
if hard!=resource.RLIM_INFINITY and hard<768*(1<<20):
    raise RuntimeError("Profile AS cannot admit registered worker")
resource.setrlimit(resource.RLIMIT_AS,(256*(1<<20),hard))
resource.setrlimit(resource.RLIMIT_FSIZE,(3*(1<<20),3*(1<<20)))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_CPU,(60,resource.getrlimit(resource.RLIMIT_CPU)[1]))
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
os.environ["HCSN_R15F_CPU"]=str(cpu)
os.environ["HCSN_R15F_ENTRY_MONOTONIC"]=repr(ENTRY)
import hashlib,json,runpy,stat,traceback,uuid,zipfile
from pathlib import Path
def need(v,m):
    if not v:raise RuntimeError(m)
def digest(body):return hashlib.sha256(body).hexdigest()
def identity(path):
    path=Path(path);st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Unaliased ordinary file")
    raw=path.read_bytes();return {"bytes":len(raw),"sha256":digest(raw)}
def put(path,body):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        need(stream.write(body)==len(body),"Full package write")
        stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600);need(path.read_bytes()==body,"Package exact readback")
def write(path,value):put(path,(json.dumps(value,sort_keys=True,indent=2)+"\n").encode())
'''
BOOTSTRAP_SUFFIX=r'''
CWD=Path.cwd().resolve()
bootstrap_receipt=CWD/"R15F_BOOTSTRAP_RECEIPT.json"
need(not bootstrap_receipt.exists(),"Existing request receipt: recover, do not replay")
def sync_receipt(value):
    temporary=bootstrap_receipt.with_name(bootstrap_receipt.name+".pending")
    body=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    need(len(body)<=128*1024,"Bootstrap receipt metadata cap")
    put(temporary,body);os.replace(temporary,bootstrap_receipt)
package=CWD/("hcsn-r15f-owned-"+REQUEST_ID)
need(not package.exists(),"Existing logical request directory: no replay")
package.mkdir(mode=0o700)
boot={"schema":"hepta.hcsn.r15.financial-bootstrap.v1","request_id":REQUEST_ID,
      "execution_id":str(uuid.uuid4()),"provider":PROVIDER,"status":"started",
      "bootstrap_scientific_calls":0,"entry_monotonic":ENTRY,"files":[],
      "wrapper_invoked":False,"wrapper_returned":False,"placeholder_artifacts":[]}
write(package/"BOOTSTRAP_STARTED.json",boot);sync_receipt(boot)
exit_code=3
try:
    if PROVIDER=="HeptaRuntime Colab private CPU600":
        need(str(CWD).startswith("/content/"),"Formal Colab root")
        inputs=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
        att_path=Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).resolve()
        need(identity(att_path)["bytes"]<=65536,"Input attestation size")
        att=json.loads(att_path.read_bytes())
        process_path=att_path.with_name("hepta-process-resources.json")
        need(identity(process_path)["bytes"]<=65536,"Process attestation size")
        process=json.loads(process_path.read_bytes())
        need(att["schema"]=="hepta-colab-private-input-attestation-cpu600-v1"
            and att["router_binding"]["task_id"]==REQUEST_ID
            and att["all_file_bytes_verified_before_child"] is True
            and att["total_bytes"]==1790802,"Formal ordinary-input attestation")
        inventory={row["name"]:{"bytes":row["bytes"],"sha256":row["sha256"]} for row in att["files"]}
        need(inventory==INPUT_PINS and len(att["files"])==4,"Exact input inventory")
        need(process["schema"]=="hepta-colab-private-process-resource-cpu600-v1"
            and process["code_sha256"]==digest(Path(__file__).read_bytes())
            and process["identity"]=={key:att[key] for key in
                ("job_id","payload_sha256","endpoint","kernel_id","session_id")},
            "Platform source/process/input identity")
        boot["platform_attestations"]={"input":identity(att_path),"process":identity(process_path),
            "job_id":att["job_id"],"router_binding":att["router_binding"],
            "formal_profile":process["profile"],"actual_profile_limits":process["actual_rlimits"]}
    else:
        need(PROVIDER=="HeptaRuntime ROG CPU fallback","Registered provider")
        inputs=Path(FALLBACK_INPUT_ROOT).resolve()
        owned=(Path.home()/"work"/"hcsn-audit-3c210f35677b").resolve()
        need(CWD.is_relative_to(owned) and inputs.is_relative_to(owned),"Own persistent fallback roots")
        boot["platform_attestations"]={"status":"ROG fallback; no Colab attestation claimed"}
    need(inputs.is_dir() and not inputs.is_symlink(),"Ordinary input directory")
    for name,pin in INPUT_PINS.items():
        path=inputs/name;need(identity(path)==pin and not path.is_symlink(),"Ordinary input pin")
    root=package/"source";root.mkdir()
    for relative,text in FILES.items():
        path=Path(relative);need(not path.is_absolute() and ".." not in path.parts,"Source namespace")
        body=text.encode();put(root/path,body)
        boot["files"].append({"path":relative,"bytes":len(body),"sha256":digest(body)})
    boot.update(status="source_and_inputs_ready",preparation_seconds=time.monotonic()-ENTRY)
    need(boot["preparation_seconds"]<=30,"Bounded source/input bootstrap prefix")
    write(package/"BOOTSTRAP_READY.json",boot);sync_receipt(boot)
    wrapper=root/DIRECTORY/"run_isolated.py"
    need(identity(wrapper)["sha256"]==WRAPPER_SHA,"Actual wrapper before invocation")
    sys.argv=[str(wrapper),"--root",str(root),"--inputs",str(inputs),"--work",str(package/"run"),
        "--artifacts",str(CWD),"--provider",PROVIDER,"--execution-manifest-sha",EXECUTION_MANIFEST_SHA]
    boot["wrapper_invoked"]=True;sync_receipt(boot)
    runpy.run_path(str(wrapper),run_name="__main__")
    exit_code=0;boot.update(wrapper_returned=True,wrapper_exit_code=0,status="wrapper_returned")
except SystemExit as error:
    exit_code=error.code if type(error.code) is int else 3
    boot.update(wrapper_returned=True,wrapper_exit_code=exit_code,status="wrapper_returned")
except BaseException as error:
    exit_code=3
    boot.update(status="failed",failure={"type":type(error).__name__,"message":str(error),
        "traceback":traceback.format_exc()})
    try:write(package/"BOOTSTRAP_FAILURE.json",boot)
    except BaseException as save_error:boot["failure_save_error"]=str(save_error)
finally:
    # Missing advertised slots are explicit failure placeholders, never success.
    try:
        for i in range(12):
            path=CWD/("R15F_ARTIFACT_%02d.zip"%i)
            if not path.exists():
                with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_STORED,allowZip64=False):pass
                boot["placeholder_artifacts"].append(path.name)
        path=CWD/"R15F_RECEIPT.json"
        if not path.exists():
            write(path,{"request_id":REQUEST_ID,"science_accepted":False,"status":"bootstrap_failure",
                "worker_starts":None if boot["wrapper_invoked"] else 0,
                "scientific_calls":None if boot["wrapper_invoked"] else 0,
                "must_recover_original_identity":boot["wrapper_invoked"]})
            boot["placeholder_artifacts"].append(path.name)
        if boot["placeholder_artifacts"]:exit_code=3
    except BaseException as error:
        exit_code=3;boot["placeholder_failure"]={"type":type(error).__name__,"message":str(error)}
    boot["entry_elapsed_before_bootstrap_receipt"]=time.monotonic()-ENTRY
    if boot["entry_elapsed_before_bootstrap_receipt"]>=240:exit_code=3
    boot["wrapper_and_transport_exit_code"]=exit_code
    boot["runtime_adopted"]=False
    sync_receipt(boot)
elapsed=time.monotonic()-ENTRY
if elapsed>=240:exit_code=3
print(json.dumps({"schema":"hepta.hcsn.r15.financial-bootstrap-terminal.v1","request_id":REQUEST_ID,
    "accepted":exit_code==0,"exit_code":exit_code,"bootstrap_receipt":identity(bootstrap_receipt),
    "entry_elapsed_after_bootstrap_receipt":elapsed,"stdout_not_in_ZIP":True},sort_keys=True),flush=True)
raise SystemExit(exit_code)
'''

def build(args,result,checkpoint):
    root=Path(args.source_root).resolve();input_root=Path(args.input_root).resolve()
    dest=Path(args.destination).resolve()
    need(not dest.exists(),"Exclusive build directory: recover old identity")
    need(os.statvfs(dest.parent).f_bavail*os.statvfs(dest.parent).f_frsize>=5*(1<<20),"Five MiB for input preparation")
    dest.mkdir(mode=0o700);(dest/"inputs").mkdir(mode=0o700)
    result["destination"]=str(dest);checkpoint(dest)
    smraw=read(root/DIRECTORY/"SCIENCE_SOURCE_MANIFEST.json")
    need(digest(smraw)==SCIENCE_MANIFEST_SHA,"Original science manifest")
    science=json.loads(smraw);files={};source_pins={}
    need(science["driver_source_commit"]==SCIENCE_COMMIT and science["shared_scientific_seconds"]==120
         and len(science["sources"])==7,"Frozen seven-source science")
    for relative,pin in science["sources"].items():
        rp=Path(relative);need(not rp.is_absolute() and ".." not in rp.parts,"Source path")
        result["source_read_attempts"]+=1
        raw=read(root/rp);need(identity(raw)==pin,"Frozen source "+relative)
        ast.parse(raw.decode(),filename=relative)
        files[relative]=raw.decode();source_pins[relative]=pin
        result["source_reads_completed"]+=1
    wrapper_relative=DIRECTORY+"/run_isolated.py";raw=read(root/wrapper_relative)
    need(digest(raw)==WRAPPER_SHA,"Frozen independent wrapper")
    ast.parse(raw.decode(),filename=wrapper_relative)
    files[wrapper_relative]=raw.decode();source_pins[wrapper_relative]=identity(raw)
    manifest_relative=DIRECTORY+"/SCIENCE_SOURCE_MANIFEST.json"
    files[manifest_relative]=smraw.decode();source_pins[manifest_relative]=identity(smraw)
    execution={"schema":"hepta.hcsn.r15.financial-execution-sources.v1","request_id":REQUEST,
        "science_commit":SCIENCE_COMMIT,"science_manifest_commit":MANIFEST_COMMIT,
        "files":source_pins,"ordinary_input_pins":science["inputs"],"numeric_dependencies":[],
        "resource_contract":{"science_seconds":120,"worker_seconds":180,"outer_seconds":240,
            "parent_AS_bytes":256<<20,"worker_AS_bytes":768<<20,"single_cpu":True},
        "fixed_science":{"maximum_solves":4,"maximum_steps":349,"expected_fields":18},
        "artifact_contract":{"user_declared_count":14,"colab_platform_generated_count":2,
            "colab_expected_collected_count":16,"reserved_system_names":
                ["hepta-input-attestation.json","hepta-process-resources.json"],
            "private_manifest_owning_task_equals_CLI_request_id":True}}
    execution_raw=json_body(execution)
    need(read(root/DIRECTORY/"EXECUTION_SOURCE_MANIFEST.json")==execution_raw,"Frozen execution manifest exact bytes")
    files[DIRECTORY+"/EXECUTION_SOURCE_MANIFEST.json"]=execution_raw.decode()
    declaration={"schema":"hepta-private-input-manifest-v1","owning_task":REQUEST,
        "is_private":True,"license_name":"Private-Research","total_bytes":0,"files":[]}
    for name,pin in science["inputs"].items():
        need(Path(name).name==name,"Input basename")
        row={"name":name,"status":"reading","input":str(input_root/name)}
        result["inputs"].append(row);result["input_read_attempts"]+=1;checkpoint(dest)
        raw=read(input_root/name);row.update(observed=identity(raw),status="read")
        need(row["observed"]==pin,"Frozen ordinary input "+name)
        target=dest/"inputs"/name;result["input_write_attempts"]+=1;checkpoint(dest)
        put(target,raw);result["input_writes_completed"]+=1;result["input_bytes_copied"]+=len(raw)
        row.update(output=str(target),status="copied_readback")
        declaration["files"].append({"name":name,"path":str(target),**pin})
        declaration["total_bytes"]+=len(raw);checkpoint(dest)
    need(len(declaration["files"])==4 and declaration["total_bytes"]==1790802,"Four complete inputs")
    need(all(row["bytes"]<=4*(1<<20) for row in declaration["files"])
         and declaration["total_bytes"]<=8*(1<<20),"Official ordinary-input size gates")
    put(dest/"PRIVATE_INPUT_MANIFEST.json",json_body(declaration))
    provider="HeptaRuntime Colab private CPU600" if args.provider=="colab_cpu600" else "HeptaRuntime ROG CPU fallback"
    fallback=str((dest/"inputs").resolve()) if args.provider=="rog_fallback" else ""
    if fallback:
        need(dest.is_relative_to((Path.home()/"work"/"hcsn-audit-3c210f35677b").resolve()),"Owned fallback root")
    assignments={"REQUEST_ID":REQUEST,"DIRECTORY":DIRECTORY,"PROVIDER":provider,
        "FALLBACK_INPUT_ROOT":fallback,"EXECUTION_MANIFEST_SHA":digest(execution_raw),
        "WRAPPER_SHA":WRAPPER_SHA,"INPUT_PINS":science["inputs"],"FILES":files}
    source=BOOTSTRAP_PREFIX+"\n"
    for name,value in assignments.items():source+=name+"="+repr(value)+"\n"
    source+=BOOTSTRAP_SUFFIX
    body=source.encode();need(len(body)<=SOURCE_MAX,"Formal plain-source limit")
    ast.parse(source,filename="R15F_PAYLOAD.py")
    put(dest/"R15F_PAYLOAD.py",body);put(dest/"EXECUTION_SOURCE_MANIFEST.json",execution_raw)
    artifacts=["R15F_ARTIFACT_%02d.zip"%i for i in range(12)]+["R15F_RECEIPT.json","R15F_BOOTSTRAP_RECEIPT.json"]
    system_artifacts=["hepta-input-attestation.json","hepta-process-resources.json"] if args.provider=="colab_cpu600" else []
    # Only user artifacts are passed to plan; the official router adds both reserved names.
    collected_artifacts=artifacts+system_artifacts
    result.update(provider=provider,payload=identity(body),
        private_input_manifest=identity(read(dest/"PRIVATE_INPUT_MANIFEST.json")),
        execution_manifest=identity(execution_raw),ordinary_input_total=1790802,sources=source_pins,
        user_declared_artifacts=artifacts,user_declared_artifact_count=len(artifacts),
        platform_generated_artifacts=system_artifacts,platform_generated_artifact_count=len(system_artifacts),
        expected_collected_artifacts=collected_artifacts,expected_collected_artifact_count=len(collected_artifacts),
        CLI_request_id_equals_private_manifest_owning_task=REQUEST,
        formal_input_schema="hepta-colab-private-inputs-cpu600-v1",
        formal_plan_timeout=600,profile="private-ml-cpu600-as16g-art96m-v1",source_limit=SOURCE_MAX,
        contains_compressed_source=False,downloads_required=False,coefficient_fields_created=0,
        parameter_fields_created=0,new_ODE=0,wrapper_runtime_executions=0)
    need({relative:identity(read(root/relative)) for relative in source_pins}==source_pins,"Build source postflight")
    need(read(root/DIRECTORY/"EXECUTION_SOURCE_MANIFEST.json")==execution_raw,"Execution manifest postflight")
    for row in result["inputs"]:need(identity(read(row["input"]))==row["observed"],"Input source postflight")
    result.update(status="completed",accepted=True,source_input_unchanged=True);checkpoint(dest)
    return dest
def main():
    parser=argparse.ArgumentParser()
    for name in ("source-root","input-root","destination"):parser.add_argument("--"+name,required=True)
    parser.add_argument("--provider",choices=("colab_cpu600","rog_fallback"),required=True)
    args=parser.parse_args()
    result={"schema":"hepta.hcsn.r15.financial-payload-build.v1","execution_id":str(uuid.uuid4()),
        "request_id":REQUEST,"status":"started","accepted":False,"inputs":[],
        "source_read_attempts":0,"source_reads_completed":0,"input_read_attempts":0,
        "input_write_attempts":0,"input_writes_completed":0,"input_bytes_copied":0,
        "new_ODE":0,"model_imports":0,"wrapper_runtime_executions":0}
    def checkpoint(dest):
        result["elapsed_seconds"]=time.monotonic()-START
        result["resources"]={"affinity":sorted(os.sched_getaffinity(0)),
            "rlimit_as":resource.getrlimit(resource.RLIMIT_AS),"rlimit_cpu":resource.getrlimit(resource.RLIMIT_CPU),
            "max_rss":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        target=dest/"BUILD_RECEIPT.json";tmp=dest/"BUILD_RECEIPT.json.pending"
        put(tmp,json_body(result));os.replace(tmp,target)
    try:dest=build(args,result,checkpoint)
    except BaseException as error:
        result.update(status="failed",accepted=False,failure={"type":type(error).__name__,"message":str(error)})
        dest=Path(args.destination).resolve()
        if result.get("destination")==str(dest) and dest.is_dir():
            try:checkpoint(dest)
            except BaseException:pass
        print(json.dumps(result,sort_keys=True),flush=True);return 2
    print(json.dumps({"accepted":True,"request_id":REQUEST,"execution_id":result["execution_id"],
        "destination":str(dest),"payload":result["payload"],"elapsed_seconds":time.monotonic()-START},
        sort_keys=True),flush=True);return 0
if __name__=="__main__":raise SystemExit(main())
