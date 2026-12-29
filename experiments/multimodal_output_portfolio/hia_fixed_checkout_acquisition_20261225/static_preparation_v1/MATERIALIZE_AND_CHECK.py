import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

BASE=Path("/home/qian-qi/work/ndu-hia-fixed-checkout-acquisition-29c21622-20261225-v1")
SOURCE=BASE/"source"
CONTROL=BASE/"static_first_v1"
EXPECTED_PACKET="9e72b45289e57ce137375b6835d777874e801e3f06e0d1ddb07297226cd297a8"
EXPECTED_MANIFEST="c111632386f3fbad68488c75ee1474c8333728fa76c26728dba3606af7fd96b2"
START=time.monotonic()
state={"schema":"hepta.fixed-checkout.source-static.v1","passed":False,
       "candidate_imports":0,"git_calls":0,"credential_reads":0,
       "solver_calls":0,"hepta_imports":0,"source_files":{},"python_checks":[]}
error=None
final_errors=[]
created=False
def digest(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def write(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        at=0
        while at<len(data):
            n=os.write(fd,memoryview(data)[at:])
            if not 0<n<=len(data)-at:raise OSError("short-write progress")
            at+=n
        os.fsync(fd)
    finally:os.close(fd)
    result=digest(path.read_bytes())
    if result!=digest(data):raise OSError("readback bytes differ")
    return result
def write_json(path,value):
    return write(path,(json.dumps(value,sort_keys=True,indent=2)+"\n").encode())
try:
    if BASE.resolve(strict=False)!=BASE:raise ValueError("root symlink refused")
    BASE.mkdir(exist_ok=False)
    SOURCE.mkdir(exist_ok=False)
    CONTROL.mkdir(exist_ok=False)
    created=True
    names=sorted(k for k in os.environ if k.startswith("HEPTA_"))
    if names!=["HEPTA_RUNTIME_JOB_ID"]:raise ValueError("unexpected runtime environment names")
    job=os.environ["HEPTA_RUNTIME_JOB_ID"]
    state.update(runtime_job_id=job,python_executable=sys.executable,
                 python_version=platform.python_version(),
                 python_implementation=platform.python_implementation(),
                 isolated=bool(sys.flags.isolated),no_site=bool(sys.flags.no_site))
    raw=sys.stdin.buffer.read(65537)
    write(CONTROL/"SOURCE_PACKET.original.json",raw)
    state["packet"]=digest(raw)
    if len(raw)!=47668 or state["packet"]["sha256"]!=EXPECTED_PACKET:
        raise ValueError("fixed packet identity differs")
    package=json.loads(raw)
    files=package["files"]
    if len(files)!=9:raise ValueError("fixed nine-member count differs")
    manifest_raw=files["SOURCE_MANIFEST.json"].encode()
    if hashlib.sha256(manifest_raw).hexdigest()!=EXPECTED_MANIFEST:
        raise ValueError("source manifest identity differs")
    manifest=json.loads(manifest_raw)
    if set(files)!=set(manifest["files"])|{"SOURCE_MANIFEST.json"}:
        raise ValueError("manifest membership differs")
    for name,text in sorted(files.items()):
        if "/" in name or "\\" in name or name in ("",".",".."):
            raise ValueError("source member path refused")
        data=text.encode("utf-8")
        expected=digest(manifest_raw) if name=="SOURCE_MANIFEST.json" else manifest["files"][name]
        if digest(data)!=expected:raise ValueError("payload member identity differs")
        state["source_files"][name]=write(SOURCE/name,data)
    write_json(CONTROL/"SOURCE_WRITTEN.json",{"files":state["source_files"]})
    for name in sorted(files):
        path=SOURCE/name
        raw_member=path.read_bytes()
        if digest(raw_member)!=state["source_files"][name]:raise ValueError("source changed")
        if name.endswith(".py"):
            tree=ast.parse(raw_member,filename=str(path),mode="exec")
            code=compile(tree,str(path),"exec",dont_inherit=True,optimize=0)
            state["python_checks"].append({"file":name,"ast":True,"compile":True,
                                           "code_executed":False,"sha256":hashlib.sha256(raw_member).hexdigest()})
            del code,tree
        elif name.endswith(".json"):
            json.loads(raw_member)
    if len(state["python_checks"])!=4:raise ValueError("four Python checks required")
    if os.environ["HEPTA_RUNTIME_JOB_ID"]!=job:raise ValueError("runtime job changed")
    state.update(passed=True,source_manifest_sha256=EXPECTED_MANIFEST,
                 source_root=str(SOURCE),source_packet_blob="1e69cd201acf0a430468aad2f3010f77aab9fc68")
except BaseException as exc:
    error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
finally:
    if created:
        for phase,path,value in (
            ("failure",CONTROL/"FAILURE.json",error),
            ("result",CONTROL/"RESULT.json",{**state,"error":error,
              "finalization_errors":list(final_errors),"wall_seconds":time.monotonic()-START})):
            if phase=="failure" and error is None:continue
            try:write_json(path,value)
            except BaseException as exc:
                item={"phase":phase,"type":type(exc).__name__,"message":str(exc)}
                final_errors.append(item)
                print(json.dumps(item),file=sys.stderr,flush=True)
    print(json.dumps({**state,"error":error,"finalization_errors":final_errors,
                      "passed":state["passed"] and error is None and not final_errors,
                      "wall_seconds":time.monotonic()-START},sort_keys=True),flush=True)
raise SystemExit(0 if state["passed"] and error is None and not final_errors else 1)
