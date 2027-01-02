"""Bounded byte custody/runtime helpers; no data arithmetic at import."""
import argparse, ast, decimal, encodings.cp437, encodings.utf_8, encodings.latin_1, fractions
import gzip, hashlib, importlib.util, io, json, math, numbers, os, re, resource
import signal, stat, struct, sys, time, traceback, types, zipfile, zlib
from pathlib import Path

KEY="wsp-bd719729-hcsn-exact-interval-consumer-v1"
MIB=1<<20
RESOURCE=dict(work_seconds=25,success_seconds=30,alarm_seconds=35,external_seconds=40,
    cpu_soft_seconds=20,cpu_hard_seconds=21,address_space_bytes=512*MIB,
    per_file_bytes=12*MIB,output_total_bytes=20*MIB,record_bytes=32768,
    output_file_count=64,single_cpu=True)
def need(ok,code):
    if not ok:raise ValueError(code)
def wire(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def sha(b):
    return hashlib.sha256(b).hexdigest()
def identity(b):
    return dict(bytes=len(b),sha256=sha(b))
def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,"DUPLICATE_JSON_KEY");d[k]=v
    return d
def document(b):
    return json.loads(b,object_pairs_hook=unique,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError("NONFINITE_JSON")))
def read_bytes(path,cap=12*MIB,*,single=True):
    p=Path(path)
    need(p.is_absolute() and p.resolve(strict=True)==p,"CANONICAL_NO_SYMLINK_PATH")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and (not single or before.st_nlink==1)
             and 0<=before.st_size<=cap,"REGULAR_BOUNDED_FILE")
        chunks=[];left=before.st_size
        while left:
            b=os.read(fd,min(left,65536));need(bool(b),"SHORT_FILE")
            chunks.append(b);left-=len(b)
        need(not os.read(fd,1),"FILE_GREW")
        after=os.fstat(fd)
        keys=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        need(all(getattr(before,k)==getattr(after,k) for k in keys),"FILE_IDENTITY_CHANGED")
        return b"".join(chunks)
    finally:os.close(fd)
def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def write_all(fd,b):
    view=memoryview(b)
    while view:
        n=os.write(fd,view);need(n>0,"SHORT_WRITE");view=view[n:]

class Output:
    def __init__(self,root):
        self.root=Path(root);self.bytes=0;self.files=0
    def reserve(self,n,new=False):
        need(type(n) is int and n>=0 and self.bytes+n<=RESOURCE["output_total_bytes"],
             "OUTPUT_TOTAL_CAP")
        need(self.files+int(new)<=RESOURCE["output_file_count"],"OUTPUT_FILE_COUNT")
        self.bytes+=n;self.files+=int(new)
    def create(self,name,b):
        need("/" not in name and "\\" not in name and name not in ("",".",".."),
             "OUTPUT_LEAF_NAME")
        need(len(b)<=RESOURCE["per_file_bytes"],"OUTPUT_FILE_CAP");self.reserve(len(b),True)
        p=self.root/name;fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:write_all(fd,b);os.fsync(fd)
        finally:os.close(fd)
        fsync_dir(self.root)
        need(read_bytes(p)==b,"OUTPUT_READBACK")
        return dict(path=name,**identity(b))

class Rows:
    def __init__(self,out,name,maxrows):
        self.out=out;self.path=out.root/name;self.rows=0;self.bytes=0;self.maxrows=maxrows
        out.reserve(0,True)
        self.fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        os.fsync(self.fd);fsync_dir(out.root)
    def append(self,row):
        b=wire(row)
        need(self.rows<self.maxrows and len(b)<=RESOURCE["record_bytes"]
             and self.bytes+len(b)<=RESOURCE["per_file_bytes"],"RAW_TABLE_CAP")
        self.out.reserve(len(b));write_all(self.fd,b);os.fsync(self.fd)
        self.rows+=1;self.bytes+=len(b)
    def close(self):
        if self.fd is not None:
            os.fsync(self.fd);os.close(self.fd);self.fd=None
        b=read_bytes(self.path);need(len(b)==self.bytes,"COMPLETE_TABLE_BYTES")
        return dict(path=self.path.name,rows=self.rows,**identity(b))

def source_inventory(root,sf):
    need(sf.get("schema")=="hepta.exact-interval-consumer.source-freeze.v1"
         and type(sf.get("files")) is list and 1<=len(sf["files"])<=40,"SOURCE_FREEZE_SCHEMA")
    seen=set();actual=[]
    for d in sf["files"]:
        name=d["path"];p=Path(name)
        need(type(name) is str and not p.is_absolute() and p.as_posix()==name
             and all(s not in ("",".","..") for s in p.parts) and name not in seen,"SOURCE_RELATIVE_PATH")
        seen.add(name);b=read_bytes(root/name,2*MIB)
        actual.append(dict(path=name,**identity(b)))
        need(identity(b)=={q:d[q] for q in ("bytes","sha256")},"SOURCE_EXACT_IDENTITY")
    py={d["path"] for d in sf["files"] if d["path"].startswith("source/") and d["path"].endswith(".py")}
    need({p.relative_to(root).as_posix() for p in (root/"source").iterdir()}==py,
         "EXACT_SOURCE_DIRECTORY_NO_UNBOUND_MODULES")
    return actual

