"""Create-only source bytes and AST metadata. No target/module/SDK import.
The exact JSON stdin and argv digest are reviewed by Root before one dispatch.
"""
import time
START=time.monotonic()
import ast,base64,hashlib,json,os,resource,signal,stat,sys
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-guard48-finite-bd719729-v1")
LIMIT=1048576
def need(x,c):
    if not x:raise ValueError(c)
def sha(b):return hashlib.sha256(b).hexdigest()
def due():need(time.monotonic()<START+20,"SOURCE_STAGE_TOTAL_DEADLINE")
def stop(*_):raise TimeoutError("20 second source-only materialization")
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.setitimer(signal.ITIMER_REAL,max(.001,START+20-time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4*1048576,4*1048576))
resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
need(len(sys.argv)==3,"ARGS_FREEZE_SHA_AND_TRANSPORT_SHA")
raw=sys.stdin.buffer.read(LIMIT+1)
need(len(raw)<=LIMIT and sha(raw)==sys.argv[2],"EXACT_BOUNDED_TRANSPORT")
obj=json.loads(raw)
need(obj.get("schema")=="hepta.guard48-finite.source-transport.v1" and obj["root"]==str(ROOT)
     and obj["scientific_execution_admitted"] is False,"SOURCE_ONLY_TRANSPORT")
need(type(obj["files"]) is list and 1<=len(obj["files"])<=160,"BOUNDED_MEMBER_COUNT")
items={};total=0;asts=[]
for item in obj["files"]:
    due()
    need(set(item)=={"path","bytes","sha256","base64"},"EXACT_TRANSPORT_FIELDS")
    name=item["path"];p=Path(name)
    need(type(name) is str and not p.is_absolute() and ".." not in p.parts and "\\" not in name
         and p.as_posix()==name and name not in items,"STRICT_RELATIVE_PATH")
    need(type(item["bytes"]) is int and 0<=item["bytes"]<=LIMIT,"BOUND_MEMBER_BYTES")
    content=base64.b64decode(item["base64"],validate=True)
    need(len(content)==item["bytes"] and sha(content)==item["sha256"],"SOURCE_BYTES_SHA")
    total+=len(content);need(total<=LIMIT,"SOURCE_TOTAL_CAP")
    items[name]=(content,{k:item[k] for k in ("path","bytes","sha256")})
    if name.endswith(".py"):
        ast.parse(content,filename=str(ROOT/name));asts.append(name)
need("SOURCE_FREEZE.json" in items and sha(items["SOURCE_FREEZE.json"][0])==sys.argv[1],"EXACT_SOURCE_FREEZE")
freeze=json.loads(items["SOURCE_FREEZE.json"][0])
need(freeze.get("schema")=="hepta.guard48-finite.source-freeze.v1" and
     freeze["scientific_execution_admitted"] is False and
     len({x["path"] for x in freeze["files"]})==len(freeze["files"]) and
     freeze["files_count"]==len(freeze["files"]),"FROZEN_CLOSURE")
expected={x["path"]:x for x in freeze["files"]}
need(set(items)==set(expected)|{"SOURCE_FREEZE.json"} and
     sum(x["bytes"] for x in freeze["files"])==freeze["total_bound_bytes"],"EXACT_MEMBER_SET_AND_TOTAL")
for name,desc in expected.items():
    need(items[name][1]==desc,"FREEZE_DESCRIPTOR_MATCH")
need(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.version_info[:3]==(3,12,3),
     "ORIGINAL_ISOLATED_PYTHON")
need(ROOT.parent.is_dir() and ROOT.parent.resolve()==ROOT.parent and not ROOT.exists(),
     "FRESH_CANONICAL_SOURCE_ROOT")
due();ROOT.mkdir(mode=0o700);created=[];error=None
def save(path,content):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    need(path.parent.resolve()==path.parent,"NO_OUTPUT_PARENT_SYMLINK")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        pos=0
        while pos<len(content):
            wrote=os.write(fd,content[pos:]);need(wrote>0,"WRITE_PROGRESS");pos+=wrote
        os.fsync(fd)
    finally:os.close(fd)
    directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)
try:
    for name,(content,desc) in items.items():
        due();path=ROOT/name;save(path,content)
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_size==len(content),"REGULAR_READBACK")
            readback=bytearray()
            while True:
                b=os.read(fd,65536)
                if not b:break
                readback.extend(b);need(len(readback)<=len(content),"READBACK_EXTENT")
            after=os.fstat(fd)
            need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
                 (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
                 and bytes(readback)==content,"EXACT_STABLE_READBACK")
        finally:os.close(fd)
        created.append(desc)
    receipt={"schema":"hepta.guard48-finite.source-materialization.v1","status":"materialized",
      "source_freeze_sha256":sys.argv[1],"transport_sha256":sys.argv[2],"files":created,
      "file_count":len(created),"total_bytes":total,"Python_AST_files":asts,"Python_AST_count":len(asts),
      "source_postcheck":True,"SDK_calls":0,"target_compiles":0,"VM_calls":0,"native_calls":0,
      "case_reference_calls":0,"author_calls":0,"scientific_execution_admitted":False,
      "elapsed_prefix_before_receipt_fsync_seconds":time.monotonic()-START,"actual_external_exit_required":True}
    save(ROOT/"SOURCE_MATERIALIZATION.json",(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
    due();print(json.dumps({"status":"materialized","files":len(created),"AST":len(asts)},sort_keys=True))
except BaseException as exc:
    error={"type":type(exc).__name__,"message":str(exc)}
    if time.monotonic()<START+20:
        try:save(ROOT/"SOURCE_MATERIALIZATION_FAILURE.json",(json.dumps({"error":error,"completed_files":created,
          "no_retry":True,"source_only":True},sort_keys=True,indent=2)+"\n").encode())
        except BaseException:pass
    raise
