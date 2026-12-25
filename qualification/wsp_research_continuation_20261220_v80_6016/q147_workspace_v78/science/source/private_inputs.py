"""SOURCE_ONLY whole-packet verification and create-only path rebinding.

No world gzip is inflated. No saved rational, coefficient or feature is
evaluated. Original manifest and selection bytes remain unchanged.
"""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

MAX_PACKET=4<<20
MAX_MEMBER=2<<20
EXPECTED_LOGICAL_MEMBERS=246
EXPECTED_ARCHIVE_MEMBERS=247

def require(ok,message):
    if not ok:raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def pin_identity(pin):
    return {k:pin[k] for k in ("bytes","sha256")}

def encode(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=True,
                       allow_nan=False)+"\n").encode()

def metadata(raw):
    def pairs(items):
        d={}
        for k,v in items:
            require(k not in d,"unique metadata keys")
            d[k]=v
        return d
    def bad(value):raise ValueError("nonfinite metadata")
    return json.loads(raw,object_pairs_hook=pairs,parse_float=str,parse_constant=bad)

def read_packet(pin):
    path=pin["path"]
    require(type(path) is str and os.path.isabs(path)
            and type(pin["bytes"]) is int and 0<=pin["bytes"]<=MAX_PACKET,
            "bounded absolute private packet")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink==1
                and before.st_size==pin["bytes"],"regular packet extent")
        out=[];remaining=before.st_size
        while remaining:
            b=os.read(fd,min(65536,remaining))
            require(bool(b),"complete packet read")
            out.append(b);remaining-=len(b)
        require(not os.read(fd,1),"packet did not grow")
        raw=b"".join(out)
        require(identity(raw)==pin_identity(pin),"whole private packet SHA")
        after=os.fstat(fd)
        require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)
                ==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
                "unchanged packet descriptor")
        return raw
    finally:os.close(fd)

