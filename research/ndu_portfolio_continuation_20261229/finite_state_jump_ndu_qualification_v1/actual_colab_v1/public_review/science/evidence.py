"""Bounded stdlib evidence and actual single-process resource observations."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import time
from decimal import Decimal

MAX_TOTAL_BYTES = 24*1024*1024
MAX_FILE_BYTES = 3*1024*1024
LIMITS = {"backup_calls":4200,"nonlinear_solve_calls":2800,"closed_solve_calls":1500,
          "root_iterations":300000,"flow_evaluations":26000,"reference_steps":24576}

def raw_json(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False,
        default=lambda x:str(x) if isinstance(x,Decimal) else (_ for _ in ()).throw(
            TypeError("only Decimal extra evidence values")))+"\n").encode()

def identity(path):
    b=Path(path).read_bytes()
    return {"path":str(path),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def source_identity(root,freeze,expected):
    root=Path(root);raw=Path(freeze).read_bytes()
    if len(raw)>131072 or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("source freeze identity")
    obj=json.loads(raw);rows={}
    if obj["schema"]!="hepta.finite-jump-decimal.source-freeze.v1":
        raise ValueError("source freeze schema")
    for row in obj["files"]:
        rel=Path(row["relative_path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel)!=row["relative_path"] or str(rel) in rows:
            raise ValueError("source relative path")
        path=root/rel
        if path.is_symlink() or not path.is_file():raise ValueError("regular source")
        pin=identity(path)
        if (pin["bytes"],pin["sha256"])!=(row["bytes"],row["sha256"]):
            raise ValueError("source changed: "+str(rel))
        rows[str(rel)]=pin
    return {"freeze":identity(freeze),"files":rows}

def configure_resources():
    cpus=sorted(os.sched_getaffinity(0))
    if not cpus:raise ValueError("available CPU affinity")
    os.sched_setaffinity(0,{cpus[0]})
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024*1024,)*2)
    row={"affinity":sorted(os.sched_getaffinity(0)),
         "address_space_bytes":list(resource.getrlimit(resource.RLIMIT_AS)),
         "per_file_bytes":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
         "pid":os.getpid(),"aggregate_memory_enforcement_claim":False}
    if len(row["affinity"])!=1 or row["address_space_bytes"]!=[256*1024*1024]*2:
        raise ValueError("actual qualification process limits")
    try:
        groups=Path("/proc/self/cgroup").read_text()
        row["cgroup_membership_observation"]=groups
    except OSError as e:row["cgroup_observation_error"]=type(e).__name__
    return row

class Budget:
    def __init__(self,deadline):
        self.deadline=deadline;self.counts={k:0 for k in LIMITS}
    def check(self):
        if time.monotonic()>self.deadline:raise TimeoutError("fixed110s internal deadline")
    def tick(self,key,amount=1):
        if key not in LIMITS or type(amount) is not int or amount<0:
            raise ValueError("declared diagnostic counter")
        self.counts[key]+=amount
        self.check()
        if self.counts[key]>LIMITS[key]:raise ValueError("fixed counter limit: "+key)

class Evidence:
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(mode=0o700,parents=True,exist_ok=False)
        self.bytes=0;self.files={};self.segments={};self.rows={}
    def _append(self,name,data,new):
        if len(data)>MAX_FILE_BYTES or self.bytes+len(data)>MAX_TOTAL_BYTES:
            raise ValueError("fixed evidence byte cap")
        path=self.root/name
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name):raise ValueError("evidence filename")
        with path.open("xb" if new else "ab") as f:
            if new:os.chmod(path,0o600)
            f.write(data);f.flush();os.fsync(f.fileno())
        self.bytes+=len(data);self.files[name]=self.files.get(name,0)+len(data)
        if path.stat().st_size!=self.files[name]:raise ValueError("evidence byte readback")
        return path
    def write(self,name,value):
        if name in self.files:raise ValueError("no evidence overwrite")
        return identity(self._append(name,raw_json(value),True))
    def emit(self,kind,value):
        if not re.fullmatch(r"[A-Za-z0-9_]+",kind):raise ValueError("journal name")
        index=self.rows.get(kind,0);data=raw_json({"index":index,"record":value})
        segment=self.segments.get(kind,0);name=kind+"."+str(segment).zfill(3)+".jsonl"
        if self.files.get(name,0)+len(data)>MAX_FILE_BYTES:
            segment+=1;name=kind+"."+str(segment).zfill(3)+".jsonl"
        self._append(name,data,name not in self.files)
        self.segments[kind]=segment;self.rows[kind]=index+1
    def manifest(self):
        return {"files":{name:identity(self.root/name) for name in sorted(self.files)},
                "bytes":self.bytes,"rows":dict(self.rows),
                "own_manifest_not_self_hashed":True}
