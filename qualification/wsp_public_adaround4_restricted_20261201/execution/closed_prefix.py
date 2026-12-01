"""DRAFT fixed AdaRound failure-prefix archive after proven P_ALL closure.

This function never dispatches a process, imports numerical code, reads inputs,
or traverses a possibly live writer. The frozen entry supplies only the actual
returned supervisor proof. A recovered archive is diagnostic, never success.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import zipfile

SCIENCE_CAP=56<<20
CONTROL_CAP=4<<20
ARCHIVE_CAP=62<<20
MAX_FILES=2300


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def fsync_directory(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def read_prefix(path,cap,budget):
    budget()
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
            raise ValueError("closed regular one-link file required")
        parts=[];count=0
        with os.fdopen(fd,"rb",closefd=False) as stream:
            while count<min(before.st_size,cap):
                budget()
                part=stream.read(min(1<<20,min(before.st_size,cap)-count))
                if not part:raise OSError("short closed prefix")
                parts.append(part);count+=len(part)
        after=os.fstat(fd)
        if any(getattr(before,k)!=getattr(after,k) for k in
               ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
            raise ValueError("closed prefix identity changed")
        raw=b"".join(parts)
        return raw,{"observed_file_bytes":before.st_size,"retained_bytes":len(raw),
                    "full_file_retained":len(raw)==before.st_size,
                    "retained_sha256":hashlib.sha256(raw).hexdigest()}
    finally:os.close(fd)


def recover(base,source,request,request_raw,external,budget):
    process=external["owner_process"]
    if not (external["writer_closed"] and process["cleanup_certain"] and
            process["child_reaped"] and process["all_children_absent_echild"]):
        raise ValueError("actual external wait4/P_ALL closure required")
    if (type(request_raw) is not bytes or len(request_raw)>65536 or
        hashlib.sha256(request_raw).hexdigest()!=external["request_sha256"] or
        json.loads(request_raw)!=request):
        raise ValueError("exact original request for recovery")
    base,source=Path(base),Path(source)
    owner=base/"owner";science=owner/"science"
    out=base/"RECOVERED_CLOSED_PREFIX.zip"
    entries=[]
    if owner.exists():
        if owner.is_symlink() or not stat.S_ISDIR(owner.lstat().st_mode):
            raise ValueError("fixed closed owner directory")
        if science.exists():
            if science.is_symlink() or not stat.S_ISDIR(science.lstat().st_mode):
                raise ValueError("fixed closed scientific directory")
            if not {p.name for p in science.iterdir()}<={"arrays","EVENTS.jsonl","RETENTION_INDEX.json","RESULT.json"}:
                raise ValueError("fixed science names")
            arrays=science/"arrays"
            if arrays.exists():
                if arrays.is_symlink() or not stat.S_ISDIR(arrays.lstat().st_mode):
                    raise ValueError("fixed sidecar directory")
                for path in sorted(arrays.iterdir()):
                    if not re.fullmatch(r"[0-9]{6}\.bin",path.name):
                        raise ValueError("fixed sidecar name")
                    entries.append(("science/"+str(path.relative_to(science)),path,16<<20,True))
            for name in ("EVENTS.jsonl","RETENTION_INDEX.json","RESULT.json"):
                if (science/name).exists():
                    entries.append(("science/"+name,science/name,3<<20,True))
        for name in ("STDOUT.log","STDERR.log","PROCESS_RESULT.json","OWNER_FINAL.json",
                     "REQUEST.original.json","SCIENTIFIC_PROTOCOL.original.json","OWNER_PROTOCOL.original.json"):
            if (owner/name).exists():
                entries.append(("owner/"+name,owner/name,1<<20,False))
    # Preserve exact immutable source, even when the terminated owner never
    # reached its own source-copy/archive phase. No data/weight file is read.
    protocol_paths=(("PROTOCOL.json","scientific_protocol"),("OWNER_PROTOCOL.json","owner_protocol"))
    protocols=[]
    for name,key in protocol_paths:
        raw,info=read_prefix(source/name,131072,budget)
        if not info["full_file_retained"] or pin(raw)!=request[key]:
            raise ValueError("recovery frozen protocol")
        protocols.append(json.loads(raw))
        entries.append(("frozen_source/"+name,source/name,131072,False))
    expected_sources={**protocols[0]["source_files"],**protocols[1]["source_files"]}
    for name,expected in expected_sources.items():
        raw,info=read_prefix(source/name,1048576,budget)
        if not info["full_file_retained"] or pin(raw)!=expected:
            raise ValueError("recovery frozen source")
        entries.append(("frozen_source/"+name,source/name,1048576,False))
    if len(entries)>MAX_FILES or len({e[0] for e in entries})!=len(entries):
        raise ValueError("bounded unique recovery inventory")
    counts={"science_bytes":0,"control_bytes":len(request_raw)}
    inventory={"REQUEST.original.json":{**pin(request_raw),"observed_file_bytes":len(request_raw),
               "retained_bytes":len(request_raw),"full_file_retained":True,
               "retained_sha256":hashlib.sha256(request_raw).hexdigest(),"diagnostic_prefix":True}}
    budget()
    with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_STORED) as z:
        z.writestr("REQUEST.original.json",request_raw)
        for name,path,cap,is_science in entries:
            k="science_bytes" if is_science else "control_bytes"
            remaining=(SCIENCE_CAP if is_science else CONTROL_CAP)-counts[k]
            if remaining<0:raise ValueError("recovery byte accounting")
            # A bounded partial physical write can exceed the sink's last
            # acknowledged count. Preserve the actual available prefix, label
            # truncation explicitly, and never promote this archive to success.
            raw,info=read_prefix(path,min(cap,remaining),budget)
            counts[k]+=len(raw)
            budget();z.writestr(name,raw)
            inventory[name]={**pin(raw),**info,"diagnostic_prefix":True}
        description={"schema":"hepta.adaround.closed-failure-prefix.v1",
                     "status":"DIAGNOSTIC_ONLY_NOT_SCIENCE_SUCCESS",
                     "request_sha256":external["request_sha256"],
                     "writer_closure":process,"entries":inventory,"counts":counts,
                     "scientific_arrays_decoded":False,"training_reexecuted":False}
        raw=(json.dumps(description,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        if len(raw)>1<<20:raise ValueError("recovery manifest byte reserve")
        z.writestr("CLOSED_PREFIX_MANIFEST.json",raw)
    with out.open("rb") as stream:os.fsync(stream.fileno())
    fsync_directory(base)
    if out.stat().st_size>ARCHIVE_CAP:raise ValueError("actual closed recovery archive extent")
    with zipfile.ZipFile(out) as z:
        if z.testzip() is not None or set(z.namelist())!=set(inventory)|{"CLOSED_PREFIX_MANIFEST.json"}:
            raise ValueError("recovery archive CRC/inventory")
        for name,expected in inventory.items():
            budget()
            if pin(z.read(name))!={"bytes":expected["bytes"],"sha256":expected["sha256"]}:
                raise ValueError("recovery member identity")
    raw,info=read_prefix(out,ARCHIVE_CAP,budget)
    if not info["full_file_retained"]:raise ValueError("recovery archive full identity")
    budget()
    return {"path":str(out),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "members":len(inventory)+1,"counts":counts,
            "status":"DIAGNOSTIC_ONLY_NOT_SCIENCE_SUCCESS"}
