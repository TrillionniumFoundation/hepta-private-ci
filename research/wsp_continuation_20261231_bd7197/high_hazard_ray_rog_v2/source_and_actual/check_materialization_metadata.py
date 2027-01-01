"""Metadata-only check; imports no analysis, helper or NumPy module."""
import time
ENTRY = time.monotonic()
import resource as _er, signal as _es
def _alarm_entry(_s,_f): raise TimeoutError("Absolute metadata entry deadline")
for _k,_c in ((_er.RLIMIT_CPU,5),(_er.RLIMIT_AS,128<<20),(_er.RLIMIT_CORE,0)):
    _s,_h=_er.getrlimit(_k)
    _v=min([_c]+[x for x in (_s,_h) if x!=_er.RLIM_INFINITY])
    _er.setrlimit(_k,(_v,_v))
_es.signal(_es.SIGALRM,_alarm_entry)
_es.setitimer(_es.ITIMER_REAL,max(.001,ENTRY+8-time.monotonic()))
from pathlib import Path
import argparse, hashlib, importlib.metadata, json, os, resource, signal, sys
ROOT = Path(__file__).resolve().parent
def require(ok,message):
    if not ok: raise ValueError(message)
def alarm(_s,_f):
    raise TimeoutError("Materialization metadata deadline")
def main():
    for kind,cap in ((resource.RLIMIT_CPU,5),(resource.RLIMIT_AS,128<<20),(resource.RLIMIT_CORE,0)):
        soft,hard=resource.getrlimit(kind)
        limit=min([cap]+[x for x in (soft,hard) if x!=resource.RLIM_INFINITY])
        resource.setrlimit(kind,(limit,limit))
    signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,ENTRY+8-time.monotonic()))
    p=argparse.ArgumentParser()
    p.add_argument("--freeze-sha256",required=True)
    args=p.parse_args()
    raw=(ROOT/"SOURCE_FREEZE.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest()==args.freeze_sha256,"Exact freeze")
    freeze=json.loads(raw)
    require(freeze["schema"]=="hepta.posterior-ray-training-analysis.freeze.v1","Schema")
    out=ROOT/"MATERIALIZATION_RECEIPT.json"
    require(not out.exists(),"Unique metadata receipt")
    rows=[]
    compiled_sources=[]
    for item in freeze["files"]:
        d=item["descriptor"]; path=Path(d["path"])
        require(path.is_absolute() and path.is_file() and not path.is_symlink(),"Regular bound path")
        b=path.read_bytes()
        got=dict(path=str(path.resolve()),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
        require(got==d,"Original bytes "+str(path))
        if path.is_relative_to(ROOT):
            fd=os.open(path,os.O_RDONLY)
            try: os.fsync(fd)
            finally: os.close(fd)
        if path.is_relative_to(ROOT) and path.suffix==".py":
            compile(b,str(path),"exec",dont_inherit=True)
            compiled_sources.append(got)
        rows.append(dict(descriptor=got,readback_exact=True))
    env=json.loads((ROOT/"ENVIRONMENT_BINDING.json").read_text())
    actual=dict(python_version=sys.version,
                uname=dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
                numpy_distribution_version=importlib.metadata.version("numpy"),
                byteorder=sys.byteorder,available_affinity=sorted(os.sched_getaffinity(0)))
    require(actual["python_version"]==env["python_version"] and actual["uname"]==env["uname"]
            and actual["numpy_distribution_version"]==env["numpy_distribution_version"]
            and actual["byteorder"]==env["sys_byteorder"]=="little"
            and env["selected_cpu"] in actual["available_affinity"],"Current frozen environment")
    require("numpy" not in sys.modules,"No NumPy import in metadata phase")
    require(time.monotonic()-ENTRY<8,"Metadata deadline")
    result=dict(schema="hepta.posterior-ray-training-analysis.materialization.v1",
        freeze_sha256=args.freeze_sha256,all_frozen_files_verified=True,files=rows,
        actual_environment=actual,target_analysis_calls=0,target_helper_calls=0,
        input_array_decodes=0,training_rows_decoded=0,numpy_imports=0,
        scientific_execution_admitted=False,python_source_compile_without_execution=compiled_sources,
        elapsed_before_receipt_fsync_seconds=time.monotonic()-ENTRY)
    blob=(json.dumps(result,indent=2)+"\n").encode()
    with out.open("xb") as f:
        f.write(blob); f.flush(); os.fsync(f.fileno())
    fd=os.open(ROOT,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
    require(time.monotonic()-ENTRY<8,"Metadata final fsync deadline")
    print(json.dumps(dict(status="metadata_pass",bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest(),
        elapsed_including_fsync_seconds=time.monotonic()-ENTRY,target_analysis_calls=0)))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
