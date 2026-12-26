import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time
import traceback
import zipfile

PACKET=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_SOURCE_PACKET.original.json")
PACKET_SHA="a72155675345b077a97c91244fd6d44f73d20cd262233933cbe7d133d4188c91"
PACKET_BYTES=286538
MF_SHA="33aaa27262e62b103d2034b46c8824c2f401c9e5dd7e8466d2ef54b507206e8c"
WORK=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v3")
REQUEST=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_STATIC_REQUEST.original.json")

def encoded(v):return (json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode()
def desc(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def stable(path,cap=2*1024*1024):
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError("No input symlinks")
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("Bounded regular original")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Changing input")
    return raw
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError("No output symlinks")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if not 0<n<=len(view):raise OSError("Nonprogressing write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if stable(path,max(len(raw),1))!=raw:raise OSError("Original write/readback differs")
    return desc(raw)

started=time.monotonic()
job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
primary=None
errors=[]
answer=None
archive_identity=None
created=False
try:
    if not isinstance(job,str) or not job:raise ValueError("Normal job identity")
    if not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:raise ValueError("Fixed isolated no-site entry")
    if [k for k in os.environ if k.startswith("HEPTA_") and k!="HEPTA_RUNTIME_JOB_ID"]:raise ValueError("Other runtime identity variable")
    os.umask(0o077)
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    wanted={"CPU":(30,35),"AS":(512*1024**2,)*2,"FSIZE":(16*1024**2,)*2,"NOFILE":(64,64),"CORE":(0,0)}
    actual={}
    for name,value in wanted.items():
        resource.setrlimit(getattr(resource,"RLIMIT_"+name),value)
        actual[name]=list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
        if actual[name]!=list(value):raise ValueError("Actual static rlimit differs")
    raw=stable(PACKET)
    if desc(raw)!={"bytes":PACKET_BYTES,"sha256":PACKET_SHA}:raise ValueError("Frozen complete packet differs")
    packet=json.loads(raw)
    if packet["workspace"]!=str(WORK) or packet["source_root"]!=str(WORK/"source"):raise ValueError("Fixed new workspace")
    WORK.mkdir(mode=0o700,parents=False,exist_ok=False);created=True
    source=WORK/"source";source.mkdir(mode=0o700)
    write(WORK/"SOURCE_PACKET.original.json",raw)
    write(WORK/"STATIC_REQUEST.original.json",stable(REQUEST,65536))
    write(WORK/"STATIC_MATERIALIZER.original.py",stable(Path(__file__).resolve(),65536))
    write(WORK/"STATIC_ADMISSION.json",encoded({
        "job_before":job,"actual_python":sys.executable,"python_version":platform.python_version(),
        "python_identity":desc(stable(Path(sys.executable).resolve(),32*1024**2)),
        "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
        "requested_rlimits":{k:list(v) for k,v in wanted.items()},"actual_rlimits":actual,
        "candidate_imports":0,"network_calls":0,"model_forwards":0,"private_target_reads":0}))
    files=packet["files"]
    if len(files)!=13:raise ValueError("Exact 13 source files")
    mfraw=files["SOURCE_MANIFEST.json"].encode("utf8")
    if hashlib.sha256(mfraw).hexdigest()!=MF_SHA:raise ValueError("Exact source manifest")
    mf=json.loads(mfraw)
    expected={v["path"]:{k:v[k] for k in ("bytes","sha256")} for v in mf["members"]}
    if len(expected)!=12 or set(files)!=set(expected)|{"SOURCE_MANIFEST.json"}:raise ValueError("Complete source membership")
    expected["SOURCE_MANIFEST.json"]=desc(mfraw)
    identities={}
    for name,text in files.items():
        if "/" in name or name in ("",".","..") or type(text) is not str:raise ValueError("Flat source text only")
        body=text.encode("utf8")
        if desc(body)!=expected[name]:raise ValueError("Source member differs")
        identities[name]=write(source/name,body)
    write(WORK/"SOURCE_IDENTITIES.before.json",encoded(identities))
    oldroot=Path(packet["original_failed_source"]["workspace"])/"source"
    oldmfraw=stable(oldroot/"SOURCE_MANIFEST.json")
    if hashlib.sha256(oldmfraw).hexdigest()!=packet["original_failed_source"]["source_manifest_sha256"]:raise ValueError("Original source manifest differs")
    oldmf=json.loads(oldmfraw)
    oldpins={v["path"]:{k:v[k] for k in ("bytes","sha256")} for v in oldmf["members"]}
    oldpins["SOURCE_MANIFEST.json"]=desc(oldmfraw)
    old={}
    for name,pin in oldpins.items():
        body=stable(oldroot/name)
        if desc(body)!=pin:raise ValueError("Original failed source differs")
        old[name]=body.decode("utf8")
    if {x.name for x in oldroot.iterdir()}!=set(old):raise ValueError("Original flat source closure")
    changed=[]
    unchanged=[]
    for name in sorted(set(old)|set(files)):
        a=old.get(name)
        b=files.get(name)
        if a==b:
            unchanged.append({"path":name,**desc(b.encode("utf8"))})
        else:
            changed.append({"path":name,"old":None if a is None else desc(a.encode("utf8")),
                            "current":None if b is None else desc(b.encode("utf8"))})
    if changed!=packet["source_delta"]["changed"] or unchanged!=packet["source_delta"]["unchanged"]:raise ValueError("Exact original-to-v3 difference table")
    newplan=json.loads(files["PLAN_FIXED.json"])
    oldplan=json.loads(old["PLAN_FIXED.json"])
    if json.loads(files["MODEL_API.original.json"])!=json.loads(old["MODEL_API.original.json"]):raise ValueError("Original fifteen assets changed")
    for field in ("work_seconds","operator_seconds","cpu_seconds","memory_bytes","file_size_bytes","output_cap_bytes","control_cap_bytes","returned_metadata_reserve_bytes","public_archive_cap_bytes","free_bytes","open_files","cpu_count","nice"):
        if newplan["resources"][field]!=oldplan["resources"][field]:raise ValueError("Unchanged resource limit")
    for field in ("allowed_hosts","max_connections","max_redirects_per_open","window_bytes","read_bytes","socket_seconds","max_attempts_per_window","max_transient_retry_decisions","backoff_seconds"):
        if newplan["network"][field]!=oldplan["network"][field]:raise ValueError("Unchanged network retry/identity bound")
    write(WORK/"MINIMAL_V3.patch",packet["source_delta"]["patch"].encode("utf8"))
    write(WORK/"STATIC_SOURCE_DELTA.json",encoded({"changed":changed,"unchanged":unchanged,
        "all_prior_source_bytes_verified":True,"candidate_imports":0,
        "old_model_payloads_opened":0,"network_calls":0}))
    write(WORK/"SAVED_METADATA_ACCOUNTING.json","{\n  \"schema\": \"hepta.model-bounded-resume.saved-metadata-accounting.v1\",\n  \"scope\": \"Cached original manifest metadata only; no new body read, imports, DNS or GET\",\n  \"manifest\": {\n    \"bytes\": 687768,\n    \"sha256\": \"09260c3c7f4c33f1db96bb84c497a509f658e2c06cda5c9897b8a8efd8690957\"\n  },\n  \"original_complete_windows\": 385,\n  \"original_raw_parts\": 398,\n  \"original_raw_bytes\": 808976384,\n  \"complete_window_bytes\": 807403520,\n  \"strict_partials\": [\n    1310720,\n    262144\n  ],\n  \"new_model_bytes\": 202701382,\n  \"new_other_bytes\": 36864581,\n  \"new_total_bytes\": 239565963,\n  \"passed\": true\n}\n".encode("utf8"))
    parsed=[]
    for name in sorted(files):
        if name.endswith(".py"):
            text=files[name]
            tree=ast.parse(text,filename=str(source/name),mode="exec")
            compile(tree,str(source/name),"exec",dont_inherit=True)
            parsed.append({"path":name,"bytes":expected[name]["bytes"],"sha256":expected[name]["sha256"],
                           "ast":True,"compile_only":True,"executed":False})
    if len(parsed)!=7:raise ValueError("Exactly 7 Python AST/compile checks")
    after={name:desc(stable(source/name)) for name in files}
    if after!=identities or {p.name for p in source.iterdir()}!=set(files):raise ValueError("Source after differs")
    if stable(PACKET)!=raw or os.environ.get("HEPTA_RUNTIME_JOB_ID")!=job:raise ValueError("Packet or normal identity changed")
    write(WORK/"SOURCE_IDENTITIES.after.json",encoded(after))
    answer={"schema":"hepta.model-bounded-resume.static-preparation.v3","status":"PASSED",
        "source_manifest_sha256":MF_SHA,"packet":desc(raw),"source_root":str(source),
        "files":after,"python_ast_compile_only":parsed,"candidate_imports":0,
        "network_calls":0,"model_forwards":0,"private_target_reads":0,
        "old_failed_job_not_relabelled":True,"pure_cases_executed":0,"prior_model_parts_opened":0}
    write(WORK/"STATIC_RESULT.json",encoded(answer))
except BaseException as exc:
    primary={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    if created:
        try:write(WORK/"STATIC_FAILURE.json",encoded(primary))
        except BaseException as e:errors.append({"stage":"failure","error":repr(e)})
finally:
    if created:
        try:write(WORK/"STATIC_PROCESS.json",encoded({
            "status":"PASSED" if primary is None and not errors else "FAILED","error":primary,
            "finalization_errors":errors,"job_before":job,"job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "wall_seconds":time.monotonic()-started,"candidate_imports":0,
            "network_calls":0,"model_forwards":0,"private_target_reads":0}))
        except BaseException as e:errors.append({"stage":"process","error":repr(e)})
        try:
            members={}
            for p in sorted(WORK.rglob("*")):
                if p.is_symlink():raise ValueError("Unexpected static symlink")
                if p.is_file():members[p.relative_to(WORK).as_posix()]=desc(stable(p))
            mf=encoded({"members":members,"original_error":primary,"finalization_errors":errors})
            members["STATIC_FILE_MANIFEST.json"]=write(WORK/"STATIC_FILE_MANIFEST.json",mf)
            archive=WORK.with_suffix(".static.original.zip")
            with archive.open("xb") as handle:
                with zipfile.ZipFile(handle,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                    for name in sorted(members):z.writestr(name,stable(WORK/name))
                handle.flush();os.fsync(handle.fileno())
            with zipfile.ZipFile(archive) as z:
                if len(z.namelist())!=len(members) or set(z.namelist())!=set(members):raise ValueError("Complete static archive")
                for name,pin in members.items():
                    if desc(z.read(name))!=pin:raise ValueError("Static archive SHA/CRC/EOF")
            archive_identity={"path":str(archive),**desc(stable(archive,16*1024**2)),"members":len(members),"all_SHA_CRC_EOF":True}
        except BaseException as e:errors.append({"stage":"archive","error":repr(e)})
    result={"status":"PASSED" if primary is None and not errors and answer is not None else "FAILED",
        "source_root":str(WORK/"source"),"source_manifest_sha256":MF_SHA,"normal_job":job,
        "archive":archive_identity,"error":primary,"finalization_errors":errors,
        "candidate_imports":0,"network_calls":0,"model_forwards":0,"private_target_reads":0}
    if created:
        try:write(WORK/"STATIC_RECEIPT.json",encoded(result))
        except BaseException as e:errors.append({"stage":"receipt","error":repr(e)});result["status"]="FAILED"
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
sys.exit(0 if result["status"]=="PASSED" else 1)
