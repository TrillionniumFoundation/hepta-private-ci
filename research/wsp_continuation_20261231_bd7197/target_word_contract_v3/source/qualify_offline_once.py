"""One authorized offline component run; no SDK/model/native execution."""
from __future__ import annotations
import time
START=time.monotonic()
import hashlib,json,os,platform,resource,signal,stat,sys,types
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/"actual_once"
EXECUTION_ID="target-word-lowering-contract-bd719729-v3"
WALL=10.0
HARD_WALL=12.0
CPU_SOFT=5
CPU_HARD=6
AS_BYTES=268435456
MAX_READ=67108864
MAX_WRITE=1048576
IO={"bound_read_attempts":0,"bound_read_completed":0,"bound_read_bytes":0,
    "write_attempts":0,"write_completed":0,"write_bytes":0,"case_fsyncs":0}
AUDIT={"prohibited_operations":0,"prohibited_import_attempts":0,
       "task_module_execs":0,"other_python_exec_events":0}
ALLOWED_INPUT=set()
TASK_CODE=set()
STDLIB_ROOT=Path(os.__file__).resolve().parent
OUT_READY=False
def sha(x):return hashlib.sha256(x).hexdigest()
def wire(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def need(ok,code):
    if not ok:raise RuntimeError(code)
def cpu():
    r=resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime+r.ru_stime
def alarm(_s,_f):raise TimeoutError("OFFLINE_DEADLINE")
def due(reserve=0):
    need(time.monotonic()-START<WALL-reserve,"WALL_LIMIT")
    need(cpu()<CPU_SOFT-reserve,"CPU_LIMIT")
def read_file(p,max_bytes=33554432):
    IO["bound_read_attempts"]+=1
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size<=max_bytes,"REGULAR_BOUNDED_INPUT")
        chunks=[];n=0
        while True:
            v=os.read(fd,min(65536,max_bytes+1-n))
            if not v:break
            n+=len(v);IO["bound_read_bytes"]+=len(v)
            need(n<=max_bytes and IO["bound_read_bytes"]<=MAX_READ,"READ_BYTE_CAP")
            chunks.append(v)
        b=os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"CHANGED_INPUT")
        raw=b"".join(chunks);need(len(raw)==a.st_size,"EXACT_INPUT_SIZE")
    finally:os.close(fd)
    IO["bound_read_completed"]+=1
    return raw
def bound(d):
    p=Path(d["path"])
    if not p.is_absolute():p=ROOT/p
    raw=read_file(p)
    need(type(d["bytes"]) is int and len(raw)==d["bytes"] and sha(raw)==d["sha256"],"FROZEN_IDENTITY")
    return raw
def syncdir():
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(name,raw):
    need(Path(name).name==name and type(raw) is bytes,"TOP_LEVEL_OUTPUT")
    IO["write_attempts"]+=1
    need(IO["write_bytes"]+len(raw)<=MAX_WRITE,"WRITE_BYTE_CAP")
    fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(raw);IO["write_bytes"]+=len(raw);f.flush();os.fsync(f.fileno())
    IO["write_completed"]+=1
    return {"name":name,"bytes":len(raw),"sha256":sha(raw)}
def inventory():
    rows=[]
    for p in OUT.iterdir():
        s=p.lstat();need(stat.S_ISREG(s.st_mode),"REGULAR_OUTPUTS_ONLY")
        rows.append({"name":p.name,"bytes":s.st_size})
    need(len(rows)<=8 and sum(x["bytes"] for x in rows)<=MAX_WRITE,"FINAL_OUTPUT_CAP")
    return rows

