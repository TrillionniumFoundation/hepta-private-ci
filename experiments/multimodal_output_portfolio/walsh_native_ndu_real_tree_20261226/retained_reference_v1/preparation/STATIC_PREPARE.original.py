"""Create-only retained-reference source preparation; never import candidate."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import zipfile

PACKET=Path("/home/qian-qi/work/ndu-walsh-native-ndu-endpoint-29c21622-20261226-v1/RETAINED_REFERENCE_SOURCE_PACKET_V1.json")
EXPECTED_SHA="ad5d54bdd7079d2c1e3b57b809a25477825db6755dd2ef15951119b120338a97"
EXPECTED_BYTES=304309
ROOT=Path("/home/qian-qi/work/ndu-walsh-retained-reference-29c21622-20261226-v1")
OPERATOR=PACKET.parent
PROGRAM=OPERATOR/"RETAINED_REFERENCE_STATIC_PREPARE_V1.py"
REQUEST=OPERATOR/"RETAINED_REFERENCE_STATIC_REQUEST_V1.json"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()

def read_exact(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1
            or before.st_size>cap):
            raise ValueError("Bounded single regular original")
        pieces=[];remaining=before.st_size
        while remaining:
            chunk=os.read(fd,min(65536,remaining))
            if not chunk:raise EOFError("Original ended early")
            pieces.append(chunk);remaining-=len(chunk)
        if os.read(fd,1):raise ValueError("Original grew")
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(
            after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ValueError("Original changed")
        return b"".join(pieces)
    finally:os.close(fd)

def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError("Nonpositive metadata write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    actual=read_exact(path,len(raw)+1)
    if actual!=raw:raise ValueError("Metadata full readback mismatch")
    return {"bytes":len(raw),"sha256":sha(raw)}

def save(path,value):
    return write(path,encoded(value))

def safe_name(name):
    p=Path(name)
    if p.is_absolute() or not p.parts or any(x in ("",".","..") for x in p.parts):
        raise ValueError("Strict relative source path")
    return p

def inventory(root):
    result={}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():raise ValueError("Unexpected symlink")
        if p.is_dir():continue
        raw=read_exact(p,1<<20)
        result[str(p.relative_to(root))]={"bytes":len(raw),"sha256":sha(raw)}
    return result

def main():
    started=time.monotonic()
    raw=read_exact(PACKET,1<<20)
    if len(raw)!=EXPECTED_BYTES or sha(raw)!=EXPECTED_SHA:
        raise ValueError("Exact source packet identity")
    packet=json.loads(raw)
    if packet["root"]!=str(ROOT):raise ValueError("Source root binding")
    ROOT.mkdir(exist_ok=False)
    prep=ROOT/"preparation";prep.mkdir()
    write(ROOT/"SOURCE_PACKET.original.json",raw)
    write(prep/"PREPARE_PROGRAM.original.py",read_exact(PROGRAM,1<<20))
    write(prep/"NORMAL_REQUEST.original.json",read_exact(REQUEST,1<<20))
    status=1;error=None;rows={};asts=[];final_errors=[];archive=None
    try:
        for group,mf_name,wanted,count in (
            ("source","SOURCE_MANIFEST.json",packet["source_manifest_sha256"],30),
            ("execution","EXECUTOR_MANIFEST.json",packet["executor_manifest_sha256"],8)):
            files=packet["source_files" if group=="source" else "executor_files"]
            if len(files)!=count:raise ValueError("Frozen file count")
            mfraw=files[mf_name].encode()
            if sha(mfraw)!=wanted:raise ValueError("Manifest bytes")
            expected=json.loads(mfraw)["files"]
            if set(files)!=set(expected)|{mf_name}:raise ValueError("Complete manifest membership")
            (ROOT/group).mkdir()
            for name,text in sorted(files.items()):
                if type(text) is not str:raise ValueError("UTF8 source text required")
                original=text.encode();record={"bytes":len(original),"sha256":sha(original)}
                if name!=mf_name and record!=expected[name]:raise ValueError("Packet member identity")
                actual=write(ROOT/group/safe_name(name),original)
                rows[group+"/"+name]=actual
                if name.endswith(".py"):
                    # Parse and compile, but never execute code or import a candidate.
                    tree=ast.parse(text,filename=group+"/"+name)
                    compiled=compile(tree,filename=group+"/"+name,mode="exec",dont_inherit=True)
                    asts.append({"path":group+"/"+name,"bytes":len(original),"sha256":sha(original),
                                 "AST":True,"compile_only":True,"candidate_imports":0})
                    del compiled,tree
        if len(rows)!=38 or len(asts)!=26:raise ValueError("Frozen static matrix")
        if inventory(ROOT/"source")!={k[7:]:v for k,v in rows.items() if k.startswith("source/")}:
            raise ValueError("Complete source readback")
        if inventory(ROOT/"execution")!={k[10:]:v for k,v in rows.items() if k.startswith("execution/")}:
            raise ValueError("Complete executor readback")
        save(ROOT/"PENDING_SCIENCE_REQUEST.json",packet["pending_request"])
        save(ROOT/"PUBLICATION_TEMPLATE.json",packet["publication_template"])
        status=0
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:save(prep/"FAILURE.json",error)
        except BaseException as secondary:final_errors.append({"stage":"failure","error":repr(secondary)})
    report={"schema":"ndu.retained-reference.static-report.v1","passed":status==0,
        "error":error,"files":rows,"python_AST_compile":asts,"source_files":30,"executor_files":8,
        "python_checked":len(asts),"packet":{"path":str(PACKET),"bytes":len(raw),"sha256":sha(raw)},
        "source_manifest_sha256":packet["source_manifest_sha256"],
        "executor_manifest_sha256":packet["executor_manifest_sha256"],
        "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"argv":sys.argv,
        "python_executable":sys.executable,"python_version":sys.version,
        "candidate_imports":0,"candidate_numeric_runs":0,"old_input_reads":0,
        "native_worker_calls":0,"new_compile_native":0,
        "wall_seconds":time.monotonic()-started,"finalization_errors":final_errors}
    try:save(prep/"STATIC_REPORT.json",report)
    except BaseException as exc:
        status=1;final_errors.append({"stage":"report","error":repr(exc)})
    try:
        members=inventory(ROOT)
        save(prep/"STATIC_MANIFEST.json",{"files":members,"finalization_errors":final_errors})
        members=inventory(ROOT)
        archive=ROOT.with_name(ROOT.name+".static.original.zip")
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for name in sorted(members):
                data=read_exact(ROOT/name,1<<20)
                z.writestr(name,data)
        with archive.open("rb") as stream:os.fsync(stream.fileno())
        with zipfile.ZipFile(archive) as z:
            if len(z.infolist())!=len(members) or set(z.namelist())!=set(members):
                raise ValueError("Complete static archive membership")
            for name,expected in members.items():
                data=z.read(name)
                if {"bytes":len(data),"sha256":sha(data)}!=expected:
                    raise ValueError("Static archive SHA mismatch")
            if z.testzip() is not None:raise ValueError("Static archive CRC mismatch")
        archive_raw=read_exact(archive,2<<20)
        archive={"path":str(archive),"bytes":len(archive_raw),"sha256":sha(archive_raw),
                 "members":len(members),"all_member_SHA_CRC":True}
    except BaseException as exc:
        status=1;final_errors.append({"stage":"archive","error":repr(exc)})
    receipt={"schema":"ndu.retained-reference.static-receipt.v1","status":"PASSED" if status==0 and not final_errors else "FAILED",
        "error":error,"finalization_errors":final_errors,"archive":archive,
        "report":str(prep/"STATIC_REPORT.json"),"source_manifest_sha256":packet["source_manifest_sha256"],
        "executor_manifest_sha256":packet["executor_manifest_sha256"],
        "candidate_imports":0,"science_runs":0,"old_artifact_reads":0,"automatic_retry":False}
    try:save(prep/"STATIC_RECEIPT.json",receipt)
    except BaseException:status=1
    if final_errors:status=1
    print(json.dumps({"status":"PASSED" if status==0 else "FAILED","root":str(ROOT),
        "python_AST_compile":len(asts),"original_files":len(rows),"science_runs":0,"archive":archive},
        sort_keys=True),flush=True)
    return status

if __name__=="__main__":raise SystemExit(main())
