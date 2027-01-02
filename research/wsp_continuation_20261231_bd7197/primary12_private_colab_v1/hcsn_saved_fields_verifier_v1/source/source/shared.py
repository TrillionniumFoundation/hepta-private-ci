"""Bounded byte custody and durable files. No target arithmetic on import."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys

RUN = "wsp-bd719729-primary12-hcsn-saved-fields-verifier-v1"
MIB = 1 << 20
FILE_CAP = 2*MIB
TREE_CAP = 3*MIB
SOURCE_CAP = 1*MIB
RUNTIME_FILE_CAP = 32*MIB
RUNTIME_TOTAL_CAP = 128*MIB
READ_CAP = 512*MIB

def need(ok, code):
    if not ok: raise ValueError(code)

def sha(raw):
    need(type(raw) is bytes, "EXACT_BYTES")
    return hashlib.sha256(raw).hexdigest()

def descriptor(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}

def relative(name):
    need(type(name) is str and 0<len(name)<=256 and not name.startswith("/") and
         "\\" not in name and all(x not in ("", ".", "..") for x in name.split("/")),
         "SAFE_RELATIVE_NAME")
    return name

def json_bytes(obj):
    return (json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def parse_json(raw, cap=FILE_CAP):
    need(type(raw) is bytes and 0<len(raw)<=cap,"BOUNDED_JSON")
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"DUPLICATE_JSON_KEY");out[k]=v
        return out
    def invalid(value): raise ValueError("NONFINITE_JSON")
    obj=json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
    stack=[(obj,0)];count=0
    while stack:
        x,depth=stack.pop();count+=1
        need(depth<=40 and count<=300000,"JSON_STRUCTURE_CAP")
        if type(x) is dict:
            need(len(x)<=10000 and all(type(k) is str and len(k)<=512 for k in x),"JSON_KEYS")
            stack.extend((v,depth+1) for v in x.values())
        elif type(x) is list:
            need(len(x)<=10000,"JSON_ARRAY_CAP");stack.extend((v,depth+1) for v in x)
        elif type(x) is str: need(len(x)<=200000,"JSON_STRING_CAP")
        else:
            need(x is None or type(x) in (int,float,bool),"JSON_SCALAR")
            need(type(x) is not float or math.isfinite(x),"JSON_FINITE")
    return obj

def fsync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def full_write(fd,raw):
    view=memoryview(raw)
    while view:
        n=os.write(fd,view);need(n>0,"WRITE_PROGRESS");view=view[n:]

def write_new(directory,name,raw,cap=FILE_CAP):
    relative(name);need("/" not in name,"FLAT_OUTPUT")
    need(type(raw) is bytes and len(raw)<=cap,"OUTPUT_FILE_CAP")
    path=Path(directory)/name
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try: full_write(fd,raw);os.fsync(fd)
    finally: os.close(fd)
    fsync_dir(directory)
    return {"path":name,**descriptor(raw)}

class Reads:
    def __init__(self,due): self.due=due;self.bytes=0;self.files=0
    def read(self,path,cap=FILE_CAP,expected=None):
        self.due();p=Path(path)
        need(p.is_absolute(),"ABSOLUTE_INPUT_PATH")
        need(str(p.resolve(strict=True))==str(p),"RESOLVED_PATH_WITHOUT_SYMLINK")
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            before=os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=cap,"REGULAR_BOUNDED_FILE")
            need(self.bytes+before.st_size<=READ_CAP,"TOTAL_READ_CAP")
            blocks=[];size=0
            while True:
                self.due();b=os.read(fd,min(65536,cap+1-size))
                if not b:break
                size+=len(b);need(size<=cap,"READ_GROWTH_CAP");blocks.append(b)
            after=os.fstat(fd)
            need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
                 (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"STABLE_READ")
        finally: os.close(fd)
        raw=b"".join(blocks);need(len(raw)==before.st_size,"READ_LENGTH")
        self.files+=1;self.bytes+=len(raw)
        if expected is not None: need(descriptor(raw)==expected,"EXPECTED_BYTE_IDENTITY")
        return raw

def inventory(directory,exclude=()):
    root=Path(directory);files=[];total=0
    for p in sorted(root.iterdir()):
        need(not p.is_symlink() and p.is_file(),"FLAT_REGULAR_OUTPUT_TREE")
        if p.name in exclude:continue
        need(p.stat().st_size<=FILE_CAP,"FINAL_SINGLE_FILE_CAP")
        raw=p.read_bytes();total+=len(raw)
        files.append({"path":p.name,**descriptor(raw)})
    need(len(files)<=64 and total<=TREE_CAP,"FINAL_WHOLE_TREE_CAP")
    return {"files":files,"file_count":len(files),"total_bytes":total}

class Journal:
    def __init__(self,directory):
        self.directory=Path(directory);self.path=self.directory/"VERIFY_RECORDS.private.jsonl"
        self.fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.count=0;self.bytes=0;self.previous="0"*64
        fsync_dir(self.directory)
    def emit(self,event,payload):
        need(self.fd is not None,"OPEN_JOURNAL")
        obj={"schema":"hepta.primary12-hcsn.saved-fields-verifier.event.v1","execution_id":RUN,
             "ordinal":self.count+1,"previous_record_sha256":self.previous,
             "event":event,"payload":payload}
        raw=json_bytes(obj)
        need(len(raw)<=65536 and self.count<400 and self.bytes+len(raw)<=MIB,"JOURNAL_CAP")
        full_write(self.fd,raw);os.fsync(self.fd)
        self.count+=1;self.bytes+=len(raw);self.previous=sha(raw)
        return self.count
    def state(self):
        return {"records_fsynced":self.count,"bytes_fsynced":self.bytes,"last_record_sha256":self.previous,
                "abrupt_inflight_operations":"UNKNOWN_UNLESS_COMPLETED_RECORD_SAVED"}
    def close(self):
        if self.fd is not None:os.fsync(self.fd);os.close(self.fd);self.fd=None;fsync_dir(self.directory)

def source_bundle(root,expected_sha,reads):
    root=Path(root).resolve(strict=True)
    raw=reads.read(root/"SOURCE_FREEZE.json",256<<10)
    need(sha(raw)==expected_sha,"SOURCE_FREEZE_SHA")
    f=parse_json(raw)
    need(f.get("schema")=="hepta.primary12-hcsn.saved-fields-verifier.source-freeze.v1" and
         f.get("execution_id")==RUN,"SOURCE_FREEZE_SCHEMA")
    listed=f.get("files");need(type(listed) is list and 0<len(listed)<=64,"SOURCE_COUNT")
    out={};total=0
    for d in listed:
        need(type(d) is dict and set(d)=={"path","bytes","sha256"},"SOURCE_DESCRIPTOR")
        name=relative(d["path"]);need(name not in out,"UNIQUE_SOURCE")
        b=reads.read(root/name,256<<10,{"bytes":d["bytes"],"sha256":d["sha256"]})
        total+=len(b);need(total<=SOURCE_CAP,"SOURCE_TOTAL_CAP");out[name]=b
    return out,descriptor(raw)

def input_bundle(config_raw,requirements_raw,reads):
    c=parse_json(config_raw);r=parse_json(requirements_raw)
    need(c.get("schema")=="hepta.primary12-hcsn.saved-fields-verifier.input-config.v1" and c.get("execution_id")==RUN,
         "INPUT_CONFIG_SCHEMA")
    required=r["files"];paths=c.get("paths")
    need(type(paths) is dict and set(paths)==set(required),"CLOSED_INPUT_PATHS")
    out={};observed={};seen=set();total=0
    for key,d in required.items():
        p=paths[key];need(type(p) is str and p not in seen,"UNIQUE_INPUT_PATH");seen.add(p)
        raw=reads.read(p,FILE_CAP,d);total+=len(raw);need(total<=8*MIB,"TOTAL_INPUT_CAP")
        out[key]=raw;observed[key]={"path":p,**descriptor(raw)}
    return out,observed

def preload_runtime(reads):
    import ast, decimal, fractions, io, re, resource, signal, struct, types, zipfile, zlib
    import codecs, encodings.cp437, encodings.utf_8
    path=Path(encodings.cp437.__file__).resolve(strict=True)
    need(str(path)=="/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/encodings/cp437.py","PINNED_CP437_PATH")
    body=reads.read(path,RUNTIME_FILE_CAP,{"bytes":34564,"sha256":"5c2a5015cd36cf7f561269f33dec4c323093d3d88b0673969accdabdcb9ce2cb"})
    need(codecs.lookup("cp437").name=="cp437","CP437_CODEC_IDENTITY")
    return {"target_modules_imported":0,"cp437":{"path":str(path),**descriptor(body)},
            "ZIP_CP437_UTF8_loaded_before_snapshot":True,
            "stdlib_initialization_is_not_claimed_RNG_free":True}

def runtime_observation(reads,source_paths):
    source_paths=set(str(Path(p).resolve(strict=True)) for p in source_paths)
    paths={str(Path(sys.executable).resolve(strict=True))};origins={}
    for name,module in sorted(tuple(sys.modules.items())):
        p=getattr(module,"__file__",None)
        if p is None:
            spec=getattr(module,"__spec__",None);origin=getattr(spec,"origin",None)
            need(origin in (None,"built-in","frozen"),"UNKNOWN_MODULE_ORIGIN")
            continue
        resolved=str(Path(p).resolve(strict=True))
        if resolved in source_paths:continue
        need(not name.startswith(("numpy","torch","scipy","hepta")),"NO_NUMERIC_MODEL_SDK_IMPORT")
        origins[name]=resolved;paths.add(resolved)
    fd=os.open("/proc/self/maps",os.O_RDONLY|os.O_NOFOLLOW)
    try:
        chunks=[];total=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            total+=len(b);need(total<=MIB,"PROC_MAPS_CAP");chunks.append(b)
        maps=b"".join(chunks).decode("utf-8")
    finally: os.close(fd)
    for line in maps.splitlines():
        fields=line.split(None,5)
        if len(fields)==6 and fields[5].startswith("/"):
            p=fields[5];need(not p.endswith(" (deleted)"),"MAPPED_FILE_DELETED")
            paths.add(str(Path(p).resolve(strict=True)))
    records=[];total=0
    for p in sorted(paths):
        raw=reads.read(p,RUNTIME_FILE_CAP);total+=len(raw)
        need(total<=RUNTIME_TOTAL_CAP,"RUNTIME_TOTAL_CAP")
        records.append({"path":p,**descriptor(raw)})
    return {"python_version":sys.version,"python_executable":str(Path(sys.executable).resolve(strict=True)),
            "files":records,"loaded_module_origins":origins,"full_OS_image_identity_claimed":False,
            "numeric_model_SDK_imports":0,"task_sources_bound_separately":True}

def runtime_difference(before,after):
    need(type(before) is dict and type(after) is dict,"RUNTIME_DIFF_OBJECTS")
    def index(obj):
        rows=obj.get("files")
        need(type(rows) is list,"RUNTIME_DIFF_FILES")
        result={}
        for row in rows:
            need(type(row) is dict and set(row)=={"path","bytes","sha256"} and
                 row["path"] not in result,"RUNTIME_DIFF_UNIQUE_PATH")
            result[row["path"]]=row
        return result
    left,right=index(before),index(after)
    common=set(left)&set(right)
    lm,rm=before["loaded_module_origins"],after["loaded_module_origins"]
    other_keys=(set(before)|set(after))-{"files","loaded_module_origins"}
    return {"schema":"hepta.primary12-hcsn.saved-fields-verifier.runtime-diff.v1",
            "equal":before==after,
            "added_files":[right[p] for p in sorted(set(right)-set(left))],
            "removed_files":[left[p] for p in sorted(set(left)-set(right))],
            "changed_files":[{"before":left[p],"after":right[p]} for p in sorted(common)
                             if left[p]!=right[p]],
            "added_modules":{k:rm[k] for k in sorted(set(rm)-set(lm))},
            "removed_modules":{k:lm[k] for k in sorted(set(lm)-set(rm))},
            "changed_modules":{k:{"before":lm[k],"after":rm[k]} for k in sorted(set(lm)&set(rm))
                               if lm[k]!=rm[k]},
            "changed_other_fields":{k:{"before":before.get(k),"after":after.get(k)}
                                    for k in sorted(other_keys) if before.get(k)!=after.get(k)},
            "historical_failed_run_cause_proven":False}
