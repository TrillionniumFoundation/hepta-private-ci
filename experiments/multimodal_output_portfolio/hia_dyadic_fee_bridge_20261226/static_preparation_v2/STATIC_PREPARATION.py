"""Create-only source materialization and AST/compile-only; never import candidate."""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

PACKET_SHA="ee14043028817d6fba51ef77484e2af27764aeac83b07740ecfc9cecef3310fc"
PACKET_BYTES=395657
SOURCE_SHA="f4d85195b748fefb3e4f322fe9c57e67832966dfccb6e2fe6ab24f0248489bc9"
EXECUTOR_SHA="afb67b36a0e14d0c237d71d9bb9d2dd4dd02194167b18b0ab45c09ee7fa24742"
PACKET_BLOB="805836f0c98530787b079f96e2b2f6d9f974b764"
OUT=Path("/home/qian-qi/work/ndu-hia-dyadic-fee-bridge-29c21622-20261226-v2")
STARTED=time.monotonic()

def put(path,data):
    if type(data) is not bytes:
        raise TypeError("Immutable original bytes only")
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC,0o600)
    try:
        view=memoryview(data)
        while view:
            count=os.write(fd,view)
            if count<=0:
                raise OSError("Short source write")
            view=view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes()!=data:
        raise OSError("Source byte readback differs")
    return {"bytes":len(data),"sha256":sha256(data).hexdigest()}

def save(name,value):
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    return put(OUT/name,raw)

# Existing directory is never overwritten or renamed into a retry.
OUT.mkdir(parents=False,exist_ok=False)
result=error=None
errors=[]
archive_record=None
try:
    if sys.orig_argv.count("-c")!=1:
        raise ValueError("This source-only template requires one explicit -c program")
    program=sys.orig_argv[sys.orig_argv.index("-c")+1]
    program_record=put(OUT/"STATIC_PREPARATION.py",program.encode("utf-8"))
    raw=sys.stdin.buffer.read((1<<20)+1)
    put(OUT/"INPUT_PACKET.original.json",raw)
    save("STATIC_INTENT.json",{
        "packet_blob":PACKET_BLOB,"packet_sha256":PACKET_SHA,
        "source_manifest_sha256":SOURCE_SHA,"executor_manifest_sha256":EXECUTOR_SHA,
        "operation":"source_write_ast_compile_only","candidate_imports":0,
        "scientific_invocations":0,"retry_count":0})
    if len(raw)!=PACKET_BYTES or sha256(raw).hexdigest()!=PACKET_SHA:
        raise ValueError("Full immutable source packet bytes differ")
    packet=json.loads(raw)
    files=packet["files"]
    if (packet["status"]!="SOURCE_ONLY_NOT_EXECUTED"
            or packet["source_manifest_sha256"]!=SOURCE_SHA
            or packet["executor_manifest_sha256"]!=EXECUTOR_SHA
            or type(files) is not dict or len(files)!=40):
        raise ValueError("Frozen packet identity differs")
    source_manifest=json.loads(files["SOURCE_MANIFEST.json"])
    executor_manifest=json.loads(files["EXECUTOR_MANIFEST.json"])
    if (sha256(files["SOURCE_MANIFEST.json"].encode()).hexdigest()!=SOURCE_SHA
            or sha256(files["EXECUTOR_MANIFEST.json"].encode()).hexdigest()!=EXECUTOR_SHA
            or set(files)!=set(source_manifest["files"])|{"SOURCE_MANIFEST.json"}):
        raise ValueError("Complete source manifest scope differs")
    rows={}
    for name,text in sorted(files.items()):
        relative=Path(name)
        if (type(text) is not str or relative.is_absolute() or ".." in relative.parts
                or "." in relative.parts or not name or "\\" in name):
            raise ValueError("Unsafe or nontext source member")
        data=text.encode("utf-8")
        row={"bytes":len(data),"sha256":sha256(data).hexdigest()}
        if name!="SOURCE_MANIFEST.json" and row!=source_manifest["files"][name]:
            raise ValueError("Packet member differs: "+name)
        rows[name]=put(OUT/"source"/relative,data)
    for name,row in executor_manifest["files"].items():
        if rows.get(name)!=row:
            raise ValueError("Executor closure member differs")
    parsed=[]
    for name,text in sorted(files.items()):
        if name.endswith(".py"):
            tree=ast.parse(text,filename=name)
            compile(tree,name,"exec",dont_inherit=True,optimize=0)
            parsed.append({"path":name,**rows[name],"ast":True,"code_object_only":True})
    if len(parsed)!=22:
        raise ValueError("Fixed Python source count differs")
    result={"schema":"hia.exp-fee-bridge.static-preparation.v2","passed":True,
        "packet_blob":PACKET_BLOB,"packet_sha256":PACKET_SHA,
        "source_manifest_sha256":SOURCE_SHA,"executor_manifest_sha256":EXECUTOR_SHA,
        "files":rows,"file_count":len(rows),"python_ast_count":len(parsed),
        "python_code_object_count":len(parsed),"parsed":parsed,
        "candidate_imports":0,"scientific_invocations":0,"preparation_source":program_record,
        "python_executable":str(Path(sys.executable).resolve()),
        "python_sha256":sha256(Path(sys.executable).resolve().read_bytes()).hexdigest(),
        "python_version":sys.version,"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "nice":os.getpriority(os.PRIO_PROCESS,0),"affinity":sorted(os.sched_getaffinity(0)),
        "wall_seconds":time.monotonic()-STARTED}
    save("STATIC_RESULT.json",result)
