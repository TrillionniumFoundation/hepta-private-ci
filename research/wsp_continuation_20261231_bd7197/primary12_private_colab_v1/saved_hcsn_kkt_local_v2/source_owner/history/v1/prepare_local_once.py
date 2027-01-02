"""Root-only metadata: hashes and Python AST/compile-only; never import audit modules."""
import time
START=time.monotonic()
import os,sys,signal,resource
def stop(signum,unused):
    try:os.write(2,b"PRIMARY12_METADATA_HARD_STOP; retain metadata_once\n")
    finally:os._exit(124)
for s in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM):signal.signal(s,stop)
resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.setitimer(signal.ITIMER_REAL,max(.001,START+10-time.monotonic()))
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import ast,argparse,json,hashlib,stat
from pathlib import Path
ROOT=Path("/workspace/scratch/bd719729a748/shadow_artifacts/primary12_saved_kkt_local_v1")
KEY="wsp-bd719729-primary12-hcsn-saved-kkt-local-once-v1"
READ_BYTES=0
def need(x,m):
    if not x:raise ValueError(m)
def due():need(time.monotonic()<START+9,"METADATA_WORK_DEADLINE")
def unique(ps):
    d={}
    for k,v in ps:need(k not in d,"DUPLICATE_KEY");d[k]=v
    return d
def parse(b):
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("NONFINITE")))
def digest(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(p,cap=4<<20):
    global READ_BYTES
    due();p=Path(p);need(p.is_absolute() and p.resolve(strict=True)==p,"CANONICAL_READ")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and 0<=a.st_size<=cap,"READ_SIZE")
        chunks=[];n=0
        while True:
            due();b=os.read(fd,min(1<<20,cap-n+1))
            if not b:break
            n+=len(b);READ_BYTES+=len(b);need(n<=cap and READ_BYTES<=128<<20,"READ_TOTAL")
            chunks.append(b)
        z=os.fstat(fd);need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
            (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and n==a.st_size,"STABLE_READ")
        return b"".join(chunks)
    finally:os.close(fd)
def rel(s):
    need(type(s) is str and "\0" not in s and 0<len(s)<=512,"RELATIVE_STRING")
    p=Path(s);need(not p.is_absolute() and p.as_posix()==s and all(v not in ("",".","..") for v in p.parts),"RELATIVE_PATH")
    return p
def bound(p,d,cap=4<<20):
    b=read(p,cap);need(digest(b)=={"bytes":d["bytes"],"sha256":d["sha256"]},"BOUND_BYTES");return b
