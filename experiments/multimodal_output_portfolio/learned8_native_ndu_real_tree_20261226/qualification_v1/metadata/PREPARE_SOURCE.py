"""Create-only source text and AST/compile preparation; zero candidate imports."""
import argparse
import ast
import hashlib
import gzip
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback
import zipfile

START=time.monotonic()
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(path,cap):
    p=Path(path)
    if not p.is_absolute() or any(q.is_symlink() for q in (p,*p.parents)):raise ValueError("Absolute owned nonsymlink original")
    with p.open("rb") as f:
        a=os.fstat(f.fileno());b=f.read(cap+1);z=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or len(b)!=a.st_size or len(b)>cap or token(a)!=token(z):
        raise ValueError("Stable bounded single-link source")
    return b
def write(path,b):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    if any(q.is_symlink() for q in (p,*p.parents)):raise ValueError("Owned source output")
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        view=memoryview(b)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError("Nonprogressing source write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if read(p,len(b))!=b:raise OSError("Source readback differs")
def freeze(root,files,manifest,expected,role):
    if type(files) is not dict or not 2<=len(files)<=161:raise ValueError("Fixed bounded source closure")
    mr=files[manifest].encode()
    if pin(mr)["sha256"]!=expected:raise ValueError("Exact manifest bytes")
    declared=json.loads(mr)["files"]
    if set(declared)!=(set(files)-{manifest}):raise ValueError("Complete manifest membership")
    if sum(len(v.encode()) for n,v in files.items() if n!=manifest)>4*1048576:raise ValueError("Source aggregate cap")
    rows=[]
    for name,text in sorted(files.items()):
        if (type(text) is not str or type(name) is not str or Path(name).is_absolute() or ".." in Path(name).parts or Path(name).as_posix()!=name or any(x in ("", ".") for x in name.split("/"))):
            raise ValueError("Flat original source name")
        b=text.encode()
        if len(b)>1048576 or (name!=manifest and pin(b)!=declared[name]):raise ValueError("Source member differs")
        write(root/name,b)
        if name.endswith(".py"):
            tree=ast.parse(text,filename=str(root/name));compile(tree,str(root/name),"exec",dont_inherit=True)
            rows.append({"role":role,"name":name,**pin(b),"AST_compile_only":True})
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument("--packet",required=True);p.add_argument("--packet-sha256",required=True);p.add_argument("--gzip-sha256",required=True)
    p.add_argument("--output",required=True);p.add_argument("--request",required=True);a=p.parse_args()
    root=Path(a.output);created=False;failure=None;errors=[];rows=[];status="FAILED";manifest=None;archive_pin=None
    try:
        if sys.version_info[:3]!=(3,14,4) or sys.implementation.name!="cpython":raise ValueError("Observed static interpreter")
        if pin(read("/usr/bin/python3.14",16<<20))["sha256"]!="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41":
            raise ValueError("Observed interpreter original bytes")
        compressed=read(a.packet,1<<20)
        if pin(compressed)["sha256"]!=a.gzip_sha256:raise ValueError("Exact compressed source transport")
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:raw=f.read((4<<20)+1)
        if len(raw)>4<<20:raise ValueError("Bounded expanded source packet")
        if pin(raw)["sha256"]!=a.packet_sha256:raise ValueError("Exact fixed source packet")
        packet=json.loads(raw)
        if packet.get("schema")!="ndu.learned8-native-real-tree.source-packet.v1" or packet["owned_root"]!=str(root):
            raise ValueError("One owned candidate root")
        if not root.is_absolute() or root.resolve()!=root:raise ValueError("Owned canonical source directory")
        os.umask(0o077);root.mkdir(parents=False,exist_ok=False);created=True
        write(root/"SOURCE_PACKET.original.json",raw)
        write(root/"SOURCE_PACKET.original.json.gz",compressed)
        write(root/"PREPARE_SOURCE.original.py",read(__file__,65536))
        write(root/"STATIC_REQUEST.original.json",read(a.request,65536))
        rows+=freeze(root/"source",packet["science_files"],"SOURCE_MANIFEST.json",packet["source_manifest_sha256"],"science")
        rows+=freeze(root/"executor",packet["executor_files"],"EXECUTOR_MANIFEST.json",packet["executor_manifest_sha256"],"executor")
        for name,value in sorted(packet["metadata_files"].items()):
            if Path(name).name!=name:raise ValueError("Flat preparation metadata")
            write(root/"metadata"/name,value.encode())
        status="PASSED"
    except BaseException as e:
        failure={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
        sys.stderr.write(failure["traceback"])
    if created:
        result={"status":status,"error":failure,"AST_compile_members":rows,"AST_count":len(rows),
                "candidate_imports":0,"fixture_calls":0,"model_calls":0,"wall_seconds":time.monotonic()-START}
        try:write(root/"STATIC_RESULT.json",encoded(result))
        except BaseException as e:errors.append({"stage":"result","error":repr(e)})
        try:
            files={str(q.relative_to(root)):pin(read(q,4<<20)) for q in sorted(root.rglob("*")) if q.is_file()}
            write(root/"STATIC_FILE_MANIFEST.json",encoded({"files":files,"errors":errors}))
            manifest=pin(read(root/"STATIC_FILE_MANIFEST.json",1<<20))
            files["STATIC_FILE_MANIFEST.json"]=manifest
            archive=root.parent/(root.name+".static.original.zip")
            with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED) as z:
                for name in files:z.write(root/name,name)
            archive_pin=pin(read(archive,8<<20))
            with zipfile.ZipFile(archive) as z:
                if len(z.namelist())!=len(files) or set(z.namelist())!=set(files):raise ValueError("Complete static archive")
                for name,wanted in files.items():
                    if pin(z.read(name))!=wanted:raise ValueError("Static original SHA/CRC/EOF")
        except BaseException as e:errors.append({"stage":"archive","error":repr(e)})
        receipt={"passed":status=="PASSED" and not errors,"error":failure,"finalization_errors":errors,
                 "AST_count":len(rows),"source_packet":pin(raw),"manifest":manifest,"archive":archive_pin,
                 "archive_path":str(root.parent/(root.name+".static.original.zip")),
                 "full_member_SHA_CRC_EOF":not errors,"candidate_imports":0,"fixture_calls":0,"model_calls":0}
        try:write(root/"STATIC_RECEIPT.json",encoded(receipt))
        except BaseException as e:errors.append({"stage":"receipt","error":repr(e)})
        print(json.dumps(receipt,sort_keys=True))
        return 0 if receipt["passed"] and not errors else 1
    return 1
if __name__=="__main__":sys.exit(main())
