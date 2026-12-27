"""Pinned original-byte reads and create-only bounded capture evidence."""
from pathlib import Path
import gzip,hashlib,io,json,os,stat
from limits import MAX_ROLE_BYTES,MAX_SOURCE_BYTES,OUTPUT_FILE_BYTES,OUTPUT_TOTAL_BYTES

def need(ok,message):
    if not ok:raise ValueError(message)
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def identity(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def parse(b):
    def pairs(xs):
        d={}
        for k,v in xs:
            need(k not in d,"duplicate JSON key");d[k]=v
        return d
    def bad(_):raise ValueError("nonfinite JSON constant")
    return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def stable(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(path,pin,limit=MAX_ROLE_BYTES):
    p=Path(path);need(p.is_absolute(),"absolute original path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_size==pin["bytes"]<=limit,
             "bounded exact regular input")
        with os.fdopen(os.dup(fd),"rb") as f:b=f.read(limit+1)
        need(stable(a)==stable(os.fstat(fd))==stable(p.lstat()),"stable original bytes")
        need(identity(b)==pin,"whole original bytes/SHA")
        return b
    finally:os.close(fd)
def gunzip(b,limit=1024*1024):
    with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:r=f.read(limit+1)
    need(len(r)<=limit,"bounded logical gzip")
    return r
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def source_verify(here,pin):
    raw=read(str(here/"SOURCE_SEAL.json"),pin,MAX_SOURCE_BYTES);seal=parse(raw)
    need(set(x.name for x in here.iterdir())==set(seal["files"])|{"SOURCE_SEAL.json"},
         "only exact sealed source members")
    for name,item in seal["files"].items():
        need(Path(name).name==name,"flat sealed source")
        read(str(here/name),item,MAX_SOURCE_BYTES)
    return identity(raw)
class OriginalInputs:
    """One full read per original role; all SHA gates precede any Actor call."""
    def __init__(self,paths,pins,cost,check):
        need(set(paths)==set(pins["roles"]),"complete exact original input roles")
        self.raw={};self.cost=cost;self.used=set()
        for role,pin in pins["roles"].items():
            check();cost["input_reads_started"]+=1
            b=read(paths[role],pin);self.raw[role]=b
            cost["input_reads_completed"]+=1;cost["input_bytes_hashed"]+=len(b)
        need(cost["input_reads_completed"]==pins["summary"]["roles"]
             and cost["input_bytes_hashed"]==pins["summary"]["bytes"],
             "all fixed original input bytes admitted")
    def take(self,role,decode=True):
        need(role in self.raw and role not in self.used,"one retained decode per role")
        b=self.raw.pop(role);self.used.add(role)
        if decode:
            self.cost["JSON_role_decodes_started"]+=1
            o=parse(b);self.cost["JSON_role_decodes_completed"]+=1;return o
        return b
    def finish(self,pins):
        need(not self.raw and self.used==set(pins["roles"]),"all fixed roles consumed")
class Evidence:
    def __init__(self,p):
        self.path=Path(p);self.path.mkdir(mode=0o700,parents=False,exist_ok=False)
        syncdir(self.path.parent);syncdir(self.path);self.files={};self.total=0
    def raw(self,name,b):
        q=Path(name)
        need(not q.is_absolute() and ".." not in q.parts and name not in self.files,
             "new owned relative output")
        need(len(b)<=OUTPUT_FILE_BYTES and self.total+len(b)<=OUTPUT_TOTAL_BYTES,
             "fixed evidence byte bound")
        p=self.path/q;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
        syncdir(p.parent);self.files[name]=identity(b);self.total+=len(b)
        return self.files[name]
    def save(self,name,obj):return self.raw(name,canonical(obj)+b"\n")
    def complete(self,result):
        rr=self.save("RESULTS.json",result)
        mm=self.save("MANIFEST.json",{"files":dict(self.files),"stored_bytes":self.total})
        return self.save("COMPLETE.json",{"status":result["status"],"results":rr,"manifest":mm,
           "scientific_seconds":result["scientific_seconds"],
           "counts":result["counts"],"finalization_separate_from_scientific_deadline":True})