def input_inventory(cfg,requirements):
    need(type(cfg.get("inputs")) is dict and set(cfg["inputs"])==set(requirements["files"]),
         "EXACT_FIVE_INPUT_ROLES")
    out={}
    for role,pin in requirements["files"].items():
        d=cfg["inputs"][role]
        need(set(d)=={"path","bytes","sha256"} and {k:d[k] for k in pin}==pin,
             "ORIGINAL_FIVE_PINS_NOT_REBOUND")
        b=read_bytes(Path(d["path"]),4*MIB)
        need(identity(b)==pin,"FROZEN_INPUT_HASH")
        out[role]=dict(path=d["path"],**identity(b))
    return out

def read_config(path,expected):
    p=Path(path);b=read_bytes(p,1*MIB);need(sha(b)==expected,"CONFIG_SHA")
    cfg=document(b);root=Path(cfg["package_root"])
    need(root.is_absolute() and root.resolve(strict=True)==root and p.parent==root,
         "CANONICAL_PACKAGE_CONFIG")
    need(cfg["schema"]=="hepta.exact-interval-consumer.execution-config.v1"
         and cfg["execution_id"]==KEY and cfg["automatic_retry"] is False
         and cfg["resources"]==RESOURCE,"FIXED_EXECUTION_SCOPE")
    fb=read_bytes(root/"SOURCE_FREEZE.json",1*MIB)
    need(sha(fb)==cfg["source_freeze_sha256"],"SOURCE_FREEZE_SHA")
    sf=document(fb);sources=source_inventory(root,sf)
    rb=read_bytes(root/"INPUT_REQUIREMENTS.json",65536)
    req=document(rb);inputs=input_inventory(cfg,req)
    return root,cfg,sf,dict(config=identity(b),source_freeze=identity(fb),
        input_requirements=identity(rb),source_files=sources,input_files=inputs)

class FrozenFinder:
    def __init__(self,root,sf):
        self.allowed={Path(d["path"]).stem:(root/d["path"],d) for d in sf["files"]
                      if d["path"].startswith("source/") and d["path"].endswith(".py")}
    def find_spec(self,fullname,path=None,target=None):
        if fullname not in self.allowed:return None
        p,d=self.allowed[fullname]
        outer=self
        class Loader:
            def create_module(self,spec):return None
            def exec_module(self,module):
                b=read_bytes(p,2*MIB)
                need(identity(b)=={k:d[k] for k in ("bytes","sha256")},"LOAD_FROZEN_SOURCE")
                module.__file__=str(p)
                exec(compile(b,str(p),"exec",dont_inherit=True),module.__dict__)
        return importlib.util.spec_from_loader(fullname,Loader(),origin=str(p))

def runtime(root):
    need(sys.implementation.name=="cpython" and sys.float_info.radix==2
         and sys.float_info.mant_dig==53 and sys.float_info.max_exp==1024
         and sys.float_info.min_exp==-1021,"CPYTHON_BINARY64_SCALAR_INPUT_DECODING")
    paths={}
    for name,module in sorted(sys.modules.items()):
        if name=="__main__":continue
        f=getattr(module,"__file__",None)
        if not f:continue
        p=Path(f).resolve(strict=True)
        if p.is_relative_to(root):continue
        b=read_bytes(p,64*MIB,single=False)
        paths[name]=dict(path=str(p),**identity(b))
    exe=Path(sys.executable).resolve(strict=True)
    return dict(invocation_executable=sys.executable,resolved_executable=str(exe),
        executable=identity(read_bytes(exe,64*MIB,single=False)),version=sys.version,
        implementation=sys.implementation.name,cache_tag=sys.implementation.cache_tag,
        prefix=sys.prefix,base_prefix=sys.base_prefix,byteorder=sys.byteorder,
        float_format=dict(radix=sys.float_info.radix,mant_dig=sys.float_info.mant_dig,
            max_exp=sys.float_info.max_exp,min_exp=sys.float_info.min_exp),
        isolated=sys.flags.isolated,dont_write_bytecode=sys.dont_write_bytecode,
        optimize=sys.flags.optimize,sys_path=list(sys.path),modules=paths,
        scope="Actual imported stdlib files and executable; not the entire OS/loader or NumPy runtime.")

def difference(before,after):
    return dict(equal=before==after,before=before,after=after)