def audit(event,args):
    forbidden=("torch","numpy","scipy","random","secrets","sqlite3","ctypes",
       "subprocess","socket","requests","http","urllib.request","hepta","hia_agent",
       "scorer3_a_owner","native_owner_integration","paged_owner",
       "owner_metadata_v2","existing_owner_controller")
    if event=="import":
        name=args[0]
        if any(name==s or name.startswith(s+".") or
               (s in ("hepta","hia_agent") and name.startswith(s)) for s in forbidden):
            AUDIT["prohibited_import_attempts"]+=1
            raise RuntimeError("PROHIBITED_OFFLINE_MODULE")
    if event.startswith(("socket.","subprocess.","ctypes.")) or event in (
            "os.system","os.fork","os.posix_spawn","os.exec","os.spawn","os.startfile"):
        AUDIT["prohibited_operations"]+=1
        raise RuntimeError("NO_NETWORK_CHILD_NATIVE_OR_SDK")
    if event=="exec":
        if getattr(args[0],"co_filename","") in TASK_CODE:AUDIT["task_module_execs"]+=1
        else:AUDIT["other_python_exec_events"]+=1
        # Includes normal stdlib/dataclass-generated Python functions. It is
        # intentionally not reported as HIA compilation or native execution.
    if event=="open":
        p,mode,flags=args
        if type(p) is int:return  # fdopen on the already checked fd
        path=os.path.abspath(os.fsdecode(p))
        write=(isinstance(mode,str) and any(x in mode for x in "wax+")) or (
            type(flags) is int and flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        if write:
            if not OUT_READY or os.path.dirname(path)!=str(OUT):
                AUDIT["prohibited_operations"]+=1
                raise RuntimeError("WRITE_OUTSIDE_ONCE_OUTPUT")
        elif path in ALLOWED_INPUT or path in TASK_CODE:return
        elif path==str(OUT) and type(flags) is int and flags&os.O_DIRECTORY:return
        elif not path.startswith(str(STDLIB_ROOT)+os.sep):
            AUDIT["prohibited_operations"]+=1
            raise RuntimeError("UNBOUND_EXTERNAL_READ")
def load_module(name,raw,path):
    need(name not in sys.modules,"FRESH_OFFLINE_MODULE")
    TASK_CODE.add(str(path))
    m=types.ModuleType(name);m.__file__=str(path);m.__package__=""
    sys.modules[name]=m;exec(compile(raw,str(path),"exec"),m.__dict__)
    return m
def run():
    global OUT_READY
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,WALL-(time.monotonic()-START)))
    resource.setrlimit(resource.RLIMIT_CPU,(CPU_SOFT,CPU_HARD))
    resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_WRITE,MAX_WRITE))
    allowed=sorted(os.sched_getaffinity(0));need(bool(allowed),"AFFINITY_AVAILABLE")
    os.sched_setaffinity(0,{allowed[0]})
    need(len(sys.argv)==3 and sys.argv[1]=="--admission-sha256","FIXED_CLI")
    admission_raw=read_file(ROOT/"ROOT_ADMISSION.json",32768)
    need(sha(admission_raw)==sys.argv[2],"ROOT_ADMISSION_BYTES")
    adm=json.loads(admission_raw)
    need(adm["schema"]=="hepta.target-word.offline-admission.v1"
      and adm["execution_id"]==EXECUTION_ID and adm["offline_execution_admitted"] is True
      and adm["SDK_execution_admitted"] is False and adm["model_execution_admitted"] is False
      and adm["native_execution_admitted"] is False and adm["production_adoption_admitted"] is False,
      "INDEPENDENT_OFFLINE_ONLY_AUTHORITY")
    review=json.loads(bound(adm["source_review"]))
    freeze_raw=bound(adm["source_freeze"]);frozen=json.loads(freeze_raw)
    need(review["schema"]=="hepta.target-word.offline-source-review.v1"
      and review["review_pass"] is True and review["source_freeze_sha256"]==sha(freeze_raw)
      and review["offline_component_execution_admitted"] is True
      and review["SDK_native_execution_admitted"] is False,"SOURCE_REVIEW_REQUIRED")
    need(frozen["schema"]=="hepta.target-word.offline-source-freeze.v1"
      and frozen["revision"]==3 and frozen["execution_id"]==EXECUTION_ID,
      "SOURCE_FREEZE_VERSION_AND_EXECUTION_ID")
    OUT.mkdir(mode=0o700,exist_ok=False);OUT_READY=True
    create("INTENT.json",wire({"schema":"hepta.target-word.offline-intent.v1",
      "execution_id":EXECUTION_ID,"source_freeze_sha256":sha(freeze_raw),
      "admission_sha256":sha(admission_raw),"started_monotonic":START,
      "offline_component_only":True,"native_calls":0,"model_calls":0}))
    all_desc=frozen["files"]
    for d in all_desc:
        path=Path(d["path"])
        if not path.is_absolute():path=ROOT/path
        ALLOWED_INPUT.add(str(path))
    sys.addaudithook(audit)
    blobs={d["path"]:bound(d) for d in all_desc}
    env=json.loads(blobs["ENVIRONMENT.json"])
    need(sys.version==env["python_version"] and sys.executable==env["python_executable"]
      and sys.byteorder=="little" and platform.machine()==env["machine"],"ACTUAL_FROZEN_PYTHON")
    for d in env["runtime_key_files"]:
        ALLOWED_INPUT.add(d["path"]);bound(d)
    need(not any(n=="torch" or n.startswith(("torch.","numpy","hepta","hia_agent"))
                 for n in sys.modules),"NO_TARGET_MODULES_ALREADY_LOADED")
    modules={}
    for name in ("pocket_scorer3_bytes","lower_to_existing_stage","always_restore_flow","offline_cases"):
        p="source/"+name+".py"
        modules[name]=load_module(name,blobs[p],ROOT/p)
    C=modules["offline_cases"];counts=C.fresh_counts()
    return adm,frozen,blobs,env,C,counts

