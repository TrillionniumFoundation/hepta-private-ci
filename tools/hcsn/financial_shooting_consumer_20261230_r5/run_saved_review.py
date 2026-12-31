"""Resource-bounded saved arithmetic only; never imports a scientific model."""
import argparse, hashlib, json, os, resource, runpy, sys, time, traceback
from pathlib import Path

SOURCE_SHA="9fd4ab6816d76f9f230295ded34793d0aeb83f6858c4d6d9df9d537020cde69e"
SUMMARY_SHA="7c069ea4b819b20f26458b271919a579df8269ae3d36d0d583bb3ecb3b9ad79d"
CALLS_SHA="cfd23d00421cb0bd10091a9f3a53e9700ea92f3b59fdbdc5d4d5c726a1a9ea4a"
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser()
    for name in ("source","summary","calls","output","resource-output"):
        p.add_argument("--"+name,required=True,type=Path)
    a=p.parse_args()
    if a.output.exists() or a.resource_output.exists():
        raise ValueError("Review outputs must be new")
    began=time.perf_counter()
    cpu=min(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpu})
    resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(10,15))
    receipt={"scope":"saved scalar arithmetic only","new_financial_calls":0,
             "new_ODE_solves":0,"new_queries":0,"new_exp_calls":0,
             "affinity":sorted(os.sched_getaffinity(0)),
             "RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
             "RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
             "source_sha256_before":sha(a.source),
             "summary_sha256_before":sha(a.summary),"calls_sha256_before":sha(a.calls)}
    status=1
    try:
        if receipt["source_sha256_before"]!=SOURCE_SHA:
            raise ValueError("Fixed review source identity failed")
        if receipt["summary_sha256_before"]!=SUMMARY_SHA or receipt["calls_sha256_before"]!=CALLS_SHA:
            raise ValueError("Original saved input identity failed")
        if not __debug__: raise ValueError("Optimized Python forbidden")
        sys.argv=[str(a.source),"--summary",str(a.summary),"--calls",str(a.calls),"--output",str(a.output)]
        try:
            runpy.run_path(str(a.source),run_name="__main__")
        except SystemExit as e:
            status=int(e.code or 0)
    except BaseException as e:
        receipt["failure"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
        status=1
    finally:
        receipt["source_sha256_after"]=sha(a.source)
        receipt["summary_sha256_after"]=sha(a.summary)
        receipt["calls_sha256_after"]=sha(a.calls)
        receipt["unchanged_inputs_and_source"]=(
            receipt["source_sha256_after"]==SOURCE_SHA and
            receipt["summary_sha256_after"]==SUMMARY_SHA and
            receipt["calls_sha256_after"]==CALLS_SHA)
        if not receipt["unchanged_inputs_and_source"]: status=1
        receipt["exit_code"]=status
        receipt["elapsed_seconds"]=time.perf_counter()-began
        receipt["maxrss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        receipt["python"]=sys.version
        if a.output.is_file():
            receipt["review_output_sha256"]=sha(a.output)
            receipt["review_output_bytes"]=a.output.stat().st_size
        a.resource_output.write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    return status
if __name__=="__main__": raise SystemExit(main())
