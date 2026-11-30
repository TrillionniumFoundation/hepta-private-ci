import os,resource,sys,time
ORIGIN={"pid":os.getpid(),"monotonic":time.monotonic(),"cpu_before_staging":sum(resource.getrusage(resource.RUSAGE_SELF)[:2])}
sys.dont_write_bytecode=True
import base64,hashlib,json,runpy,signal,traceback,urllib.request
from pathlib import Path,PurePosixPath
P=json.loads(__PAYLOAD__)
def digest(b):return hashlib.sha256(b).hexdigest()
def stop(*_):raise TimeoutError("whole scientific wall540; no retry")
def save(p,b):
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def rel(s):
    p=PurePosixPath(s)
    if p.is_absolute() or str(p)!=s or "\\" in s or "\0" in s or any(x in (".","..") for x in p.parts):raise ValueError("relative path")
    return p
error=None
try:
    if P["status"]!="FROZEN_FOR_ONE_STUDY":raise ValueError("study remains DRAFT")
    os.umask(0o077)
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(480,485));resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    signal.signal(signal.SIGALRM,stop);signal.setitimer(signal.ITIMER_REAL,max(.001,540-time.monotonic()+ORIGIN["monotonic"]))
    data=Path("inputs");data.mkdir(mode=0o700)
    blobs=P.pop("blobs")
    if set(blobs)!={"parent.json.gz","direct_head.f64","bp_head.f64","seeds.bin"}:raise ValueError("four complete inputs")
    for name,row in blobs.items():
        b=base64.b64decode(row["base64"],validate=True)
        if len(b)!=row["bytes"] or digest(b)!=row["sha256"]:raise ValueError("whole input")
        save(data/name,b)
    bundle=P["source_bundle"];url="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+bundle["commit"]+"/"+bundle["path"]
    with urllib.request.urlopen(urllib.request.Request(url,headers={"Accept-Encoding":"identity"}),timeout=30) as r:
        if r.status!=200:raise ValueError("source status")
        raw=r.read(1048577)
    if len(raw)!=bundle["bytes"] or len(raw)>1048576 or digest(raw)!=bundle["sha256"]:raise ValueError("whole source bundle")
    source=Path("source");source.mkdir(mode=0o700);items=json.loads(raw)["files"]
    if not 1<=len(items)<=128 or len({r["path"] for r in items})!=len(items):raise ValueError("source closure")
    for row in items:
        b=row["content"].encode("utf-8");p=source.joinpath(*rel(row["path"]).parts)
        if len(b)!=row["bytes"] or digest(b)!=row["sha256"]:raise ValueError("source member")
        p.parent.mkdir(parents=True,exist_ok=True);save(p,b)
    entry=source.joinpath(*rel(P["entry"]).parts)
    if entry.is_symlink() or digest(entry.read_bytes())!=P["entry_sha256"]:raise ValueError("entry identity")
    dep=runpy.run_path(str(source/"cloud_dependencies.py"))["prepare"](source,P,ORIGIN)
    print(json.dumps({"dependency_prepared":dep},allow_nan=False),file=sys.stderr)
    runpy.run_path(str(entry),init_globals={"SEALED_JOB":P,"SEALED_INPUTS":str(data),"SCIENTIFIC_ORIGIN":ORIGIN,"DEPENDENCY_PREPARATION":dep},run_name="__main__")
except BaseException:
    error=traceback.format_exc()[-2048:];raise
finally:
    a,b=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    print(json.dumps({"bootstrap_exit_observed":True,"error":error,"cpu_seconds":a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime,"wall_seconds":time.monotonic()-ORIGIN["monotonic"],"cost_scope":"self and waited children; official stopped-group terminal also required","original_origin":ORIGIN},allow_nan=False,separators=(",",":")),file=sys.stderr)
