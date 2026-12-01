"""Prepare one public PTQ source/data capsule; stdlib and opaque-byte reads only.
No import of science/NumPy, NPZ decoding, quantization, model call or provider call.
The account binding is a mandatory private argument and is omitted from safe output.
This assembler does not freeze a protocol: it consumes already reviewed statuses.
"""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import time
import zipfile

SCHEMA="hepta.ptq.preparation.v1"
IDENTITY="wsp-public-ptq-weight-only-4cbd-v1"
BASE="/tmp/hepta_public_ptq_weight_only_v1"
SCIENCE=("source/ptq_audit.py","source/author_subset.py","source/input_reader.py","source/run.py",
         "author/quant.py","author/eval_llm.py","author/eval_layerwise.py","author/reference_methods.py")
OWNER=("execution/owner.py","execution/observer.py","execution/supervisor64.py")
ENTRY=("account_run.py","kaggle_jobs.py","kaggle_transport.py","kaggle_create_only.py")
INPUTS=("float32_folded.npz","rtn_int4.npz","opus_int4.txt")

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encoded(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def read(path,cap,expected=None):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap:
            raise ValueError("bounded original byte file")
        with os.fdopen(fd,"rb",closefd=False) as f: raw=f.read(cap+1)
        b=os.fstat(fd)
        if len(raw)>cap or any(getattr(a,k)!=getattr(b,k) for k in
                ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
            raise ValueError("original byte file changed")
        if expected is not None and pin(raw)!=expected:
            raise ValueError("whole original source/input pin: "+path.name)
        return raw
    finally:os.close(fd)

def write(path,raw):
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)

def zip_bytes(files):
    members={name:pin(raw) for name,raw in sorted(files.items())}
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for name,raw in sorted({**files,"MEMBERS.json":encoded(members)}.items()):
            if (Path(name).is_absolute() or "\\" in name
                    or any(p in ("",".","..") for p in name.split("/"))):
                raise ValueError("fixed relative source/input member")
            info=zipfile.ZipInfo(name,(2026,12,1,0,0,0))
            info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
            info.compress_type=zipfile.ZIP_STORED
            z.writestr(info,raw)
    raw=out.getvalue()
    if len(raw)>262144:raise ValueError("inline bundle cap")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if (len(z.infolist())!=len(files)+1 or set(z.namelist())!=set(files)|{"MEMBERS.json"}
                or z.testzip() is not None or json.loads(z.read("MEMBERS.json"))!=members):
            raise ValueError("independent prepared bundle membership/CRC")
        for name,expected in members.items():
            if pin(z.read(name))!=expected:raise ValueError("prepared bundle whole member")
    return raw,members

def main():
    wall=time.monotonic();cpu=time.process_time()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root",type=Path,required=True)
    parser.add_argument("--public-input-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--configured-account",required=True)
    a=parser.parse_args()
    os.umask(0o077)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",a.configured_account):
        raise ValueError("private existing account binding")
    science_raw=read(a.source_root/"PROTOCOL.json",65536)
    owner_raw=read(a.source_root/"execution/OWNER_PROTOCOL.json",65536)
    science=json.loads(science_raw);owner=json.loads(owner_raw)
    states=(science["status"],owner["status"])
    frozen=states==("FROZEN_FOR_ONE_PUBLIC_WEIGHT_ONLY_AUDIT","FROZEN_FOR_ONE_PUBLIC_PTQ_ORDINARY_EXECUTION")
    if not frozen and states!=("DRAFT_NOT_EXECUTED","DRAFT_NOT_EXECUTED"):
        raise ValueError("both profiles must be consistently draft or already frozen")
    if (owner["request_id"]!=IDENTITY or owner["scientific_protocol"]!=pin(science_raw)
            or set(science["source_files"])!=set(SCIENCE)
            or set(owner["source_files"])!=set(OWNER)
            or set(science["original_inputs"])!=set(INPUTS)):
        raise ValueError("fixed source/scientific closure")
    files={name:read(a.source_root/name,131072,expected)
           for name,expected in {**science["source_files"],**owner["source_files"]}.items()}
    files["author/LICENSE"]=read(a.source_root/"author/LICENSE",16384,
        {"bytes":1070,"sha256":"0d7a9cd9546e7f4077f4ac45245f0c37719abbdfd4cd0d881440858db78b4135"})
    files["PROTOCOL.json"]=science_raw;files["OWNER_PROTOCOL.json"]=owner_raw
    q={"schema":"hepta.ptq.ordinary-request.v1","request_id":IDENTITY,
       "source_root":BASE+"/package","input_root":BASE+"/inputs","owner_root":BASE+"/owner",
       "scientific_protocol":pin(science_raw),"owner_protocol":pin(owner_raw)}
    files["REQUEST.json"]=encoded(q)
    inputs={name:read(a.public_input_root/name,131072,science["original_inputs"][name]) for name in INPUTS}
    source_zip,source_members=zip_bytes(files)
    input_zip,input_members=zip_bytes(inputs)
    descriptor={"schema":"hepta.ptq.inline-capsule.v1","request_id":IDENTITY,
       "source_bundle":pin(source_zip),"source_members":source_members,
       "input_bundle":pin(input_zip),"input_members":input_members,
       "source_members_data":len(files),"input_members_data":len(inputs),
       "preparation_npz_arrays_decoded":0,"preparation_scientific_dispatches":0}
    template_raw=read(a.source_root/"submission/notebook_loader.py.in",131072)
    template=template_raw.decode("utf-8")
    substitutions={
       "__SOURCE_B64_LITERAL__":repr(base64.b64encode(source_zip).decode("ascii")),
       "__INPUT_B64_LITERAL__":repr(base64.b64encode(input_zip).decode("ascii")),
       "__DESCRIPTOR_LITERAL__":repr(descriptor)}
    for token,value in substitutions.items():
        if template.count(token)!=1:raise ValueError("one declared template substitution")
        template=template.replace(token,value)
    payload=template.encode("utf-8")
    if len(payload)>2097152:raise ValueError("formal source limit")
    ast.parse(payload,filename="payload.py")
    # Parsing is source preparation only; none of these modules is imported.
    for name,raw in files.items():
        if name.endswith(".py"):ast.parse(raw,filename=name)
    entry=json.loads(read(a.source_root/"submission/ENTRY_PROTOCOL.TEMPLATE.json",65536))
    if (entry["request_id"]!=IDENTITY or entry["configured_account"] is not None
            or set(entry["source_files"])!=set(ENTRY)):
        raise ValueError("public entry template")
    entry_files={name:read(a.source_root/"submission"/name,131072,entry["source_files"][name]) for name in ENTRY}
    for name,raw in entry_files.items():ast.parse(raw,filename=name)
    entry["configured_account"]=a.configured_account
    entry["status"]="FROZEN_FOR_ONE_PUBLIC_PTQ_KAGGLE_REQUEST" if frozen else "DRAFT_NOT_EXECUTED"
    entry["payload"]=pin(payload);entry["scientific_protocol"]=pin(science_raw);entry["owner_protocol"]=pin(owner_raw)
    entry_raw=encoded(entry)
    safe_entry=dict(entry);safe_entry.pop("configured_account")
    safe_entry["private_entry_whole"]=pin(entry_raw)
    safe_entry["public_projection_not_identical_to_private_protocol"]=True
    # All inputs/sources are authenticated before any create-only output.
    a.output.mkdir(mode=0o700)
    fd=os.open(a.output.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    artifacts={}
    for name,raw in (("SOURCE_BUNDLE.zip",source_zip),("PUBLIC_INPUTS.zip",input_zip),
                     ("REQUEST.original.json",files["REQUEST.json"]),
                     ("ASSEMBLY.json",encoded(descriptor)),("payload.py",payload),
                     ("ENTRY_PROTOCOL.private.json",entry_raw),
                     ("ENTRY_PROTOCOL.safe.json",encoded(safe_entry))):
        artifacts[name]=write(a.output/name,raw)
    entry_dir=a.output/"entry";entry_dir.mkdir(mode=0o700)
    for name,raw in {**entry_files,"PROTOCOL.json":entry_raw,"payload.py":payload}.items():
        artifacts["entry/"+name]=write(entry_dir/name,raw)
    receipt={"schema":SCHEMA,"status":"PREPARED_FROZEN" if frozen else "PREPARED_DRAFT",
       "request_id":IDENTITY,"source_bundle":pin(source_zip),"source_data_members":len(files),
       "source_archive_members":len(files)+1,"input_bundle":pin(input_zip),
       "input_data_members":len(inputs),"input_archive_members":len(inputs)+1,
       "input_whole_bytes":sum(len(x) for x in inputs.values()),"payload":pin(payload),
       "loader_template":pin(template_raw),"request":pin(files["REQUEST.json"]),
       "scientific_protocol":pin(science_raw),"owner_protocol":pin(owner_raw),
       "private_entry_protocol":pin(entry_raw),"artifacts":artifacts,
       "whole_member_crc_sha_readback":True,"payload_and_source_AST_parse":True,
       "npz_array_decode":0,"scientific_dispatches":0,"model_calls":0,"provider_calls":0,
       "self_cpu_seconds_before_receipt_write":time.process_time()-cpu,
       "self_wall_seconds_before_receipt_write":time.monotonic()-wall,
       "unmeasured_tail":"receipt write and interpreter exit; no execution qualification"}
    write(a.output/"PREPARATION.safe.json",encoded(receipt))
    print(json.dumps({"status":receipt["status"],"request_id":IDENTITY,
                     "source_data_members":len(files),"input_data_members":len(inputs),
                     "payload":pin(payload),"private_entry_protocol":pin(entry_raw)},sort_keys=True))

if __name__=="__main__":main()
