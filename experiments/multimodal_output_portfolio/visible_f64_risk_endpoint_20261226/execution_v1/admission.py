"""Actual source/environment admission; no science imports occur here."""
import json
import os
from pathlib import Path
import re
import resource
import sys
from qualified_io import regular_bytes,digest,file_index

def load_json(path,cap=4194304):
    return json.loads(regular_bytes(path,cap))

def runtime_job():
    names=sorted(k for k in os.environ if k.startswith("HEPTA_"))
    if names!=["HEPTA_RUNTIME_JOB_ID"]:
        raise ValueError("Only inherited normal runtime job identity admitted")
    value=os.environ["HEPTA_RUNTIME_JOB_ID"]
    if re.fullmatch(r"[A-Za-z0-9_-]{1,160}",value) is None:
        raise ValueError("Bounded original runtime job identity required")
    return value

def environment(plan,expected_job=None,child=False):
    original=runtime_job()
    if expected_job is not None and original!=expected_job:
        raise ValueError("Inherited normal runtime identity changed")
    expected=plan["python"]
    if sys.implementation.name!=expected["implementation"] or tuple(sys.version_info[:3])!=tuple(expected["version"]):
        raise ValueError("Exact observed CPython version required")
    exe=Path(sys.executable).resolve(strict=True)
    if exe!=Path(expected["executable"]).resolve(strict=True):
        raise ValueError("Exact normal executable required")
    raw=regular_bytes(exe,16777216)
    if digest(raw)!=expected["sha256"] or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("Executable or isolated/no-bytecode flags differ")
    available=sorted(os.sched_getaffinity(0))
    if not available:
        raise ValueError("No admitted CPU")
    requested={available[0]};os.sched_setaffinity(0,requested)
    actual=sorted(os.sched_getaffinity(0))
    if actual!=sorted(requested) or os.getpriority(os.PRIO_PROCESS,0)!=plan["limits"]["nice"]:
        raise ValueError("CPU affinity or inherited nice differs")
    requested_limits={};actual_limits={}
    if child:
        l=plan["limits"]
        requested_limits={"RLIMIT_CPU":[l["cpu_soft_seconds"],l["cpu_hard_seconds"]],
            "RLIMIT_AS":[l["child_as_bytes"],l["child_as_bytes"]],
            "RLIMIT_FSIZE":[l["child_fsize_bytes"],l["child_fsize_bytes"]]}
        for name,pair in requested_limits.items():
            key=getattr(resource,name);resource.setrlimit(key,tuple(pair))
            actual_limits[name]=list(resource.getrlimit(key))
        if actual_limits!=requested_limits:
            raise ValueError("Actual child resource limits differ")
    return {"runtime_job_id":original,"implementation":sys.implementation.name,
        "python_version":list(sys.version_info[:3]),"sys_version":sys.version,
        "executable":str(exe),"executable_sha256":digest(raw),
        "isolated":sys.flags.isolated,"no_site":sys.flags.no_site,
        "dont_write_bytecode":sys.dont_write_bytecode,
        "affinity_requested":sorted(requested),"affinity_actual":actual,
        "nice":os.getpriority(os.PRIO_PROCESS,0),
        "limits_requested":requested_limits,"limits_actual":actual_limits}

def source_admission(root,manifest_name,expected_sha):
    root=Path(root);raw=regular_bytes(root/manifest_name,1048576)
    if digest(raw)!=expected_sha:
        raise ValueError("Frozen manifest SHA differs")
    manifest=json.loads(raw);expected={}
    for name,record in manifest["files"].items():
        rel=Path(name)
        if rel.is_absolute() or ".." in rel.parts or name==manifest_name:
            raise ValueError("Invalid frozen relative member")
        expected[name]={"bytes":record["bytes"],"sha256":record["sha256"]}
    expected[manifest_name]={"bytes":len(raw),"sha256":digest(raw)}
    if file_index(root)!=expected:
        raise ValueError("Complete frozen source set differs")
    return expected

def publication(path,commit,source_sha,executor_sha):
    raw=regular_bytes(path,1048576);value=json.loads(raw)
    required={"schema","commit","science_manifest","executor_manifest",
              "all_source_bytes_verified","execution_authorized"}
    if not required.issubset(value) or value.get("schema")!="risk.visible-f64-endpoint.root-publication.v1":
        raise ValueError("Explicit root publication receipt required")
    if re.fullmatch("[0-9a-f]{40}",commit) is None or value["commit"]!=commit:
        raise ValueError("Actual root publication commit required")
    if value["science_manifest"]!=source_sha or value["executor_manifest"]!=executor_sha:
        raise ValueError("Publication source identity differs")
    if value["all_source_bytes_verified"] is not True or value["execution_authorized"] is not True:
        raise ValueError("Root unique execution authority absent")
    return value,raw,{"bytes":len(raw),"sha256":digest(raw)}
