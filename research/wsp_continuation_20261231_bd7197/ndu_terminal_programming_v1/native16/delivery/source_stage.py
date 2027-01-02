"""Create-only source transport, stdlib/AST/bytes only; no SDK or source imports."""
import time
START=time.monotonic()
import ast,base64,hashlib,json,os,resource,signal,stat,sys,zlib
from pathlib import PurePosixPath
PARENT="/home/qian-qi/HeptaRuntimeTasks"
NAME="wsp-ndu-terminal-gap-bd719729-v1"
ROOT=PARENT+"/"+NAME
COMPRESSED_BYTES=121145
COMPRESSED_SHA="397267e12d40407ee8a43fe2762a979fd366a68ab314fca8e0615439c1086675"
EXPANDED_BYTES=1757347
EXPANDED_SHA="0e80501a65b7b27caf7b14de872c1cdd40b63533af9ac3c1a8166a77e7cc89a5"
FREEZE_SHA="057727cd47dcddd36167cd9eef1e926c55ec2515687c380a939cc8e9519c9ad3"
def need(v,c):
    if not v:raise ValueError(c)
def sha(b):return hashlib.sha256(b).hexdigest()
def due():need(time.monotonic()-START<85,"STAGE_WORK_BOUND")
def stop(*_):raise TimeoutError("source stage only wall/CPU")
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.setitimer(signal.ITIMER_REAL,max(.001,85-(time.monotonic()-START)))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_CPU,(12,14))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
os.umask(0o077)
raw_stdin=sys.stdin.buffer.read(200001);need(len(raw_stdin)<=200000,"COMPRESSED_STDIN_BOUND")
message=json.loads(raw_stdin)
need(set(message)=={"schema","compressed_base64"} and
 message["schema"]=="hepta.ndu-terminal-gap16.compressed-source.v1","TRANSPORT_SCHEMA")
compressed=base64.b64decode(message["compressed_base64"],validate=True)
need(len(compressed)==COMPRESSED_BYTES and sha(compressed)==COMPRESSED_SHA,"COMPRESSED_IDENTITY")
decoder=zlib.decompressobj();raw=decoder.decompress(compressed,EXPANDED_BYTES+1)
need(len(raw)==EXPANDED_BYTES and sha(raw)==EXPANDED_SHA and decoder.eof and
 not decoder.unused_data and not decoder.unconsumed_tail and decoder.flush()==b"","ONE_EXACT_ZLIB_FRAME")
p=json.loads(raw)
need(set(p)=={"schema","root","source_freeze_sha256","files"} and
 p["schema"]=="hepta.ndu-terminal-gap16.source-payload.v1" and
 p["root"]==ROOT and p["source_freeze_sha256"]==FREEZE_SHA,"FIXED_PAYLOAD_ROOT")
need(type(p["files"]) is list and len(p["files"])==30,"THIRTY_EXACT_MEMBERS")
members={};ast_rows=[]
for row in p["files"]:
    need(type(row) is dict and set(row)=={"path","bytes","sha256","utf8"},"MEMBER_DESCRIPTOR")
    path=row["path"];q=PurePosixPath(path)
    need(type(path) is str and path and not q.is_absolute() and q.as_posix()==path and
         all(x not in ("",".","..") for x in q.parts) and "\\" not in path and
         all(all(c.isascii() and (c.isalnum() or c in "._-") for c in part) for part in q.parts),
         "STRICT_RELATIVE_MEMBER")
    need(path not in members and type(row["bytes"]) is int and 0<=row["bytes"]<=1048576 and
         type(row["utf8"]) is str,"MEMBER_BOUND")
    data=row["utf8"].encode("utf-8")
    need(len(data)==row["bytes"] and sha(data)==row["sha256"],"FULL_MEMBER_IDENTITY")
    members[path]=(row,data)
    if path.startswith("source/") and path.endswith(".py"):
        ast.parse(data,filename=path);ast_rows.append(path)
    due()
need(len(ast_rows)==10,"TEN_PYTHON_AST_ONLY")
for path in members:
    need(not any(str(x) in members for x in PurePosixPath(path).parents if str(x)!="."),"NO_FILE_DIRECTORY_COLLISION")
freeze_raw=members["SOURCE_FREEZE.json"][1];need(sha(freeze_raw)==FREEZE_SHA,"FREEZE_IDENTITY")
freeze=json.loads(freeze_raw)
need(freeze["schema"]=="hepta.ndu-terminal-gap16.source-freeze.v1" and
 freeze["scientific_execution_admitted"] is False and len(freeze["files"])==28,"SOURCE_FREEZE_DOMAIN")