def syncdir(p):
    fd=os.open(p,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(p,v):
    b=(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
    need(len(b)<=4<<20,"OUTPUT_SIZE")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(b);n=0
        while n<len(b):
            q=os.write(fd,view[n:]);need(q>0,"WRITE_PROGRESS");n+=q
        os.fsync(fd)
    finally:os.close(fd)
    syncdir(p.parent);return digest(b)
def source_check(sf):
    seen=set();raws={};total=0
    need(type(sf["files"]) is list and 1<=len(sf["files"])<=64,"SOURCE_COUNT")
    for d in sf["files"]:
        p=rel(d["path"]);need(str(p) not in seen,"SOURCE_DUPLICATE");seen.add(str(p))
        total+=d["bytes"];need(total<=2<<20,"SOURCE_TOTAL")
        raws[str(p)]=bound(ROOT/p,d)
    return raws
def runtime_check(e):
    need(e["schema"]=="hepta.primary12-hcsn.local-runtime-binding.v1" and
         sys.version==e["python_version"] and list(sys.version_info[:3])==e["version_info"]==[3,12,16] and
         sys.executable==e["nominal_executable"] and str(Path(sys.executable).resolve())==e["regular_executable"],"INTERPRETER")
    need(list(sys.path)==e["startup_sys_path"] and sys.flags.isolated==1 and
         sys.dont_write_bytecode and not sys.flags.optimize,"STARTUP_ROUTE")
    need(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH"),"LOADER_OVERRIDES")
    ds=e["runtime_key_files"];need(type(ds) is list and len(ds)==e["runtime_key_file_count"]<=512,"RUNTIME_COUNT")
    seen=set();total=0
    for d in ds:
        need(d["path"] not in seen,"RUNTIME_DUPLICATE");seen.add(d["path"]);total+=d["bytes"]
        need(total<=64<<20,"RUNTIME_TOTAL");bound(Path(d["path"]),d,64<<20)
    need(total==e["runtime_key_file_bytes"],"RUNTIME_AGGREGATE")
    return {"files":len(ds),"bytes":total,"all_hashes_equal":True}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source-freeze-sha256",required=True)
    p.add_argument("--input-bindings-sha256",required=True)
    p.add_argument("--runtime-binding-sha256",required=True)
    args=p.parse_args()
    need(Path(__file__).resolve()==ROOT/"source/prepare_local_once.py" and ROOT.resolve()==ROOT,"FIXED_ROOT")
    out=ROOT/"metadata_once";need(not out.exists(),"ONE_METADATA_IDENTITY")
    out.mkdir(mode=0o700);syncdir(ROOT)
    try:
        sraw=read(ROOT/"SOURCE_FREEZE.json");need(digest(sraw)["sha256"]==args.source_freeze_sha256,"ROOT_SOURCE_SHA")
        sf=parse(sraw);need(sf["schema"]=="hepta.primary12-hcsn.saved-domain-owner-freeze.v1" and sf["execution_id"]==KEY,"SOURCE_SCHEMA")
        raw=source_check(sf);need(digest(raw["INPUT_BINDINGS.json"])["sha256"]==args.input_bindings_sha256 and
             digest(raw["RUNTIME_BINDING.json"])["sha256"]==args.runtime_binding_sha256,"ROOT_INPUT_RUNTIME_SHA")
        e=parse(raw["RUNTIME_BINDING.json"]);observed=runtime_check(e)
        ib=parse(raw["INPUT_BINDINGS.json"]);d=ib["outer_archive"]
        need(d["local_path"]=="/workspace/scratch/bd719729a748/wsp_active_20270101/recovered_r29/Primary12_First_Run_Complete_Failure_v1.private.zip" and
             d["bytes"]==1592042 and d["sha256"]=="d91afbe430736aefd9d98c46ded79d2717832da2e1e4884a200edc813b292f93","ORIGINAL_ARCHIVE")
        bound(Path(d["local_path"]),d,2<<20)
        parsed=[]
        for name in ("source/run_saved_audit_once.py","source/prepare_local_once.py",
                     "source/saved_custody.py","source/saved_kkt_core.py"):
            b=raw[name]
            t=ast.parse(b,filename=name);compile(t,name,"exec",dont_inherit=True,optimize=0);parsed.append(name)
        source_check(sf);need(runtime_check(e)==observed,"RUNTIME_POSTCHECK")
        bound(Path(d["local_path"]),d,2<<20)
        need(not any(n in sys.modules for n in ("numpy","scipy","torch","hepta","saved_kkt_core","saved_custody")),"NO_TARGET_OR_FRAMEWORK_IMPORT")
        due()
        v={"schema":"hepta.primary12-hcsn.saved-domain-metadata.v1","execution_id":KEY,
          "metadata_success":True,"source_freeze_sha256":args.source_freeze_sha256,
          "input_bindings_sha256":args.input_bindings_sha256,"runtime_binding_sha256":args.runtime_binding_sha256,
          "runtime":observed,"source_bindings":len(sf["files"]),"sources_parsed_and_compile_only":parsed,
          "original_archive":{"bytes":d["bytes"],"sha256":d["sha256"]},
          "private_archive_byte_hash_only":True,"archive_members_decoded":0,"target_imports":0,
          "target_calls":0,"saved_KKT_audit_admitted":False,"actual_external_exit_required":True,
          "input_read_bytes_before_result":READ_BYTES,"elapsed_before_result_fsync":time.monotonic()-START}
        result=create(out/"METADATA_RESULT.json",v);due()
        print(json.dumps({"status":"METADATA_ONLY_COMPLETED","result":result,"target_calls":0,
           "elapsed_after_result_fsync":time.monotonic()-START,"external_exit_required":True}),flush=True)
        return 0
    except BaseException as exc:
        try:create(out/"METADATA_FAILURE.json",{"status":"failed","error_type":type(exc).__name__,"error":str(exc)[:2048],"target_calls":0,"no_retry":True})
        except BaseException:pass
        raise
if __name__=="__main__":raise SystemExit(main())
