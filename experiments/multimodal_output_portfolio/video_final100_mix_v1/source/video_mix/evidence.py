"""Same-fd input identities; bounded create-only outputs; primary/cleanup separation."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback
from . import config

def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def metadata(st):
    return {name:str(getattr(st,name)) for name in
        ("st_dev","st_ino","st_mode","st_uid","st_gid","st_nlink","st_size","st_mtime_ns","st_ctime_ns")}

class Evidence:
    def __init__(self,root,deadline):
        self.root=Path(root);self.out=self.root/"output"
        self.out.mkdir(exist_ok=False)
        self.deadline=deadline
        self.normal_written=0;self.emergency_written=0;self.read_bytes=0
        self.records=[];self.artifacts=[];self.checks=[]
        self.archive_reads=[];self.archive_decoded_bytes=0
        self.first_error=None;self.cleanup_errors=[]

    def checkpoint(self):
        if time.monotonic()>=self.deadline:
            raise TimeoutError("fixed diagnostic cooperative deadline")

    def error(self,exc,where,cleanup=False):
        row={"where":where,"type":type(exc).__name__,"message":None,"traceback":None}
        if cleanup or self.first_error is not None:self.cleanup_errors.append(row)
        else:self.first_error=row
        try:
            row.update(message=str(exc),traceback=traceback.format_exception(type(exc),exc,exc.__traceback__))
        except BaseException as secondary:
            self.cleanup_errors.append({"where":where+":format","type":type(secondary).__name__})

    def require(self,condition,label,detail=None):
        self.checks.append({"label":label,"passed":bool(condition),"detail":detail})
        if not condition:raise ValueError(label)

    def read(self,name,expected=None,cap=4*1024*1024):
        self.checkpoint()
        if Path(name).is_absolute() or ".." in Path(name).parts:raise ValueError("relative input")
        fd=None;primary=None
        row={"path":name,"started":True,"complete":False}
        self.records.append(row)
        try:
            fd=os.open(self.root/name,os.O_RDONLY|os.O_NOFOLLOW);before=os.fstat(fd)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>cap
                    or self.read_bytes+before.st_size>config.READ_CAP):
                raise ValueError("bounded regular input")
            chunks=[];left=before.st_size
            while left:
                block=os.read(fd,min(65536,left))
                if not block:raise EOFError("short input read")
                chunks.append(block);left-=len(block);self.read_bytes+=len(block)
            after=os.fstat(fd);raw=b"".join(chunks)
            row.update(before=metadata(before),after=metadata(after),bytes=len(raw),
                       sha256=hashlib.sha256(raw).hexdigest())
            if row["before"]!=row["after"]:raise ValueError("input changed during read")
            if expected is not None and {k:row[k] for k in ("bytes","sha256")}!=expected:
                raise ValueError("input pin mismatch")
            row["complete"]=True
            return raw
        except BaseException as exc:
            primary=exc;self.error(exc,"read:"+name);raise
        finally:
            if fd is not None:
                try:os.close(fd)
                except BaseException as exc:
                    self.error(exc,"read-close:"+name,primary is not None)
                    if primary is None:raise

    def write(self,name,raw,emergency=False):
        if Path(name).name!=name or type(raw) is not bytes:raise ValueError("flat output bytes")
        spent=self.emergency_written if emergency else self.normal_written
        cap=config.EMERGENCY_WRITE_CAP if emergency else config.NORMAL_WRITE_CAP
        if len(raw)>config.SINGLE_WRITE_CAP or spent+len(raw)>cap:
            raise ValueError("reserved output cap")
        if emergency:self.emergency_written+=len(raw)
        else:self.normal_written+=len(raw)
        row={"file":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
             "started":True,"complete":False,"written":0,"emergency":emergency}
        self.artifacts.append(row);fd=None;primary=None
        try:
            fd=os.open(self.out/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            while row["written"]<len(raw):
                n=os.write(fd,raw[row["written"]:])
                if n<=0:raise OSError("short output write")
                row["written"]+=n
            os.fsync(fd);row["complete"]=True
        except BaseException as exc:
            primary=exc;self.error(exc,"write:"+name);raise
        finally:
            if fd is not None:
                try:os.close(fd)
                except BaseException as exc:
                    self.error(exc,"write-close:"+name,primary is not None)
                    if primary is None:raise
        return dict(row)

    def json(self,name,value,emergency=False):
        return self.write(name,canonical(value),emergency)