frozen={r["path"]:(r["bytes"],r["sha256"]) for r in freeze["files"]}
expected={k:(r["bytes"],r["sha256"]) for k,(r,_) in members.items() if k not in ("SOURCE_FREEZE.json","MANIFEST.json")}
need(len(frozen)==28 and frozen==expected,"COMPLETE_FREEZE_MEMBERSHIP")
manifest=json.loads(members["MANIFEST.json"][1])
manifest_map={r["path"]:(r["bytes"],r["sha256"]) for r in manifest["files"]}
need(len(manifest_map)==29 and manifest_map=={k:(r["bytes"],r["sha256"]) for k,(r,_) in members.items() if k!="MANIFEST.json"},
 "COMPLETE_SOURCE_MANIFEST")
need(os.path.realpath(PARENT)==PARENT,"REAL_TASKS_PARENT")
parent=os.open(PARENT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
rootfd=None;fds={};directory_ids={}
def fdid(fd):
    s=os.fstat(fd);need(stat.S_ISDIR(s.st_mode),"HELD_DIRECTORY");return (s.st_dev,s.st_ino)
def directory(parts):
    current=rootfd;prefix=[]
    for part in parts:
        prefix.append(part);key="/".join(prefix)
        if key not in fds:
            try:os.mkdir(part,0o700,dir_fd=current)
            except FileExistsError:pass
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=current)
            before=os.stat(part,dir_fd=current,follow_symlinks=False)
            need(stat.S_ISDIR(before.st_mode) and (before.st_dev,before.st_ino)==fdid(child),"DIRECTORY_NAME_FD")
            fds[key]=child;directory_ids[key]=(before.st_dev,before.st_ino)
            os.fsync(current)
        current=fds[key]
    return current
def put(path,data):
    parts=PurePosixPath(path).parts;d=directory(parts[:-1])
    fd=os.open(parts[-1],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=d)
    try:
        at=0
        while at<len(data):
            n=os.write(fd,data[at:at+65536]);need(n>0,"WRITE_PROGRESS");at+=n;due()
        os.fsync(fd);s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==len(data),"NEW_REGULAR_FILE")
        os.lseek(fd,0,os.SEEK_SET);at=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            need(b==data[at:at+len(b)],"FULL_WRITE_READBACK");at+=len(b);due()
        after=os.stat(parts[-1],dir_fd=d,follow_symlinks=False)
        need(at==len(data) and (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"FINAL_FILE_NAME_FD")
    finally:os.close(fd)
    os.fsync(d)
try:
    due();os.mkdir(NAME,0o700,dir_fd=parent)
    rootfd=os.open(NAME,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=parent)
    root_id=fdid(rootfd);os.fsync(parent)
    intent={"schema":"hepta.ndu-terminal-gap16.source-stage-intent.v1","root":ROOT,
      "source_freeze_sha256":FREEZE_SHA,"compressed_sha256":COMPRESSED_SHA,"payload_sha256":EXPANDED_SHA,
      "intended_files":30,"Python_AST_count":10,"SDK_calls":0,"VM_calls":0,"native_calls":0,
      "author_generation_calls":0,"automatic_retry":False}
    put("SOURCE_STAGE_INTENT.json",(json.dumps(intent,sort_keys=True,indent=2)+"\n").encode())
    for path,(row,data) in sorted(members.items()):put(path,data)
    # Reopen the exact leaves through held directory descriptors and hash again.
    for path,(row,data) in sorted(members.items()):
        parts=PurePosixPath(path).parts;d=directory(parts[:-1])
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=d)
        try:
            before=os.fstat(fd);h=hashlib.sha256();size=0
            while True:
                b=os.read(fd,65536)
                if not b:break
                size+=len(b);h.update(b);due()
            after=os.fstat(fd);leaf=os.stat(parts[-1],dir_fd=d,follow_symlinks=False)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
                 (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
                 (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)==
                 (leaf.st_dev,leaf.st_ino,leaf.st_size,leaf.st_mtime_ns,leaf.st_ctime_ns),"FINAL_SOURCE_STABLE")
            need(size==row["bytes"] and h.hexdigest()==row["sha256"],"FINAL_SOURCE_HASH")
        finally:os.close(fd)
    nowroot=os.stat(NAME,dir_fd=parent,follow_symlinks=False)
    need(stat.S_ISDIR(nowroot.st_mode) and (nowroot.st_dev,nowroot.st_ino)==root_id,"ROOT_NAME_FD_FINAL")
    result={**intent,"schema":"hepta.ndu-terminal-gap16.source-stage-result.v1","status":"materialized",
      "materialized_files":30,"materialized_bytes":sum(r["bytes"] for r,_ in members.values()),
      "all_full_readbacks_and_hashes":True,"source_freeze_members":28,
      "elapsed_before_result_fsync_seconds":time.monotonic()-START,
      "actual_external_exit_required":True,"scientific_execution_admitted":False}
    put("SOURCE_STAGE_RESULT.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    for fd in fds.values():os.fsync(fd)
    os.fsync(rootfd);os.fsync(parent);due()
    print(json.dumps(result,sort_keys=True))
finally:
    for fd in reversed(list(fds.values())):os.close(fd)
    if rootfd is not None:os.close(rootfd)
    os.close(parent)
