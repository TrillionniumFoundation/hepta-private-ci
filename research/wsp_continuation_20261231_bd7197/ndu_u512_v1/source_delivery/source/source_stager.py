"""Create-only byte stage for a Root-supplied, hash-bound NDU source ZIP."""
import time
START_NS=time.monotonic_ns()
import ast,base64,hashlib,io,json,os,resource,signal,stat,sys,traceback,zipfile
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ndu-u512-bound-bd719729-v1")
def need(v,c):
    if not v:raise ValueError(c)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def create(p,raw):
    need(p.resolve()==p and len(raw)<=8*1024**2,"NO_SYMLINK_BOUNDED_DESTINATION")
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:f.write(raw);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def main():
    def stop(*_):raise TimeoutError("NDU source stage wall/CPU")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    deadline=START_NS+30_000_000_000
    signal.setitimer(signal.ITIMER_REAL,max(.001,(deadline-time.monotonic_ns())/1e9))
    resource.setrlimit(resource.RLIMIT_CPU,(10,11))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
    raw=sys.stdin.buffer.read(1048577);need(len(raw)<=1048576,"MAX_1M_STDIN")
    payload=json.loads(raw)
    need(payload["schema"]=="hepta.ndu-u512.source-stage-payload.v1","STAGE_PAYLOAD_SCHEMA")
    packed=base64.b64decode(payload["package"]["base64"],validate=True)
    need(len(packed)==payload["package"]["bytes"] and sha(packed)==payload["package"]["sha256"],
         "EXACT_PACKAGE_BYTES")
    need(ROOT.parent.resolve()==ROOT.parent and not ROOT.exists(),"NEW_TASK_ROOT_ONLY")
    names=set();contents={};ast_files=[];total=0
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        infos=z.infolist();need(1<=len(infos)<=161,"SOURCE_MEMBER_BOUND")
        for i in infos:
            need(time.monotonic_ns()<deadline,"STAGE_ORIGINAL_DEADLINE")
            p=Path(i.filename);mode=i.external_attr>>16
            need(not i.is_dir() and not p.is_absolute() and ".." not in p.parts and
                 p.as_posix()==i.filename and "\\" not in i.filename and i.filename not in names,
                 "SAFE_UNIQUE_RELATIVE_MEMBERS")
            need(i.create_system==3 and stat.S_ISREG(mode) and stat.S_IMODE(mode)==0o600,
                 "EXPLICIT_REGULAR_0600_SOURCE_ZIP")
            need(i.file_size<=8*1024**2 and not i.flag_bits&1,"BOUNDED_UNENCRYPTED_MEMBER")
            b=z.read(i);need(len(b)==i.file_size,"CRC_AND_EXTENT")
            names.add(i.filename);contents[i.filename]=b;total+=len(b)
            need(total<=4*1024**2,"TOTAL_SOURCE_BYTES")
    sf=contents["SOURCE_FREEZE.json"]
    need(len(sf)==payload["source_freeze"]["bytes"] and sha(sf)==payload["source_freeze"]["sha256"],
         "SOURCE_FREEZE_RAW")
    freeze=json.loads(sf)
    need(freeze["schema"]=="hepta.ndu-u512.source-freeze.v1" and
         freeze["scientific_execution_admitted"] is False,"SOURCE_ONLY_FREEZE")
    rows=freeze["files"]
    need(len({x["path"] for x in rows})==len(rows) and
         set(contents)=={"SOURCE_FREEZE.json"}|{x["path"] for x in rows},"EXACT_CLOSURE_MEMBERS")
    for d in rows:
        b=contents[d["path"]]
        need(len(b)==d["bytes"] and sha(b)==d["sha256"],"EXACT_BOUND_MEMBER")
        if d["path"].startswith("source/") and d["path"].endswith(".py"):
            ast.parse(b,filename=str(ROOT/d["path"]));ast_files.append(d["path"])
    ROOT.mkdir(mode=0o700)
    created=[]
    try:
        create(ROOT/"SOURCE_STAGE_INTENT.json",wire({
          "schema":"hepta.ndu-u512.source-stage-intent.v1","payload_sha256":sha(raw),
          "package":{k:payload["package"][k] for k in ("bytes","sha256")},
          "source_freeze":payload["source_freeze"],"no_SDK_or_case_import":True,"retry":False}))
        for name,b in sorted(contents.items()):
            need(time.monotonic_ns()<deadline,"SOURCE_WRITE_DEADLINE")
            p=ROOT/name;create(p,b)
            fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
            try:
                st=os.fstat(fd)
                with os.fdopen(fd,"rb",closefd=False) as f:readback=f.read(len(b)+1)
                need(stat.S_ISREG(st.st_mode) and st.st_size==len(b) and
                     stat.S_IMODE(st.st_mode)==0o600 and readback==b,"EXACT_FSYNC_READBACK")
            finally:os.close(fd)
            created.append({"path":str(p),"bytes":len(b),"sha256":sha(b)})
        receipt={"schema":"hepta.ndu-u512.source-stage-receipt.v1","stage_pass":True,
          "files":created,"file_count":len(created),"bytes":total,"source_freeze":payload["source_freeze"],
          "package":{k:payload["package"][k] for k in ("bytes","sha256")},
          "Python_AST_only":ast_files,"Python_AST_count":len(ast_files),
          "SDK_imports":0,"case_reference_calls":0,"Hepta_parse_compile_VM_native":0,
          "scientific_execution_admitted":False,
          "elapsed_before_receipt_fsync_seconds":(time.monotonic_ns()-START_NS)/1e9,
          "CPU_prefix_since_process_start_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime+
             resource.getrusage(resource.RUSAGE_SELF).ru_stime}
        create(ROOT/"SOURCE_STAGE_RECEIPT.json",wire(receipt))
        need(time.monotonic_ns()<deadline,"STAGE_FSYNC_WITHIN_BOUND")
        print(json.dumps({"stage_pass":True,"source_freeze":payload["source_freeze"],
              "files":len(created),"receipt":str(ROOT/"SOURCE_STAGE_RECEIPT.json")},sort_keys=True))
        return 0
    except BaseException as exc:
        try:create(ROOT/"SOURCE_STAGE_FAILURE.json",wire({"schema":"hepta.ndu-u512.source-stage-failure.v1",
              "created":created,"error":str(exc),"traceback":traceback.format_exc(),"retry":False}))
        except BaseException:pass
        raise
if __name__=="__main__":raise SystemExit(main())
