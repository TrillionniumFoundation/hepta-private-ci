"""Single-process, create-only Q32 component qualification. Root dispatch only."""
from __future__ import annotations
import time
START=time.monotonic()
import hashlib,json,os,platform,resource,signal,stat,sys,types
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/"actual_once"
EXECUTION_ID="negative-brier-q32-component-bd719729-v1"
WALL=10.0
CPU_SOFT=5
CPU_HARD=6
AS_BYTES=256*1024*1024
MAX_FILE=4*1024*1024
CHUNK_BYTES=1024*1024
MAX_RECORD=128*1024
MAX_FILES=64
MAX_OUTPUT=32*1024*1024
MAX_INPUT_FILE=32*1024*1024
MAX_READ=128*1024*1024
STDLIB=Path(os.__file__).resolve().parent
ALLOWED_READ=set()
OUTPUT_NAMES=set()
OUT_READY=False
CORE_CODE=None
IO={"read_attempts":0,"read_completed":0,"read_bytes":0,
    "write_attempts":0,"write_completed":0,"write_bytes":0,
    "record_fsyncs":0,"output_readback_files":0}
AUDIT={"prohibited_import_attempts":0,"prohibited_operations":0,
       "component_module_execs":0,"other_python_exec_events":0}

def sha(b):
    return hashlib.sha256(b).hexdigest()

def wire(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def need(ok,code):
    if not ok:
        raise RuntimeError(code)

def cpu():
    r=resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime+r.ru_stime

def interrupt(signum,_frame):
    raise TimeoutError("CPU_SOFT_LIMIT" if signum==signal.SIGXCPU else "ABSOLUTE_WALL_LIMIT")

def due(reserve=0):
    need(time.monotonic()-START<WALL-reserve,"WALL_LIMIT")
    need(cpu()<CPU_SOFT-reserve,"CPU_LIMIT")

def read_file(path,cap=MAX_INPUT_FILE):
    IO["read_attempts"]+=1
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=cap,"REGULAR_BOUNDED_INPUT")
        pieces=[];size=0
        while True:
            part=os.read(fd,min(65536,cap+1-size))
            if not part:break
            size+=len(part);IO["read_bytes"]+=len(part)
            need(size<=cap and IO["read_bytes"]<=MAX_READ,"EXPLICIT_READ_CAP")
            pieces.append(part)
        after=os.fstat(fd)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
             "INPUT_CHANGED_DURING_READ")
        raw=b"".join(pieces)
        need(len(raw)==before.st_size,"EXACT_INPUT_LENGTH")
    finally:
        os.close(fd)
    IO["read_completed"]+=1
    return raw

def resolve_input(d):
    p=Path(d["path"])
    return p if p.is_absolute() else ROOT/p

def bound(d):
    raw=read_file(resolve_input(d))
    need(type(d["bytes"]) is int and len(raw)==d["bytes"] and sha(raw)==d["sha256"],
         "BOUND_BYTES_MISMATCH")
    return raw

def syncdir():
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def write_all(fd,raw,hasher=None):
    IO["write_attempts"]+=1
    need(IO["write_bytes"]+len(raw)<=MAX_OUTPUT,"TOTAL_WRITE_CAP")
    pos=0
    while pos<len(raw):
        n=os.write(fd,raw[pos:])
        need(n>0,"SHORT_WRITE")
        if hasher is not None:hasher.update(raw[pos:pos+n])
        pos+=n;IO["write_bytes"]+=n
    IO["write_completed"]+=1

def create(name,raw):
    need(Path(name).name==name and type(raw) is bytes and len(raw)<=MAX_FILE,"FLAT_BOUNDED_OUTPUT")
    need(name not in OUTPUT_NAMES,"CREATE_ONCE_OUTPUT")
    OUTPUT_NAMES.add(name)
    fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        write_all(fd,raw);os.fsync(fd)
    finally:
        os.close(fd)
    return {"path":name,"bytes":len(raw),"sha256":sha(raw)}