def restore_inputs(packet_pin,index_pin,output_root,checkpoint):
    raw=read_packet(packet_pin)
    payloads={};records={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        require(len(names)==len(set(names))==EXPECTED_ARCHIVE_MEMBERS,
                "all and only declared archive members")
        for info in z.infolist():
            path=Path(info.filename)
            require(info.filename.isascii() and not path.is_absolute()
                    and ".." not in path.parts and str(path)==info.filename
                    and 0<len(info.filename)<=160 and not info.is_dir()
                    and info.compress_type==zipfile.ZIP_STORED
                    and not info.flag_bits&1
                    and stat.S_ISREG(info.external_attr>>16)
                    and 0<=info.file_size<=MAX_MEMBER,
                    "bounded regular unencrypted stored member")
        index_raw=z.read("INPUT_ARCHIVE_INDEX.json")
        require(identity(index_raw)==pin_identity(index_pin),"full frozen packet index")
        index=metadata(index_raw)
        require(index["schema"]=="Q147-semantic-complete246-private-input-packet-v2"
                and index["logical_member_count"]==EXPECTED_LOGICAL_MEMBERS
                and index["original_input_count"]==236
                and index["original_input_bytes"]==2825968
                and index["original_sources"]==8,"fixed full source/input packet")
        for record in index["members"]:
            name=record["name"]
            require(name not in records and name!="INPUT_ARCHIVE_INDEX.json",
                    "unique indexed member")
            checkpoint("packet_member",len(records))
            b=z.read(name)
            require(identity(b)==pin_identity(record),"every original whole member SHA")
            records[name]=record;payloads[name]=b
        require(len(records)==EXPECTED_LOGICAL_MEMBERS
                and set(records)|{"INPUT_ARCHIVE_INDEX.json"}==set(names),
                "no hidden or omitted input member")
    roles={}
    for name,rec in records.items():
        role=rec["role"]
        require(role not in roles,"unique logical input role")
        roles[role]=name
    original_manifest=payloads["INPUTS_SOURCE_ONLY.json"]
    original_selection=payloads["SELECTION_FROZEN.json"]
    manifest=metadata(original_manifest)
    require(manifest["file_count"]==236 and manifest["bytes"]==2825968
            and len(manifest["inputs"])==236 and len(manifest["original_sources"])==8,
            "original complete manifest")
    require(identity(original_selection)==pin_identity(manifest["selection"]),
            "unchanged original selection")
    root=Path(output_root)
    require(root.is_absolute() and not root.exists() and not root.is_symlink(),
            "new exclusive execution input directory")
    parent=root.parent
    require(parent.is_dir() and not parent.is_symlink(),"owned input parent")
    root.mkdir(mode=0o700)
    def write(relative,b):
        relative=Path(relative)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "local member path")
        destination=root/relative
        cur=root
        for component in relative.parts[:-1]:
            cur=cur/component
            if not cur.exists():cur.mkdir(mode=0o700)
            require(cur.is_dir() and not cur.is_symlink(),"new regular input directory")
        fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            off=0
            while off<len(b):
                n=os.write(fd,b[off:off+65536])
                require(type(n) is int and 0<n<=min(65536,len(b)-off),
                        "complete input restoration write")
                off+=n
            os.fsync(fd)
        finally:os.close(fd)
        require(destination.read_bytes()==b,"restored original bytes read back")
        return str(destination)
    restored={}
    for name,b in sorted(payloads.items()):
        checkpoint("input_restore",len(restored))
        restored[name]=write(name,b)
    write("INPUT_ARCHIVE_INDEX.json",index_raw)
    rebound=copy.deepcopy(manifest)
    changes=[]
    for role,old in manifest["inputs"].items():
        require(role in roles,"each original input role in the packet")
        name=roles[role];rec=records[name]
        require(pin_identity(old)==pin_identity(rec)
                and old["path"]==rec["original_path"],"original role and identity")
        rebound["inputs"][role]["path"]=restored[name]
        changes.append({"section":"inputs","name":role,
                        "before":old["path"],"after":restored[name]})
    for name,old in manifest["original_sources"].items():
        role="original_source/"+name
        require(role in roles,"every original source role")
        member=roles[role];rec=records[member]
        require(pin_identity(old)==pin_identity(rec)
                and old["path"]==rec["original_path"],"original source identity")
        rebound["original_sources"][name]["path"]=restored[member]
        changes.append({"section":"original_sources","name":name,
                        "before":old["path"],"after":restored[member]})
    rebound["selection"]["path"]=restored["SELECTION_FROZEN.json"]
    changes.append({"section":"selection","name":"path",
                    "before":manifest["selection"]["path"],
                    "after":rebound["selection"]["path"]})
    reverse=copy.deepcopy(rebound)
    for item in changes:
        if item["section"]=="selection":reverse["selection"]["path"]=item["before"]
        else:reverse[item["section"]][item["name"]]["path"]=item["before"]
    require(len(changes)==245 and encode(reverse)==original_manifest,
            "inverse path-only transformation recovers all original manifest bytes")
    rebound_bytes=encode(rebound)
    manifest_path=write("BOUND_MANIFEST.json",rebound_bytes)
    return {
        "manifest_pin":{"path":manifest_path,**identity(rebound_bytes)},
        "selection_pin":{"path":restored["SELECTION_FROZEN.json"],
                         **identity(original_selection)},
        "original_manifest":{"path":restored["INPUTS_SOURCE_ONLY.json"],
                             **identity(original_manifest)},
        "packet_pin":packet_pin, "index_pin":index_pin,
        "original_member_files_written":246,
        "input_index_and_rebound_manifest_files_written":2,
        "original_input_files":236,"original_sources":8,
        "path_changes":changes,
        "all_nonpath_manifest_fields_unchanged":True,
        "world_gzip_decompressions":0,"feature_evaluations":0,
    }
