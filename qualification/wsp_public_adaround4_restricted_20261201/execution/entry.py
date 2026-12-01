"""DRAFT fixed-input entry and export. Never downloads or submits a provider job."""
import time
STARTED=time.monotonic()
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback

IDENTITY="wsp-public-adaround4-20261201-4cbd-v1"
BASE=Path("/tmp/hepta_public_adaround4_20261201_v1")
SOURCE=BASE/"package"
EXPORT=Path("/kaggle/working/adaround4-evidence")
LIMIT=64<<20


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def write(path,raw):
    with path.open("xb") as stream:
        count=stream.write(raw)
        if count!=len(raw):raise OSError("short create-only export")
        stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)


def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def main():
    if not sys.dont_write_bytecode:raise ValueError("Python -B")
    request_path,request_sha=sys.argv[1:]
    qraw=Path(request_path).read_bytes()
    if len(qraw)>65536 or hashlib.sha256(qraw).hexdigest()!=request_sha:raise ValueError("entry request")
    q=json.loads(qraw)
    praw=(SOURCE/"OWNER_PROTOCOL.json").read_bytes()
    if len(praw)>131072 or pin(praw)!=q["owner_protocol"]:raise ValueError("entry protocol")
    p=json.loads(praw)
    if (q["request_id"]!=IDENTITY or p["request_id"]!=IDENTITY or
        p["status"]!="FROZEN_FOR_ONE_PUBLIC_ADAROUND4_CUDA_OWNER"):
        raise ValueError("DRAFT cannot run")
    for name,expected in p["source_files"].items():
        if pin((SOURCE/name).read_bytes())!=expected:raise ValueError("entry source")
    if resource.getrlimit(resource.RLIMIT_AS)!=(resource.RLIM_INFINITY,resource.RLIM_INFINITY):
        raise ValueError("ordinary CUDA address-space profile")
    hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard!=resource.RLIM_INFINITY and hard<1865:raise ValueError("inherited CPU hard limit")
    resource.setrlimit(resource.RLIMIT_CPU,(1860,1865))
    resource.setrlimit(resource.RLIMIT_FSIZE,(LIMIT,LIMIT))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if any(os.environ.get(k)!="1" for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS",
                                           "OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS")):
        raise ValueError("fixed thread environment")
    EXPORT.mkdir(parents=False,exist_ok=False)
    write(BASE/"ENTRY_ONCE_CLAIM.json",encode({"request_id":IDENTITY,"request_sha256":request_sha,
                                            "status":"CLAIMED","replay_allowed":False}))
    progress={}
    result={"schema":"hepta.adaround.entry-final.v1","request_id":IDENTITY,"status":"FAILED",
            "scientific_state":"NOT_YET_OBSERVED","writer_closed":False,
            "files":{},"progress":progress,"error":None}
    external=None
    def whole_budget():
        u=resource.getrusage(resource.RUSAGE_SELF)
        waited=0. if external is None else external["owner_process"]["waited_cpu_prefix_seconds"]
        if u.ru_utime+u.ru_stime+waited>1860 or time.monotonic()-STARTED>1920:
            raise TimeoutError("whole entry CPU/wall including closed export")
    def export_fixed(relative,target,total,expected=None):
        whole_budget()
        path=BASE/relative
        st=path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>LIMIT:
            raise ValueError("fixed closed export")
        raw=path.read_bytes()
        if len(raw)!=st.st_size:raise ValueError("export source extent")
        if expected is not None and pin(raw)!=expected:
            raise ValueError("closed archive differs from owner whole pin")
        total+=len(raw)
        if total>LIMIT-(1<<20):raise ValueError("reserve final export metadata")
        result["files"][target]=write(EXPORT/target,raw)
        whole_budget()
        return total
    def retain_closed_failure():
        if progress.get("closed_prefix_collection_attempted"):
            raise ValueError("one closed-prefix collection; no retry")
        progress["closed_prefix_collection_attempted"]=True
        if external is None or not external["writer_closed"]:
            raise ValueError("known closed writer required for failure archive")
        if "ada_closed_prefix" in sys.modules:raise ValueError("preloaded recovery collector")
        spec=importlib.util.spec_from_file_location("ada_closed_prefix",SOURCE/"execution/closed_prefix.py")
        collector=importlib.util.module_from_spec(spec);spec.loader.exec_module(collector)
        recovered=collector.recover(BASE,SOURCE,q,qraw,external,whole_budget)
        result["recovered_closed_prefix"]=recovered
        total=export_fixed("RECOVERED_CLOSED_PREFIX.zip","RECOVERED_CLOSED_PREFIX.zip",0,
                           {"bytes":recovered["bytes"],"sha256":recovered["sha256"]})
        for name in ("EXTERNAL_PROCESS_RETURNED.json","EXTERNAL_WAIT4.json"):
            if (BASE/name).exists():
                total=export_fixed(name,name,total)
        result["status"]="FAILED_CLOSED_PREFIX_RETAINED"
    try:
        if "ada_observer" in sys.modules:raise ValueError("preloaded observer")
        spec=importlib.util.spec_from_file_location("ada_observer",SOURCE/"execution/observer.py")
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        external=module.run(request_path,request_sha,STARTED,progress)
        result["writer_closed"]=external["writer_closed"]
        result["scientific_state"]=("KNOWN_CLOSED" if external["writer_closed"] else "UNKNOWN")
        # The unknown branch exports only this entry's own diagnosis. It never
        # opens the owner directory, its streams or scientific partial files.
        if external["writer_closed"]:
            if external["qualified_before_export"]:
                names=("owner/RESULTS.zip","owner/OWNER_FINAL.json","owner/PROCESS_RESULT.json",
                       "EXTERNAL_PROCESS_RETURNED.json","EXTERNAL_WAIT4.json")
                total=0
                for relative in names:
                    path=BASE/relative
                    if not path.exists():raise ValueError("complete owner export missing")
                    expected=None
                    if relative=="owner/RESULTS.zip":
                        a=external["owner_final"]["archive"]
                        expected={"bytes":a["bytes"],"sha256":a["sha256"]}
                    total=export_fixed(relative,relative.replace("/","__"),total,expected)
                result["status"]="COMPLETE"
            else:
                retain_closed_failure()
        else:
            result["status"]="UNKNOWN_WRITER_CLEANUP"
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"message":str(exc),
                         "traceback":traceback.format_exc(limit=12)}
        if external is None and progress.get("returned_external_wait4") is not None:
            external=progress["returned_external_wait4"]
            result["writer_closed"]=external["writer_closed"]
        if external is not None and external["writer_closed"]:
            result["scientific_state"]="KNOWN_CLOSED"
            # A receipt-write failure after returned wait4 does not erase that
            # closure proof. Collect once only if no export/recovery has begun.
            if not result["files"] and not progress.get("closed_prefix_collection_attempted"):
                try:retain_closed_failure()
                except BaseException as tail:
                    result["closed_recovery_error"]={"type":type(tail).__name__,"message":str(tail)}
        elif progress.get("owner_dispatch_attempted"):
            result["scientific_state"]="UNKNOWN"
    usage=resource.getrusage(resource.RUSAGE_SELF)
    self_cpu=usage.ru_utime+usage.ru_stime
    waited=(external["owner_process"]["scientific_cpu_seconds"]
            if external is not None and external["owner_process"]["scientific_cost_complete"] else None)
    result["cost_before_final_metadata"]={
        "entry_self_CPU":self_cpu,"complete_owner_wait4_CPU":waited,
        "whole_CPU":self_cpu+waited if waited is not None else None,
        "whole_wall":time.monotonic()-STARTED,
        "nested_science_CPU_added_again":False,
        "data_delivery_cost_included":False,
        "GPU_active_kernel_time_measured":False,
        "final_metadata_and_entry_interpreter_tail_included":False}
    result["provider_execution_or_hard_timeout_verified"]=False
    if result["status"]=="COMPLETE" and (waited is None or self_cpu+waited>1860 or
                                        time.monotonic()-STARTED>1920):
        result["status"]="FAILED"
        result["final_whole_budget_exceeded"]=True
    final_raw=encode(result)
    if len(final_raw)>1<<19:raise ValueError("reserved entry-final extent")
    result["files"]["ENTRY_FINAL.json"]=write(EXPORT/"ENTRY_FINAL.json",final_raw)
    manifest={"schema":"hepta-artifact-manifest-v1","request_id":IDENTITY,
              "files":[{"path":name,**value} for name,value in sorted(result["files"].items())]}
    manifest_raw=encode(manifest)
    if len(manifest_raw)>1<<19:raise ValueError("reserved export-manifest extent")
    write(EXPORT/"ARTIFACT_MANIFEST.json",manifest_raw)
    # Every export is already close/fsynced. This actual final extent gate
    # includes archive framing and both final metadata files.
    observed_export_bytes=sum(path.lstat().st_size for path in EXPORT.iterdir())
    if observed_export_bytes>LIMIT:raise ValueError("actual complete export extent")
    print(json.dumps({"status":result["status"],"files":len(result["files"]),
                      "observed_export_bytes":observed_export_bytes,
                      "cost":result["cost_before_final_metadata"]},sort_keys=True),flush=True)
    return 0 if result["status"]=="COMPLETE" else 1


if __name__=="__main__":
    raise SystemExit(main())