def inventory():
    rows=[]
    for p in OUT.iterdir():
        s=p.lstat()
        need(stat.S_ISREG(s.st_mode) and s.st_size<=MAX_FILE,"OUTPUT_REGULAR_FILE_CAP")
        rows.append({"path":p.name,"bytes":s.st_size})
    need(len(rows)<=MAX_FILES and sum(x["bytes"] for x in rows)<=MAX_OUTPUT,"OUTPUT_TREE_CAP")
    return rows

class RecordWriter:
    """Each completed row is fsynced; chunks remain below the per-file cap."""
    def __init__(self):
        self.fd=None;self.name=None;self.h=None;self.size=0
        self.index=0;self.records=0;self.files=[]
    def finish_chunk(self):
        if self.fd is None:return
        os.fsync(self.fd)
        size=os.fstat(self.fd).st_size
        need(size==self.size<=MAX_FILE,"CHUNK_SIZE")
        os.close(self.fd);self.fd=None
        self.files.append({"path":self.name,"bytes":size,"sha256":self.h.hexdigest()})
    def emit(self,x):
        due()
        raw=wire(x);need(len(raw)<=MAX_RECORD,"SINGLE_RECORD_CAP")
        if self.fd is not None and self.size+len(raw)>CHUNK_BYTES:self.finish_chunk()
        if self.fd is None:
            self.index+=1;need(self.index<=MAX_FILES-8,"CHUNK_COUNT_CAP")
            self.name="records_%03d.jsonl"%self.index
            need(self.name not in OUTPUT_NAMES,"FRESH_RECORD_CHUNK")
            OUTPUT_NAMES.add(self.name)
            self.fd=os.open(OUT/self.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            self.h=hashlib.sha256();self.size=0
        # size is updated after a successful write. A partial failure is kept
        # as an unconfirmed prefix and never receives a complete chunk entry.
        write_all(self.fd,raw,self.h);self.size+=len(raw)
        os.fsync(self.fd);IO["record_fsyncs"]+=1;self.records+=1
    def close_failure_prefix(self):
        if self.fd is not None:
            try:os.fsync(self.fd)
            finally:os.close(self.fd);self.fd=None

def audit(event,args):
    forbidden=("numpy","torch","scipy","random","secrets","ctypes","sqlite3",
      "subprocess","socket","requests","http","urllib.request","hepta","hia_agent",
      "original_source","native")
    if event=="import":
        name=args[0]
        if any(name==x or name.startswith(x+".") or
               (x in ("hepta","hia_agent") and name.startswith(x)) for x in forbidden):
            AUDIT["prohibited_import_attempts"]+=1
            raise RuntimeError("PROHIBITED_COMPONENT_IMPORT")
    if event.startswith(("socket.","subprocess.","ctypes.")) or event in (
        "os.system","os.fork","os.posix_spawn","os.exec","os.spawn","os.startfile",
        "os.link","os.symlink","os.rename","os.remove","os.rmdir"):
        AUDIT["prohibited_operations"]+=1
        raise RuntimeError("NO_NETWORK_PROCESS_SDK_OR_NATIVE")
    if event=="exec":
        filename=getattr(args[0],"co_filename","")
        if filename==CORE_CODE:AUDIT["component_module_execs"]+=1
        else:AUDIT["other_python_exec_events"]+=1
        if filename.startswith(str(ROOT/"original_source")+os.sep):
            AUDIT["prohibited_operations"]+=1
            raise RuntimeError("ORIGINAL_SOURCE_MUST_NOT_EXECUTE")
    if event=="open":
        p,mode,flags=args
        if type(p) is int:return
        path=os.path.abspath(os.fsdecode(p))
        writing=(isinstance(mode,str) and any(x in mode for x in "wax+")) or (
            type(flags) is int and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        if writing:
            if not OUT_READY or os.path.dirname(path)!=str(OUT) or Path(path).name not in OUTPUT_NAMES:
                AUDIT["prohibited_operations"]+=1
                raise RuntimeError("WRITE_OUTSIDE_DECLARED_OUTPUT")
        elif path in ALLOWED_READ:return
        elif path==str(OUT) and type(flags) is int and flags&os.O_DIRECTORY:return
        elif os.path.dirname(path)==str(OUT) and Path(path).name in OUTPUT_NAMES:return
        elif path.startswith(str(STDLIB)+os.sep):return
        else:
            AUDIT["prohibited_operations"]+=1
            raise RuntimeError("UNBOUND_READ")

def main():
    global OUT_READY,CORE_CODE
    signal.signal(signal.SIGALRM,interrupt);signal.signal(signal.SIGXCPU,interrupt)
    signal.setitimer(signal.ITIMER_REAL,max(.001,WALL-(time.monotonic()-START)))
    resource.setrlimit(resource.RLIMIT_CPU,(CPU_SOFT,CPU_HARD))
    resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_FILE,MAX_FILE))
    affinity=sorted(os.sched_getaffinity(0));need(bool(affinity),"CPU_AFFINITY_AVAILABLE")
    os.sched_setaffinity(0,{affinity[0]})
    status=1;failure=None;counts=None;writer=None;descs=[];source_sha=None
    try:
        need(len(sys.argv)==3 and sys.argv[1]=="--admission-sha256","FIXED_CLI")
        admission_raw=read_file(ROOT/"ROOT_ADMISSION.json",32768)
        need(sha(admission_raw)==sys.argv[2],"ROOT_ADMISSION_SHA")
        admission=json.loads(admission_raw)
        need(admission["schema"]=="hepta.negative-brier-q32.root-admission.v1"
          and admission["execution_id"]==EXECUTION_ID
          and admission["component_execution_admitted"] is True
          and admission["Rust_HIA_SDK_execution_admitted"] is False
          and admission["model_execution_admitted"] is False
          and admission["production_adoption_admitted"] is False,"COMPONENT_ONLY_ADMISSION")
        freeze_raw=bound(admission["source_freeze"]);source_sha=sha(freeze_raw)
        frozen=json.loads(freeze_raw);review=json.loads(bound(admission["source_review"]))
        need(frozen["schema"]=="hepta.negative-brier-q32.source-freeze.v1"
          and frozen["execution_id"]==EXECUTION_ID and frozen["revision"]==1,"SOURCE_FREEZE_IDENTITY")
        need(review["schema"]=="hepta.negative-brier-q32.source-review.v1"
          and review["review_pass"] is True and review["source_freeze_sha256"]==source_sha
          and review["component_execution_admitted"] is True
          and review["Rust_HIA_SDK_execution_admitted"] is False,"INDEPENDENT_SOURCE_REVIEW")
        OUT.mkdir(mode=0o700,exist_ok=False);OUT_READY=True
        descs.append(create("INTENT.json",wire({"schema":"hepta.negative-brier-q32.intent.v1",
          "execution_id":EXECUTION_ID,"source_freeze_sha256":source_sha,
          "admission_sha256":sha(admission_raw),"scope":"one stdlib component, not Rust/native",
          "no_automatic_retry":True})))
        for d in frozen["files"]:ALLOWED_READ.add(str(resolve_input(d)))
        sys.addaudithook(audit)
        blobs={d["path"]:bound(d) for d in frozen["files"]}
        env=json.loads(blobs["ENVIRONMENT.json"])
        need(sys.version==env["python_version"] and sys.executable==env["python_executable"]
             and platform.machine()==env["machine"] and sys.byteorder==env["byteorder"],
             "ACTUAL_PYTHON_IDENTITY")
        need(sys.float_info.radix==2 and sys.float_info.mant_dig==53
             and sys.float_info.max_exp==1024,"BINARY64_FORMAT")
        for d in env["runtime_key_files"]:
            ALLOWED_READ.add(d["path"]);bound(d)
        need(not any(n=="numpy" or n=="torch" or n.startswith(("numpy.","torch.","hepta","hia_agent"))
                     for n in sys.modules),"NO_ALREADY_IMPORTED_TARGET")
        CORE_CODE=str(ROOT/"source/q32_component.py")
        need("q32_component" not in sys.modules,"NEW_COMPONENT_MODULE")
        core=types.ModuleType("q32_component");core.__file__=CORE_CODE;core.__package__=""
        sys.modules["q32_component"]=core
        exec(compile(blobs["source/q32_component.py"],CORE_CODE,"exec"),core.__dict__)
        counts=core.fresh_counts();writer=RecordWriter()
        result=core.run_suite(json.loads(blobs["CASE_SPEC.json"]),counts,writer.emit,due)
        writer.finish_chunk()
        need(writer.records==3444 and IO["record_fsyncs"]==3444,"ALL_RECORDS_DURABLE")
        for d in writer.files:
            b=read_file(OUT/d["path"],MAX_FILE)
            need(len(b)==d["bytes"] and sha(b)==d["sha256"],"OUTPUT_FULL_BYTE_READBACK")
            IO["output_readback_files"]+=1
        descs.extend(writer.files)
        for d in frozen["files"]:bound(d)
        for d in env["runtime_key_files"]:bound(d)
        need(AUDIT["prohibited_operations"]==AUDIT["prohibited_import_attempts"]==0
             and AUDIT["component_module_execs"]==1,"EXECUTION_BOUNDARY")
        due(reserve=.5)
        result.update(schema="hepta.negative-brier-q32.component-result.v1",
          execution_id=EXECUTION_ID,source_freeze_sha256=source_sha,
          all_input_and_key_runtime_after_hashes_equal=True,
          output_records=writer.records,record_files=writer.files,
          io_prefix=dict(IO),audit=dict(AUDIT),
          resource_measurement={"wall_seconds_prefix":time.monotonic()-START,
            "process_cpu_seconds_prefix":cpu(),"measurement_ends_before_final_fsync":True,
            "ru_maxrss_platform_units":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "CPU_soft_hard_s":[CPU_SOFT,CPU_HARD],"AS_limit_bytes":AS_BYTES,
            "affinity_cpu":affinity[0],"wall_limit_s":WALL},
          overall_success_requires_external_exit0=True,
          runtime_entropy_or_dynamic_loader_IO_fully_measured=False)
        descs.append(create("RESULT.json",wire(result)))
        descs.append(create("ARTIFACT_MANIFEST.json",wire({
          "schema":"hepta.negative-brier-q32.artifacts.v1","files":descs,
          "excludes_self_and_terminal":True,"record_bytes_are_complete":True})))
        inventory();syncdir();due(reserve=.2)
        status=0
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc)[:1000]}
        remaining=START+WALL-time.monotonic()
        if remaining>0:
            signal.setitimer(signal.ITIMER_REAL,remaining)
            if writer is not None:
                try:writer.close_failure_prefix()
                except BaseException:pass
            if OUT_READY:
                try:
                    create("FAILURE.json",wire({"schema":"hepta.negative-brier-q32.failure.v1",
                      "execution_id":EXECUTION_ID,"failure":failure,"counts":counts,
                      "completed_counts_are_lower_bounds_on_failed_work":True,
                      "completed_records":None if writer is None else writer.records,
                      "io_prefix":dict(IO),"audit":dict(AUDIT),
                      "no_retry_without_new_identity_and_admission":True}))
                except BaseException:pass
    try:
        if OUT_READY and time.monotonic()<START+WALL:
            inventory();syncdir()
            terminal={"schema":"hepta.negative-brier-q32.component-terminal.v1",
              "execution_id":EXECUTION_ID,"source_freeze_sha256":source_sha,
              "exit_code":status,"component_completed":status==0,"failure":failure,
              "counts":counts,"io_before_terminal":dict(IO),"audit":dict(AUDIT),
              "wall_seconds_before_terminal_fsync":time.monotonic()-START,
              "cpu_seconds_before_terminal_fsync":cpu(),
              "prefix_measurement_not_external_exit":True,
              "overall_pass_requires_authoritative_external_exit0":True,
              "Rust_HIA_SDK_model_invocations":0}
            create("TERMINAL.json",wire(terminal));syncdir();inventory()
            if status==0:due()
    except BaseException:
        status=1
    print(json.dumps({"execution_id":EXECUTION_ID,"exit_code":status,
      "q32_steps_completed":None if counts is None else counts["q32_steps_completed"],
      "external_exit_still_required":True},sort_keys=True))
    return status

if __name__=="__main__":
    raise SystemExit(main())