def main():
    counts=None;casefd=None;records_sha=hashlib.sha256();records_bytes=0
    manifest=[];failure=None;status=1
    try:
        adm,frozen,blobs,env,C,counts=run()
        catalogue=json.loads(blobs["CASE_CATALOGUE.json"])
        raws={Path(k).name:v for k,v in blobs.items() if k.startswith("private_inputs/")}
        casefd=os.open(OUT/"CASE_RESULTS.private.jsonl",
                       os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        IO["write_attempts"]+=1
        def emit(row):
            nonlocal records_bytes
            raw=wire(row);need(len(raw)<=8192,"BOUNDED_SINGLE_CASE_RECEIPT")
            need(IO["write_bytes"]+len(raw)<=MAX_WRITE,"WRITE_BYTE_CAP")
            n=0
            while n<len(raw):n+=os.write(casefd,raw[n:])
            IO["write_bytes"]+=len(raw);records_bytes+=len(raw);records_sha.update(raw)
            os.fsync(casefd);IO["case_fsyncs"]+=1
        result=C.run_all(raws,catalogue,counts,emit,due)
        os.fsync(casefd);os.close(casefd);casefd=None;IO["write_completed"]+=1
        manifest.append({"name":"CASE_RESULTS.private.jsonl","bytes":records_bytes,
                         "sha256":records_sha.hexdigest()})
        # Re-read every source and actual fixture, not a scalar qualification.
        for d in frozen["files"]:bound(d)
        for d in env["runtime_key_files"]:bound(d)
        need(AUDIT["prohibited_operations"]==AUDIT["prohibited_import_attempts"]==0
             and AUDIT["task_module_execs"]==4 and len(os.sched_getaffinity(0))==1,
             "OFFLINE_ACCESS_AND_SOURCE_CLOSURE")
        due(reserve=1.0)
        result.update(schema="hepta.target-word.offline-component-result.v1",
          execution_id=EXECUTION_ID,source_freeze_sha256=adm["source_freeze"]["sha256"],
          input_source_after_hashes_equal=True,io_prefix=dict(IO),audit=dict(AUDIT),
          resource_measurement={"wall_seconds_prefix":time.monotonic()-START,
            "process_cpu_seconds_prefix":cpu(),"ru_maxrss":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "CPU_soft_hard_s":[CPU_SOFT,CPU_HARD],"AS_limit_bytes":AS_BYTES},
          scope={"original_adapter_bytes_read":3*9988,"original_snapshot_manifest_read":True,
             "input_head_records":"derived serialization of original saved typed heads",
             "simulation_is_native":False,"real_stage_calls":0,"SDK_calls":0,
             "native_calls":0,"SQL_calls":0,"model_calls":0,"RNG_algorithm_calls":0,
             "all_runtime_entropy_claimed_zero":False,"controller_execution_admitted":False},
          external_exit0_required=True,measurement_ends_before_final_receipt_fsync=True)
        manifest.append(create("RESULT.json",wire(result)))
        manifest.append(create("ARTIFACT_MANIFEST.json",wire({"schema":"hepta.target-word.offline-artifacts.v1",
                       "files":manifest,"excludes_self_and_terminal":True})))
        inventory();syncdir();due(reserve=.5)
        status=0
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc)[:1200]}
        if casefd is not None:
            try:os.fsync(casefd);os.close(casefd)
            except BaseException:pass
            casefd=None
        if OUT_READY:
            try:
                remaining=START+HARD_WALL-time.monotonic()
                if remaining>0:signal.setitimer(signal.ITIMER_REAL,remaining)
                create("FAILURE.json",wire({"schema":"hepta.target-word.offline-failure.v1",
                  "execution_id":EXECUTION_ID,"failure":failure,"counts":counts,
                  "counts_are_completed_prefix_only":True,"io":dict(IO),"audit":dict(AUDIT),
                  "new_test_identity_required_no_automatic_retry":True}))
            except BaseException:pass
    try:
        if OUT_READY:
            inventory();syncdir()
            final={"schema":"hepta.target-word.offline-terminal.v1",
              "execution_id":EXECUTION_ID,"exit_code":status,"component_completed":status==0,
              "counts":counts,"failure":failure,"io_before_terminal":dict(IO),"audit":dict(AUDIT),
              "wall_seconds_before_terminal_fsync":time.monotonic()-START,
              "cpu_seconds_before_terminal_fsync":cpu(),
              "resource_status_is_prefix_not_external_process_exit":True,
              "overall_pass_requires_external_exit0":True,
              "actual_native_or_model_calls":0}
            create("TERMINAL.json",wire(final));syncdir();inventory()
            if status==0:due()
    except BaseException:
        status=1
    print(json.dumps({"execution_id":EXECUTION_ID,"exit_code":status,
          "component_cases_completed":None if counts is None else counts["cases_completed"],
          "external_process_exit_still_required":True},sort_keys=True))
    return status

if __name__=="__main__":
    raise SystemExit(main())