except BaseException as exc:
    error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    try:
        save("STATIC_FAILURE.json",error)
    except BaseException as secondary:
        errors.append({"phase":"failure_retention","type":type(secondary).__name__,"message":str(secondary)})
finally:
    try:
        originals={}
        for path in sorted(OUT.rglob("*")):
            if path.is_symlink():
                raise ValueError("Unsafe static original")
            if path.is_file():
                data=path.read_bytes()
                originals[str(path.relative_to(OUT))]={"bytes":len(data),"sha256":sha256(data).hexdigest()}
        save("STATIC_FILE_MANIFEST.json",{"files":originals,"error":error,"finalization_errors":errors})
        paths=sorted(path for path in OUT.rglob("*") if path.is_file())
        if sum(path.stat().st_size for path in paths)>4<<20:
            raise ValueError("Source-only originals exceed4MiB")
        dest=OUT.with_name(OUT.name+".static.original.zip")
        with zipfile.ZipFile(dest,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for path in paths:
                z.write(path,str(path.relative_to(OUT)))
        with zipfile.ZipFile(dest) as z:
            if z.testzip() is not None or len(z.infolist())!=len(paths):
                raise ValueError("Source-only ZIP CRC/member mismatch")
            for path in paths:
                if z.read(str(path.relative_to(OUT)))!=path.read_bytes():
                    raise ValueError("Source-only ZIP changed a byte")
        data=dest.read_bytes()
        archive_record={"path":str(dest),"bytes":len(data),"sha256":sha256(data).hexdigest(),
                        "members":len(paths),"all_bytes_verified":True}
    except BaseException as exc:
        errors.append({"phase":"originals_archive","type":type(exc).__name__,"message":str(exc)})
    terminal={"passed":result is not None and error is None and not errors,
              "error":error,"finalization_errors":errors,"archive":archive_record,
              "candidate_imports":0,"scientific_invocations":0,
              "source_manifest_sha256":SOURCE_SHA,"wall_seconds":time.monotonic()-STARTED}
    try:
        save("STATIC_RECEIPT.json",terminal)
    except BaseException as exc:
        errors.append({"phase":"receipt","type":type(exc).__name__,"message":str(exc)})
    print(json.dumps({**terminal,"passed":terminal["passed"] and not errors,
                      "finalization_errors":errors}),flush=True)
raise SystemExit(0 if result is not None and error is None and not errors else 1)
