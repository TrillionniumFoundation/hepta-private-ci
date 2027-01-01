"""Durable qualification metadata; original probe invocation is reused unchanged."""
import hashlib
import json
import os
from pathlib import Path

def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def write_json(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False);stream.write("\n")
        stream.flush();os.fsync(stream.fileno())

def append_json(path,value):
    with Path(path).open("a") as stream:
        stream.write(json.dumps(value,sort_keys=True,allow_nan=False)+"\n")
        stream.flush();os.fsync(stream.fileno())

def source_identity(root,freeze_sha):
    raw=(root/"SOURCE_FREEZE_V1.json").read_bytes()
    if identity(raw)["sha256"]!=freeze_sha:raise ValueError("qualification freeze identity")
    freeze=json.loads(raw);checked={}
    for row in freeze["files"]:
        name=row["path"]
        if Path(name).name!=name or name in checked:raise ValueError("frozen source path")
        found=identity((root/name).read_bytes())
        if found!={k:row[k] for k in ("bytes","sha256")}:raise ValueError("source changed: "+name)
        checked[name]=found
    return checked

def pinned_inputs(roots,manifest):
    checked={}
    for group,items in manifest["files"].items():
        root=roots[group]
        for name,expected in items.items():
            p=Path(name)
            if p.is_absolute() or ".." in p.parts:raise ValueError("prior relative path")
            found=identity((root/name).read_bytes())
            if found!=expected:raise ValueError("prior identity: "+group+"/"+name)
            checked[group+"/"+name]=found
    return checked
