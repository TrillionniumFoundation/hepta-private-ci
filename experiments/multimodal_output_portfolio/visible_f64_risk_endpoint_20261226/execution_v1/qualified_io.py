"""Bounded create-only bytes, immutable reads, and exact-record durability."""
import hashlib
import json
import os
from pathlib import Path
import stat

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def dumps(value):
    return (json.dumps(value,ensure_ascii=True,sort_keys=True,indent=2,
                       allow_nan=False)+"\n").encode("ascii")

def regular_bytes(path,cap):
    path=Path(path)
    if path.is_symlink():
        raise ValueError("Symlink is outside this profile")
    info=path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size>cap:
        raise ValueError("Bounded regular file required: "+str(path))
    raw=path.read_bytes();after=path.stat()
    if len(raw)!=info.st_size or (info.st_ino,info.st_size,info.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError("File changed while reading")
    return raw

def write_all(path,raw,cap):
    if type(raw) is not bytes or len(raw)>cap:
        raise ValueError("Complete bytes exceed fixed file cap")
    path=Path(path)
    with path.open("xb",buffering=0) as stream:
        view=memoryview(raw)
        while view:
            written=stream.write(view)
            if type(written) is not int or written<=0 or written>len(view):
                raise OSError("Invalid or zero write progress")
            view=view[written:]
        os.fsync(stream.fileno())
    if regular_bytes(path,cap)!=raw:
        raise OSError("Complete write readback differs")
    return {"bytes":len(raw),"sha256":digest(raw)}

def put_json(path,value,cap=4194304):
    return write_all(path,dumps(value),cap)

def file_index(root,exclude=()):
    root=Path(root);excluded=set(exclude);result={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlink in original output")
        if path.is_dir():
            continue
        name=path.relative_to(root).as_posix()
        if name not in excluded:
            raw=regular_bytes(path,67108864)
            result[name]={"bytes":len(raw),"sha256":digest(raw)}
    return result

def check_index(root,members,exclude=()):
    actual=file_index(root,exclude)
    if actual!=members:
        raise ValueError("Complete manifest membership or bytes differ")
    return actual

def copy_members(source,destination,members):
    source=Path(source);destination=Path(destination);destination.mkdir()
    for name,identity in sorted(members.items()):
        rel=Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Relative frozen member required")
        raw=regular_bytes(source/rel,67108864)
        if {"bytes":len(raw),"sha256":digest(raw)}!=identity:
            raise ValueError("Frozen copy source differs: "+name)
        (destination/rel).parent.mkdir(parents=True,exist_ok=True)
        write_all(destination/rel,raw,67108864)

class Recorder:
    def __init__(self,root,limits,canonical_bytes):
        self.root=Path(root);self.root.mkdir()
        self.limits=limits;self.canonical_bytes=canonical_bytes
        self.attempted=0;self.completed=0;self.bytes=0
        self.members={};self.failures=[];self.last_stage=None

    def __call__(self,value):
        self.attempted+=1
        name=f"{self.completed:06d}.json";raw=None
        try:
            if self.failures:
                raise OSError("Previous retention failure remains latched")
            if type(value) is not dict or type(value.get("sequence")) is not int or value["sequence"]!=self.completed:
                raise ValueError("Exact global record sequence required")
            raw=self.canonical_bytes(value)
            if self.completed>=self.limits["record_count"] or self.bytes+len(raw)>self.limits["records_total_bytes"]:
                raise ValueError("Record count or total-byte cap")
            identity=write_all(self.root/name,raw,self.limits["record_max_bytes"])
            self.members[name]=identity
            self.completed+=1;self.bytes+=len(raw);self.last_stage=value.get("stage")
        except BaseException as error:
            partial=None
            try:
                path=self.root/name
                if path.is_file() and not path.is_symlink():
                    saved=regular_bytes(path,self.limits["record_max_bytes"])
                    partial={"bytes":len(saved),"sha256":digest(saved)}
            except BaseException as secondary:
                partial={"inspection_error":type(secondary).__name__+":"+str(secondary)}
            self.failures.append({"attempt":self.attempted,"sequence":self.completed,
                "record":name,"type":type(error).__name__,"message":str(error),
                "complete_expected":None if raw is None else {"bytes":len(raw),"sha256":digest(raw)},
                "actual_partial":partial})
            raise

    def state(self):
        return {"attempted":self.attempted,"completed":self.completed,"bytes":self.bytes,
            "last_stage":self.last_stage,"failures":self.failures,"members":self.members}
