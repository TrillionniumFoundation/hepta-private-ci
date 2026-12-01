"""One fixed GD32 semantic replay. DRAFT protocol refuses execution.
The separate owner binds this exact source, input objects, request and limits.
"""
import time
_STARTED=time.monotonic()
import base64,hashlib,importlib,json,os,resource,stat,sys,traceback
from pathlib import Path

IDENTITY="wsp-fixed-gd32-quality-4cbd-v1"
NAMES={"source/run.py","source/replay.py","source/binary64_literal49.py","source/exact_dag_certificate.py"}
CPU=90
WALL=120
JOURNAL=48<<20

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def read(path,limit,expected=None):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=limit:
            raise ValueError("bounded ordinary input/source")
        with os.fdopen(fd,"rb",closefd=False) as stream: raw=stream.read(limit+1)
        after=os.fstat(fd)
        if len(raw)>limit or any(getattr(before,k)!=getattr(after,k) for k in
            ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
            raise ValueError("input/source changed")
        if expected is not None and pin(raw)!=expected: raise ValueError("whole byte identity")
        return raw
    finally: os.close(fd)

def write(path,raw):
    with path.open("xb") as stream:
        if stream.write(raw)!=len(raw): raise OSError("short evidence write")
        stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return pin(raw)

class Journal:
    def __init__(self,path):
        self.stream=path.open("xb");self.count=0;self.bytes=0
        self.digest=hashlib.sha256();self.pending=None;self.tail_unconfirmed=False
    def emit(self,record):
        self.pending=record
        raw=encode({"sequence":self.count,"record":record})
        if len(raw)>1048576 or self.bytes+len(raw)>JOURNAL:
            raise RuntimeError("fixed journal record/whole bound")
        self.tail_unconfirmed=True
        if self.stream.write(raw)!=len(raw): raise OSError("short journal write")
        self.stream.flush();os.fsync(self.stream.fileno())
        self.digest.update(raw);self.bytes+=len(raw);self.count+=1
        self.tail_unconfirmed=False;self.pending=None
    def receipt(self):
        return {"records_fsynced":self.count,"bytes_fsynced":self.bytes,
                "sha256_fsynced_prefix":self.digest.hexdigest(),
                "possible_unconfirmed_tail":self.tail_unconfirmed}
    def close(self):
        self.stream.close()

def main():
    if not sys.dont_write_bytecode or not sys.flags.isolated or not sys.flags.no_site:
        raise ValueError("owner must invoke -I -B -S")
    request_path,request_sha=sys.argv[1:]
    request_raw=read(Path(request_path),65536)
    if hashlib.sha256(request_raw).hexdigest()!=request_sha: raise ValueError("request identity")
    q=json.loads(request_raw)
    if (set(q)!={"schema","study_identity","source_root","protocol_sha256","inputs","output"}
        or q["schema"]!="hepta-fixed-gd32-ordinary-request-v1" or q["study_identity"]!=IDENTITY
        or set(q["inputs"])!={"fixed48_package","GD128_archive"}):
        raise ValueError("fixed independent request")
    root=Path(q["source_root"])
    if root!=Path(__file__).resolve().parent.parent: raise ValueError("declared source root")
    protocol_raw=read(root/"PROTOCOL.json",1048576)
    if hashlib.sha256(protocol_raw).hexdigest()!=q["protocol_sha256"]: raise ValueError("protocol identity")
    p=json.loads(protocol_raw)
    if p["status"]!="FROZEN_FOR_ONE_FIXED_GD32_QUALITY_REPLAY" or set(p["source_files"])!=NAMES:
        raise ValueError("DRAFT is not executable")
    if (resource.getrlimit(resource.RLIMIT_CPU)!=(90,95)
        or resource.getrlimit(resource.RLIMIT_AS)!=(2147483648,2147483648)
        or resource.getrlimit(resource.RLIMIT_FSIZE)!=(67108864,67108864)
        or len(os.sched_getaffinity(0))!=1):
        raise ValueError("declared ordinary child limits")
    out=Path(q["output"])/"science"
    out.mkdir(mode=0o700,exist_ok=False)
    fd=os.open(out.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    journal=Journal(out/"RETURNED_ARTIFACTS.jsonl")
    work={}
    report={"schema":"hepta.fixed-gd32-quality.result.v1","status":"FAILED",
            "request_sha256":request_sha,"protocol":pin(protocol_raw),"work":work,
            "native_model_or_H_or_exp":0,"new_optimizer":0,"new_worlds":0,
            "whole_owner_qualification_here":False,"original_GD_rejection_unchanged":True}
    source_raw={}
    def budget():
        if time.process_time()>CPU or time.monotonic()-_STARTED>WALL:
            raise TimeoutError("fixed body budget")
    try:
        budget()
        source_raw={name:read(root/name,1048576,expected) for name,expected in p["source_files"].items()}
        journal.emit({"kind":"original_source_closure",
                      "files":{name:{"pin":pin(raw),"base64":base64.b64encode(raw).decode("ascii")}
                               for name,raw in source_raw.items()}})
        journal.emit({"kind":"original_protocol","base64":base64.b64encode(protocol_raw).decode("ascii")})
        originals={role:read(Path(q["inputs"][role]),32<<20,expected)
                   for role,expected in p["whole_inputs"].items()}
        if set(originals)!={"fixed48_package","GD128_archive"}: raise ValueError("exact two inputs")
        # Complete raw inputs are retained separately before any array/graph decoding.
        report["retained_original_inputs"]={
            "fixed48_package":write(out/"INPUT_FIXED48.original.zip",originals["fixed48_package"]),
            "GD128_archive":write(out/"INPUT_GD128.original.zip",originals["GD128_archive"])}
        budget()
        if any(name in sys.modules for name in ("replay","binary64_literal49","exact_dag_certificate")):
            raise ValueError("unexpected preloaded science")
        sys.path.insert(0,str(root/"source"))
        module=importlib.import_module("replay")
        for name in ("replay","binary64_literal49","exact_dag_certificate"):
            if Path(sys.modules[name].__file__).resolve()!=root/"source"/(name+".py"):
                raise ValueError("authenticated module origin")
        result=module.replay(originals["fixed48_package"],originals["GD128_archive"],
                             p,budget,journal.emit,work)
        report["body_result"]=result
        budget()
        if result["status"]!="COMPLETE_FIXED_ENDPOINT_SEMANTIC_REPLAY": raise ValueError("complete body status")
        report["status"]="COMPLETE"
    except BaseException as exc:
        report["error"]={"type":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(limit=16),"code":getattr(exc,"code",None),
            "details":getattr(exc,"details",None),"primitive_prefix":getattr(exc,"prefix",None)}
    finally:
        try:
            if source_raw:
                source_after={name:read(root/name,1048576,p["source_files"][name]) for name in source_raw}
                report["source_bytes_unchanged"]=source_after==source_raw
                if source_after!=source_raw:raise ValueError("science source changed")
            budget()
        except BaseException as exc:
            report["status"]="FAILED"
            report["finalization_error"]={"type":type(exc).__name__,"message":str(exc)}
        report["journal"]=journal.receipt()
        report["pending_emit_record"]=journal.pending
        report["body_cpu_before_final_write"]=time.process_time()
        report["body_wall_before_final_write"]=time.monotonic()-_STARTED
        report["cost_scope"]="Child process prefix; final result write/exit and complete archive covered only by the independent owner/wait4."
        journal.close()
        final=encode(report)
        if len(final)>2097152:raise RuntimeError("bounded full result/failure receipt")
        write(out/"RESULT.json",final)
    print(json.dumps({"status":report["status"],"result":pin(final)},sort_keys=True),flush=True)
    return 0 if report["status"]=="COMPLETE" else 1

if __name__=="__main__":
    raise SystemExit(main())

