"""Create-only transport and entry to one frozen same-forward qualification."""
import time
BEGIN=time.monotonic()
import os, sys, stat, json, hashlib
from pathlib import Path

ROOT=Path("/home/qian-qi/ndu-hia-same-forward-node-282018-r343-v1")
FREEZE_SHA256="ced221f5048b39a4567fcc50db0c6dcd73c735c205b485ec6427e5959fd38aae"
OUT={"schema":"ndu.hia.same-forward.bootstrap.v1","complete":False,
     "created":{},"auxiliary":[],"read_bytes":0,"write_bytes":0,
     "first_error":None,"late_errors":[]}
ERROR_OBJECTS=[]

def failure(where,error):
    if any(error is old for old in ERROR_OBJECTS):return
    ERROR_OBJECTS.append(error)
    row={"where":where,"type":type(error).__name__,"message":str(error)}
    if OUT["first_error"] is None:OUT["first_error"]=row
    else:OUT["late_errors"].append(row)

def check():
    if time.monotonic()>=BEGIN+500:raise TimeoutError("absolute work deadline")
    if OUT["read_bytes"]>8*1024*1024 or OUT["write_bytes"]>8*1024*1024:
        raise ValueError("bootstrap IO limit")

def metadata(s):
    return [str(x) for x in (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,
                            s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)]

def unique(pairs):
    value={}
    for key,item in pairs:
        if key in value:raise ValueError("duplicate JSON key")
        value[key]=item
    return value

def reject_constant(value):
    raise ValueError("non-finite JSON constant "+value)

def put(path,data):
    check()
    if not path.is_relative_to(ROOT):raise ValueError("private path only")
    fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    primary=None;row=None
    try:
        at=0
        while at<len(data):
            check();n=os.write(fd,data[at:])
            if n<=0:raise OSError("short bootstrap write")
            at+=n;OUT["write_bytes"]+=n
        os.fsync(fd)
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
            raise ValueError("new ordinary single-link file")
        read=b"";at=0
        while at<len(data):
            check();part=os.pread(fd,min(65536,len(data)-at),at)
            if not part:raise ValueError("short bootstrap readback")
            read+=part;at+=len(part);OUT["read_bytes"]+=len(part)
        if (read!=data or os.pread(fd,1,len(data))
                or metadata(os.fstat(fd))!=metadata(before)
                or metadata(path.stat(follow_symlinks=False))!=metadata(before)):
            raise ValueError("bootstrap file readback/identity changed")
        row={"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
             "metadata_decimal":metadata(before)}
    except BaseException as error:
        primary=error;failure("create:"+str(path),error)
    finally:
        try:os.close(fd)
        except BaseException as error:
            failure("close:"+str(path),error)
            if primary is None:primary=error
    if primary is not None:raise primary
    return row

def main():
    made_root=False
    try:
        if os.path.lexists(ROOT):raise ValueError("fresh root already exists; no reuse/retry")
        raw=sys.stdin.buffer.read(1024*1024+1)
        OUT["read_bytes"]+=len(raw)
        if len(raw)>1024*1024:raise ValueError("stdin cap")
        payload=json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
        if (set(payload)!={"schema","source_freeze_text","files","root_acceptance_text"}
                or payload["schema"]!="ndu.hia.same-forward.payload.v1"):
            raise ValueError("closed payload")
        text=payload["source_freeze_text"]
        if hashlib.sha256(text.encode()).hexdigest()!=FREEZE_SHA256:
            raise ValueError("source freeze SHA256")
        freeze=json.loads(text,object_pairs_hook=unique,parse_constant=reject_constant)
        files=payload["files"]
        if not 1<=len(files)<=64 or len(files)!=len(freeze["files"]):
            raise ValueError("complete finite source count")
        if len({x["filename"] for x in files})!=len(files):
            raise ValueError("duplicate source path")
        if [x["filename"] for x in files]!=[x["filename"] for x in freeze["files"]]:
            raise ValueError("exact frozen source order")
        source=[]
        for value,pin in zip(files,freeze["files"]):
            if set(value)!={"filename","content"}:raise ValueError("source fields")
            name=Path(value["filename"])
            if (name.is_absolute() or ".." in name.parts
                    or str(name)!=value["filename"] or len(name.parts)>4):
                raise ValueError("source relative path")
            data=value["content"].encode("utf-8")
            if len(data)!=pin["bytes"] or hashlib.sha256(data).hexdigest()!=pin["sha256"]:
                raise ValueError("source bytes mismatch")
            source.append((value["filename"],data))
        if sum(len(x[1]) for x in source)>1572864:raise ValueError("1.5 MiB source cap")
        acceptance_text=payload["root_acceptance_text"]
        if type(acceptance_text) is not str or len(acceptance_text.encode())>65536:
            raise ValueError("bounded actual Root acceptance text required")
        acceptance=json.loads(acceptance_text,object_pairs_hook=unique,parse_constant=reject_constant)
        if (acceptance.get("accepted") is not True or acceptance.get("accepted_by")!="/root"
                or acceptance.get("source_freeze_sha256")!=FREEZE_SHA256):
            raise ValueError("actual Root acceptance must bind this source freeze")
        os.mkdir(ROOT,0o700);made_root=True
        directories=set()
        for name,_ in source:
            parent=(ROOT/name).parent
            while parent!=ROOT:
                directories.add(parent);parent=parent.parent
        for directory in sorted(directories,key=lambda p:(len(p.parts),str(p))):
            os.mkdir(directory,0o700)
        os.mkdir(ROOT/"tmp",0o700)
        for name,data in source:
            OUT["created"][name]=put(ROOT/name,data)
        own=sys.orig_argv[sys.orig_argv.index("-c")+1].encode("utf-8")
        for name,data in (("BOOTSTRAP.py",own),("REQUEST_STDIN.json",raw),
                          ("SOURCE_FREEZE.json",text.encode()),
                          ("ROOT_ACCEPTANCE.json",acceptance_text.encode())):
            OUT["auxiliary"].append(put(ROOT/name,data))
        OUT["complete"]=True
        receipt=(json.dumps(OUT,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        put(ROOT/"BOOTSTRAP.json",receipt)
        sys.path.insert(0,str(ROOT/"source"))
        from qualify import run
        return run(ROOT,freeze,OUT["created"],OUT,BEGIN)
    except BaseException as error:
        if OUT["first_error"] is None:failure("bootstrap/qualification-outer",error)
        else:failure("propagated-error",error)
        OUT["complete"]=False
        if made_root:
            try:
                body=(json.dumps(OUT,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
                put(ROOT/"BOOTSTRAP_FAILURE.json",body)
            except BaseException as late:
                failure("bootstrap-failure-retention",late)
        print(json.dumps(OUT,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
        return 1

raise SystemExit(main())
