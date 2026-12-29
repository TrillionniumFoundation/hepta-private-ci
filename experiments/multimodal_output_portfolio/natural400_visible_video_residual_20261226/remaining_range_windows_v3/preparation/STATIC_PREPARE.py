"""Create-only source materialization and AST/compile-only; no candidate import."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import traceback
import zipfile

PARENT=Path("/home/qian-qi/HeptaRuntimeTasks")
ROOT=PARENT/"ndu-remaining-range-windows-29c21622-20261226-v3"
BASE_PYTHON_SHA="665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"

def digest(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError("Duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def read(path,cap):
    path=Path(path)
    if not path.is_absolute() or any(v.is_symlink() for v in (path,*path.parents)):
        raise ValueError("Absolute nonsymlink input")
    with path.open("rb") as stream:
        a=os.fstat(stream.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError("Bounded single-link source")
        raw=stream.read(cap+1);b=os.fstat(stream.fileno())
    token=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Input changed")
    return raw
def write(path,raw):
    if type(raw) is not bytes:raise TypeError("Original bytes")
    if any(v.is_symlink() for v in (path,*path.parents)):raise ValueError("Nonsymlink output")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            count=os.write(fd,view)
            if not 0<count<=len(view):raise OSError("Short source write")
            view=view[count:]
        os.fsync(fd)
    finally:os.close(fd)
    if read(path,len(raw))!=raw:raise OSError("Source readback differs")
    return digest(raw)
def archive():
    paths=[p for p in sorted(ROOT.rglob("*")) if p.is_file()]
    if any(p.is_symlink() for p in ROOT.rglob("*")):raise ValueError("Archive symlink")
    members={p.relative_to(ROOT).as_posix():digest(read(p,1048576)) for p in paths}
    if len(members)>128 or sum(v["bytes"] for v in members.values())>4*1024*1024:
        raise ValueError("Bounded static closure")
    manifest=canonical({"schema":"natural400.range-v3-static-files.v1","members":members})
    members["STATIC_FILES.json"]=write(ROOT/"STATIC_FILES.json",manifest)
    target=Path(str(ROOT)+".static.original.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(members):z.writestr(name,read(ROOT/name,1048576))
    with zipfile.ZipFile(target) as z:
        if len(z.infolist())!=len(members) or set(z.namelist())!=set(members):
            raise ValueError("Static ZIP membership")
        for name,pin in members.items():
            if digest(z.read(name))!=pin:raise ValueError("Static ZIP SHA/CRC/EOF")
    raw=read(target,4*1024*1024)
    receipt={"path":str(target),**digest(raw),"members":len(members),"all_SHA_CRC_EOF":True}
    write(ROOT/"STATIC_ARCHIVE_RECEIPT.json",canonical(receipt))
    return receipt

def main(args):
    raw=read(args.packet,1048576)
    if digest(raw)["sha256"]!=args.packet_sha256:raise ValueError("Exact source packet")
    packet=parse(raw)
    if packet["schema"]!="natural400.remaining-range-revision-source-packet.v3" or packet["owned_root"]!=str(ROOT):
        raise ValueError("Fixed owned revision")
    if ROOT.exists() or ROOT.is_symlink() or any(p.is_symlink() for p in ROOT.parents):
        raise ValueError("Create-only revision root")
    if str(Path(sys.executable).resolve())!="/usr/bin/python3.12":
        raise ValueError("Metadata base Python path")
    executable=read(Path(sys.executable).resolve(),16*1024*1024)
    if digest(executable)["sha256"]!=BASE_PYTHON_SHA or sys.version_info[:3]!=(3,12,3):
        raise ValueError("Actual metadata interpreter identity")
    files=packet["source_files"];mf=files["SOURCE_MANIFEST.json"].encode()
    if digest(mf)["sha256"]!=packet["source_manifest_sha256"]:raise ValueError("Manifest SHA")
    manifest=parse(mf)
    if manifest["schema"]!="natural400.remaining-range-window-source.v3" or len(files)!=25:
        raise ValueError("Exact new source profile")
    expected={**manifest["members"],"SOURCE_MANIFEST.json":digest(mf)}
    if set(files)!=set(expected):raise ValueError("Exact source closure")
    for name,text in files.items():
        if not re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name) or digest(text.encode())!=expected[name]:
            raise ValueError("Source member identity")
    predecessor=packet["predecessor"];old_root=Path(predecessor["frozen_source"])
    old_mf_raw=read(old_root/"SOURCE_MANIFEST.json",65536)
    if digest(old_mf_raw)["sha256"]!=predecessor["source_manifest_sha256"]:raise ValueError("Parent source manifest")
    old_mf=parse(old_mf_raw);old_files={}
    for name,pin in old_mf["members"].items():
        value=read(old_root/name,1048576)
        if digest(value)!=pin:raise ValueError("Parent source changed")
        old_files[name]=value
    old_files["SOURCE_MANIFEST.json"]=old_mf_raw
    ROOT.mkdir(mode=0o700)
    error=None;report=None;receipt=None
    try:
        (ROOT/"frozen_source").mkdir(mode=0o700)
        (ROOT/"preparation").mkdir(mode=0o700)
        write(ROOT/"SOURCE_PACKET.original.json",raw)
        write(ROOT/"STATIC_PREPARE.original.py",read(Path(__file__).resolve(),65536))
        observed={};ast_files=[]
        for name,text in files.items():
            body=text.encode();observed[name]=write(ROOT/"frozen_source"/name,body)
            if name.endswith(".py"):
                tree=ast.parse(text,filename=name)
                compile(tree,name,"exec",dont_inherit=True,optimize=0)
                ast_files.append(name)
            elif name.endswith(".json"):parse(body)
        if len(ast_files)!=16:raise ValueError("Fixed sixteen Python AST/compile checks")
        for name,text in packet["metadata"].items():
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*",name):raise ValueError("Metadata filename")
            write(ROOT/"preparation"/name,text.encode())
        same=[n for n,t in files.items() if n in old_files and t.encode()==old_files[n]]
        if len(same)!=14:raise ValueError("Exact inherited member count")
        if parse(files["EXECUTION_PLAN.json"].encode())["per_window"]!=parse(old_files["EXECUTION_PLAN.json"])["per_window"]:
            raise ValueError("Per-window limits changed")
        after={name:digest(read(ROOT/"frozen_source"/name,1048576)) for name in files}
        if after!=expected:raise ValueError("Source-after equality")
        report={"schema":"natural400.remaining-range-v3-static-result.v1","passed":True,
                "source_manifest_sha256":packet["source_manifest_sha256"],"source_files":after,
                "ast_compile_only_files":ast_files,"unchanged_predecessor_files":same,
                "packet":digest(raw),"python":{"path":str(Path(sys.executable).resolve()),
                    "version":sys.version,"executable":digest(executable)},
                "source_imports":0,"pure_classification_cases":0,"GETs":0,"codec_calls":0,
                "models":0,"old_window_or_annotation_reads":0,"publication_still_required":True}
        write(ROOT/"STATIC_RESULT.json",canonical(report))
    except BaseException as exc:
        error=exc
        try:write(ROOT/"STATIC_FAILURE.json",canonical({"class":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}))
        except BaseException as other:exc.add_note("Static failure retention: "+repr(other))
    finally:
        try:receipt=archive()
        except BaseException as exc:
            if error is None:error=exc
            else:error.add_note("Static archive: "+repr(exc))
    if error is not None:raise error
    print(json.dumps({"static_passed":True,"source_manifest_sha256":packet["source_manifest_sha256"],
        "source_files":len(files),"AST_compile_only":len(ast_files),"source_imports":0,"GETs":0,
        "pure_cases":0,"archive":receipt},sort_keys=True))
    return 0

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--packet",required=True);p.add_argument("--packet-sha256",required=True)
    raise SystemExit(main(p.parse_args()))
