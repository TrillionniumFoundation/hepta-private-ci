"""Bounded create-only raw evidence. No scientific imports."""
from pathlib import Path, PurePosixPath
import gzip, hashlib, io, json, os, stat, struct, zipfile
from fractions import Fraction
def need(ok,message):
    if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):
    def default(x):
        if isinstance(x,Fraction):return str(x)
        if isinstance(x,Path):return str(x)
        raise TypeError(type(x).__name__)
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False,default=default).encode()
def checked_file(pin):
    p=Path(pin["path"]);need(p.is_absolute() and not p.is_symlink(),"pinned regular path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno());need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"single-link input")
        need(before.st_size==pin["bytes"],"pinned size")
        raw=f.read(pin["bytes"]+1);after=os.fstat(f.fileno())
    fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
    need(all(getattr(before,k)==getattr(after,k) for k in fields),"unchanged full read")
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"pinned input bytes")
    return raw
class Inputs:
    def __init__(self,binding):
        self.binding=binding
        self.archive=zipfile.ZipFile(io.BytesIO(checked_file(binding["bundle"])))
        inv=binding["inventory"]
        self.pins={r["name"]:r for r in inv}
        names=self.archive.namelist()
        need(len(self.pins)==len(inv)==len(names)==len(set(names)) and set(names)==set(self.pins),"complete frozen input namespace")
        for i in self.archive.infolist():
            p=PurePosixPath(i.filename)
            need(not p.is_absolute() and ".." not in p.parts and not i.is_dir()
                 and not stat.S_ISLNK(i.external_attr>>16),"regular input member")
        for name in names:self.raw(name)
    def raw(self,name):
        pin=self.pins[name];raw=self.archive.read(name)
        need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"frozen member "+name)
        return raw
    def obj(self,name):
        b=self.raw(name)
        return json.loads(gzip.decompress(b) if name.endswith(".gz") else b)
    def close(self):self.archive.close()
class Evidence:
    def __init__(self,root,max_total,max_file):
        self.root=Path(root);self.root.mkdir(mode=0o700,exist_ok=False)
        self.max_total=max_total;self.max_file=max_file
        self.total=0;self.records={};self.streams={};self.poisoned=set()
        self.event_count=0
    def _path(self,name):
        p=PurePosixPath(name)
        need(not p.is_absolute() and ".." not in p.parts and "\\" not in name,"local evidence member")
        out=self.root/name;out.parent.mkdir(parents=True,exist_ok=True,mode=0o700);return out
    def _write(self,fd,raw,name):
        need(name not in self.poisoned and self.total+len(raw)<=self.max_total,"bounded open evidence")
        need(self.streams.get(name,{}).get("bytes",0)+len(raw)<=self.max_file,"per-file cap")
        view=memoryview(raw)
        try:
            while view:
                n=os.write(fd,view);need(n>0,"positive write")
                self.total+=n
                if name in self.streams:self.streams[name]["bytes"]+=n
                view=view[n:]
        except BaseException:
            self.poisoned.add(name);raise
    def start(self,name):
        need(name not in self.records and name not in self.streams,"create-only output")
        fd=os.open(self._path(name),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.streams[name]={"fd":fd,"bytes":0};return name
    def append(self,name,raw,sync=False):
        need(type(raw) is bytes and name in self.streams,"active immutable byte stream")
        self._write(self.streams[name]["fd"],raw,name)
        if sync:os.fsync(self.streams[name]["fd"])
    def sync(self,name):os.fsync(self.streams[name]["fd"])
    def finish(self,name):
        s=self.streams[name];os.fsync(s["fd"]);os.close(s["fd"])
        b=self._path(name).read_bytes()
        need(len(b)==s["bytes"] and len(b)<=self.max_file,"complete stream readback")
        pin={"path":name,"bytes":len(b),"sha256":sha(b)}
        self.records[name]=pin;del self.streams[name];return pin
    def save(self,name,raw):
        self.start(name)
        self.append(name,raw)
        return self.finish(name)
    def json(self,name,value,compress=False):
        raw=canonical(value)+b"\n"
        return self.save(name,gzip.compress(raw,mtime=0) if compress else raw)
    def event(self,value):
        name="EVENTS.jsonl"
        if name not in self.streams:self.start(name)
        self.append(name,canonical(value)+b"\n",True);self.event_count+=1
    def close_open(self):
        partial={}
        for name,s in list(self.streams.items()):
            try:
                os.fsync(s["fd"]);os.close(s["fd"])
                b=self._path(name).read_bytes()
                partial[name]={"bytes":len(b),"sha256":sha(b),"tracked_bytes":s["bytes"],
                               "poisoned":name in self.poisoned,"complete_record_claimed":False}
            except BaseException as e:
                partial[name]={"error":type(e).__name__+":"+str(e),"tracked_bytes":s["bytes"],"complete_record_claimed":False}
            finally:self.streams.pop(name,None)
        return partial
def load_npz(np,raw,expected):
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        need(set(z.files)==set(expected),"exact saved NPZ keys")
        return {k:z[k].copy() for k in expected}


