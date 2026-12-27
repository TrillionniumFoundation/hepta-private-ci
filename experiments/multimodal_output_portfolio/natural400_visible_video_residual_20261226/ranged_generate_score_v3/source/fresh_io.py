"""Small create-only IO. Returned originals are written before semantic assertions."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("Duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def relative(root,name):
    if type(name) is not str or name.startswith("/") or any(x in ("",".","..") for x in name.split("/")):
        raise ValueError("Canonical relative name")
    p=Path(root)
    for part in name.split("/"):
        p=p/part
        if p.is_symlink():raise ValueError("Symlink input or output")
    return p
def stable(path,cap):
    p=Path(path)
    if not p.is_absolute() or any(q.is_symlink() for q in (p,*p.parents)):raise ValueError("Absolute nonsymlink path")
    with p.open("rb") as handle:
        a=os.fstat(handle.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("Bounded regular input")
        raw=handle.read(cap+1);b=os.fstat(handle.fileno())
    token=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Input changed")
    return raw
def checked(root,record,cap):
    if type(record) is not dict or set(record)!={"name","bytes","sha256"}:raise ValueError("Exact file descriptor")
    raw=stable(relative(root,record["name"]),cap)
    if len(raw)!=record["bytes"] or hashlib.sha256(raw).hexdigest()!=record["sha256"]:raise ValueError("Original bytes differ")
    return raw
def write(path,raw):
    if type(raw) is not bytes:raise TypeError("Complete original bytes")
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    if any(q.is_symlink() for q in (p,*p.parents)):raise ValueError("Nonsymlink output")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    error=None
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if type(n) is not int or not 0<n<=len(view):raise OSError("Nonprogressing write")
            view=view[n:]
        os.fsync(fd)
    except BaseException as exc:error=exc
    finally:
        try:os.close(fd)
        except BaseException as exc:
            if error is None:error=exc
    if error is not None:raise error
    if stable(p,len(raw))!=raw:raise OSError("Complete output readback mismatch")
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def file_hash(path,cap,check):
    p=Path(path);h=hashlib.sha256();m=hashlib.md5(usedforsecurity=False);n=0
    if any(q.is_symlink() for q in (p,*p.parents)):raise ValueError("Nonsymlink original")
    with p.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<a.st_size<=cap:raise ValueError("Bounded original")
        while True:
            check();chunk=f.read(1048576)
            if not chunk:break
            n+=len(chunk);h.update(chunk);m.update(chunk)
        b=os.fstat(f.fileno())
    if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns) or n!=a.st_size:
        raise ValueError("Original file changed during hashing")
    return {"bytes":n,"sha256":h.hexdigest(),"md5":m.hexdigest()}
class Output:
    def __init__(self,root,seconds,cap):
        self.root=Path(root)
        if not self.root.is_absolute() or self.root.resolve()!=self.root:raise ValueError("Canonical owned output")
        self.root.mkdir(parents=False,exist_ok=False)
        self.start=time.monotonic();self.deadline=self.start+seconds;self.cap=cap
        self.bytes=0;self.files=[];self.sequence=0;self.pending=None
    def check(self):
        if time.monotonic()>=self.deadline or self.bytes>=self.cap:raise RuntimeError("Before-next-operation resource boundary")
    def put(self,name,raw):
        # No deadline gate here: a completed caller return must first be retained.
        self.pending=name
        if type(raw) is not bytes or self.bytes+len(raw)>self.cap:raise RuntimeError("Output byte admission after capture; prefix remains")
        record={"name":name,**write(relative(self.root,name),raw)}
        self.files.append(record);self.bytes+=len(raw);self.pending=None
        return record
    def json(self,name,value):return self.put(name,canonical(value))
    def record(self,tag,value):
        self.sequence+=1
        return self.json("records/%06d_%s.json"%(self.sequence,tag),value)
    def finish(self,status,error=None):
        # Final controls have an independent 1 MiB reserve and are attempted separately.
        failures=[];report={"status":status,"error":error,"files":list(self.files),
            "pending":self.pending,"bytes":self.bytes,"wall_seconds":time.monotonic()-self.start,
            "finalization_errors":failures}
        result=None
        try:result=write(self.root/"PROCESS.json",canonical(report))
        except BaseException as e:failures.append({"stage":"process","error":repr(e)})
        try:write(self.root/"OUTPUT_INDEX.json",canonical({"members":self.files,
            "process":result,"finalization_errors":failures}))
        except BaseException as e:failures.append({"stage":"manifest","error":repr(e)})
        if failures:
            try:write(self.root/"FINALIZATION_FAILURE.json",canonical(failures))
            except BaseException:pass
        if status!="PASSED" or failures:raise RuntimeError("Phase did not finish successfully")
        return report
