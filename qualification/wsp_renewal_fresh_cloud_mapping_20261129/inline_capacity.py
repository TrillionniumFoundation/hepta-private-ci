"""Size a complete formal Colab code input; never draw seeds or execute it."""
import base64
import hashlib
import json
import re

CODE_LIMIT = 262144
PARENT_SIZES = {11: 172526, 23: 172558}
HEAD_BYTES = 196 * 8
SEED_BYTES = 512 * 32

BOOTSTRAP = r'''import os,resource,time
ORIGIN={"monotonic":time.monotonic(),"cpu_before_staging":sum(resource.getrusage(resource.RUSAGE_SELF)[:2])}
os.umask(0o077)
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_CPU,(480,485))
resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
import base64,hashlib,json,runpy,signal,urllib.request
from pathlib import Path,PurePosixPath
P=json.loads(__PAYLOAD__)
if P["status"]!="FROZEN_FOR_ONE_STUDY":raise RuntimeError("capacity draft is not executable")
def stop(*_):raise TimeoutError("fixed whole scientific wall deadline")
signal.signal(signal.SIGALRM,stop)
signal.setitimer(signal.ITIMER_REAL,max(.001,540-(time.monotonic()-ORIGIN["monotonic"])))
def digest(b):return hashlib.sha256(b).hexdigest()
def save(path,b):
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
data=Path("inputs");data.mkdir(mode=0o700)
for name,row in P.pop("blobs").items():
    b=base64.b64decode(row["base64"],validate=True)
    if len(b)!=row["bytes"] or digest(b)!=row["sha256"]:raise ValueError("whole private input differs")
    save(data/name,b)
bundle=P["source_bundle"]
url="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+bundle["commit"]+"/"+bundle["path"]
request=urllib.request.Request(url,headers={"Accept-Encoding":"identity"})
with urllib.request.urlopen(request,timeout=30) as r:
    if r.status!=200:raise ValueError("public pinned source status")
    raw=r.read(1048577)
if len(raw)!=bundle["bytes"] or len(raw)>1048576 or digest(raw)!=bundle["sha256"]:raise ValueError("public complete source bundle differs")
source=Path("source");source.mkdir(mode=0o700)
items=json.loads(raw)["files"]
if not 1<=len(items)<=128 or len({r["path"] for r in items})!=len(items):raise ValueError("unique bounded source closure")
for row in items:
    rel=PurePosixPath(row["path"])
    if rel.is_absolute() or ".." in rel.parts or str(rel)!=row["path"]:raise ValueError("source path")
    b=(base64.b64decode(row["content"],validate=True) if row.get("encoding")=="base64" else row["content"].encode("utf-8"))
    if len(b)!=row["bytes"] or digest(b)!=row["sha256"]:raise ValueError("complete source member")
    path=source.joinpath(*rel.parts);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True);save(path,b)
entry_rel=PurePosixPath(P["entry"])
if entry_rel.is_absolute() or ".." in entry_rel.parts or str(entry_rel)!=P["entry"]:raise ValueError("entry path")
entry=source.joinpath(*entry_rel.parts)
if entry.is_symlink() or digest(entry.read_bytes())!=P["entry_sha256"]:raise ValueError("batch entry identity")
# Source bundle and its future exact entry API must be frozen before use.
runpy.run_path(str(entry),init_globals={"SEALED_JOB":P,"SEALED_INPUTS":str(data),"SCIENTIFIC_ORIGIN":ORIGIN},run_name="__main__")
'''


def blob(value):
    return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest(),
            "base64": base64.b64encode(value).decode("ascii")}


def assemble(metadata, parent, direct_head, bp_head, seeds):
    if metadata.get("status")!="DRAFT_NOT_EXECUTABLE_CAPACITY_ONLY":
        raise ValueError("this capacity builder has no scientific execution authority")
    if metadata["fit"] not in PARENT_SIZES or metadata["domain"] not in ("IID", "OOD"):
        raise ValueError("one fixed stratum per job")
    if len(parent) != PARENT_SIZES[metadata["fit"]] or any(
            len(v) != HEAD_BYTES for v in (direct_head, bp_head)) or len(seeds) != SEED_BYTES:
        raise ValueError("complete fixed-size files required; no fragment input")
    for name in ("study_sha256","cohort_sha256","entropy_table_sha256","history_sha256",
                 "worlds_sha256","entry_sha256"):
        if not re.fullmatch("[0-9a-f]{64}", metadata[name]): raise ValueError("complete identity")
    bundle = metadata["source_bundle"]
    if (not re.fullmatch("[0-9a-f]{40}", bundle["commit"])
            or not re.fullmatch("[0-9a-f]{64}", bundle["sha256"])
            or not 1 <= bundle["bytes"] <= 1048576
            or not re.fullmatch("qualification/[A-Za-z0-9_./-]{1,250}",bundle["path"])):
        raise ValueError("public pinned complete dependency bundle")
    payload = dict(metadata, blobs={"parent.json.gz":blob(parent), "direct_head.f64":blob(direct_head),
        "bp_head.f64":blob(bp_head), "seeds.bin":blob(seeds)})
    raw = BOOTSTRAP.replace("__PAYLOAD__",repr(json.dumps(payload,sort_keys=True,separators=(",",":")))).encode()
    if len(raw)>CODE_LIMIT:raise ValueError("complete code exceeds formal limit")
    compile(raw,"capacity_only.py","exec")  # Parse, do not evaluate.
    return raw


def synthetic_metadata(fit,domain):
    return {"schema":"hepta-four-job-input-capacity-v1","status":"DRAFT_NOT_EXECUTABLE_CAPACITY_ONLY",
        "fit":fit,"domain":domain,"worlds":512,"first_global_world":(0 if fit==11 else 1024)+(0 if domain=="IID" else 512),"state_cap":312500,
        "source_bundle":{"commit":"0"*40,"path":"qualification/wsp_renewal_upper_fresh_cloud_20261129/SOURCE_BUNDLE.json",
                         "bytes":1048576,"sha256":"0"*64},
        "entry":"qualification/wsp_renewal_upper_fresh_cloud_20261129/run_batch.py",
        **{key:"0"*64 for key in ("study_sha256","cohort_sha256","entropy_table_sha256",
                                 "history_sha256","worlds_sha256","entry_sha256")}}


def measure():
    result=[]
    for fit in (11,23):
        for domain in ("IID","OOD"):
            raw=assemble(synthetic_metadata(fit,domain),bytes(PARENT_SIZES[fit]),
                         bytes(HEAD_BYTES),bytes(HEAD_BYTES),bytes(SEED_BYTES))
            result.append({"fit":fit,"domain":domain,"complete_code_bytes":len(raw),
                           "remaining_bytes":CODE_LIMIT-len(raw),"synthetic_code_sha256":hashlib.sha256(raw).hexdigest()})
    return result


if __name__=="__main__":
    print(json.dumps({"status":"CAPACITY_ONLY_ZERO_ENTROPY_ZERO_EXECUTION","cases":measure()},sort_keys=True))
