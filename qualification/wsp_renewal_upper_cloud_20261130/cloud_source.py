"""Curated public source and fixed-input authentication for a single cloud job."""
import hashlib
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys
import time

HEX=re.compile("[0-9a-f]{64}")
CAP=1<<20


def digest(raw):return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError("duplicate JSON field")
            result[key]=value
        return result
    def invalid(_):raise ValueError("nonfinite JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def path(root,name):
    rel=PurePosixPath(name)
    if rel.is_absolute() or str(rel)!=name or any(x in ("",".","..") for x in rel.parts):
        raise ValueError("canonical relative source path")
    current=Path(root)
    for part in rel.parts:
        current=current/part
        if current.is_symlink():raise ValueError("no source/input symlinks")
    return current


def read(file,expected,cap=CAP):
    if Path(file).is_symlink():raise ValueError("regular immutable source/input")
    with Path(file).open("rb") as stream:raw=stream.read(cap+1)
    if len(raw)>cap or len(raw)!=expected["bytes"] or digest(raw)!=expected["sha256"]:
        raise ValueError("complete immutable bytes differ")
    return raw


def origin_check(origin,cpu):
    if (set(origin)!={"pid","monotonic","cpu_before_staging"} or type(origin["pid"]) is not int
            or origin["pid"]!=os.getpid() or any(type(origin[k]) not in (int,float) or
                not math.isfinite(origin[k]) for k in ("monotonic","cpu_before_staging"))
            or not 0<=origin["monotonic"]<=time.monotonic()
            or not 0<=origin["cpu_before_staging"]<=cpu()):
        raise ValueError("same-process pre-staging clock and CPU origin")


def authenticate(root,p,protocol_raw):
    root=Path(root).resolve()
    if digest(protocol_raw)!=p["protocol_sha256"]:raise ValueError("complete study protocol")
    protocol=decode(protocol_raw)
    if (protocol["status"]!="FROZEN_FOR_ONE_STUDY" or protocol["cohort"] is None
            or protocol["resource_admission"] is None):
        raise ValueError("cloud study remains DRAFT; no science or entropy")
    if (p["status"]!="FROZEN_FOR_ONE_STUDY" or p["schema"]!="hepta-upper-cloud-job-v1"
            or type(p["fit"]) is not int or p["fit"] not in (11,23) or p["domain"] not in ("IID","OOD")
            or p["cohort_sha256"]!=protocol["cohort"]["sha256"]
            or p["history_sha256"]!=protocol["cohort"]["history_sha256"]
            or p["resource_admission_sha256"]!=protocol["resource_admission"]["sha256"]):
        raise ValueError("fixed source/cohort/resource/stratum header")
    for key in ("cohort_sha256","history_sha256","worlds_sha256","entropy_table_sha256","resource_admission_sha256"):
        if not isinstance(p[key],str) or not HEX.fullmatch(p[key]):raise ValueError("complete postseal identity")
    names=set(protocol["files"])|{"CLOUD_PROTOCOL.json"}
    actual=set()
    for parent,dirs,files in os.walk(root,followlinks=False):
        if any((Path(parent)/n).is_symlink() for n in dirs+files):raise ValueError("curated source has symlink")
        actual.update((Path(parent)/n).relative_to(root).as_posix() for n in files)
    if actual!=names:raise ValueError("exact complete public source closure")
    for name,expected in protocol["files"].items():read(path(root,name),expected)
    module_names=list(protocol["modules"])
    if any(name in sys.modules for name in module_names):raise ValueError("foreign or reused research module")
    sys.path.insert(0,str(root))
    for name,file in protocol["modules"].items():
        spec=importlib.util.find_spec(name)
        if spec is None or spec.origin is None or Path(spec.origin).resolve()!=path(root,file).resolve():
            raise ValueError("research import origin before execution")
    loaded={name:importlib.import_module(name) for name in module_names}
    for name,module in loaded.items():
        if Path(module.__file__).resolve()!=path(root,protocol["modules"][name]).resolve():
            raise ValueError("loaded immutable research origin")
    return protocol,loaded


def inputs(root,p,protocol,np,dc):
    case=protocol["cases"][str(p["fit"])]
    partition=p["partition"]
    if partition["fit"]!=p["fit"] or partition["domain"]!=p["domain"] or partition["n"]!=512:
        raise ValueError("one complete fixed stratum")
    expected={"parent.json.gz":case["parent"],"direct_head.f64":case["SEALED_DIRECT"],"bp_head.f64":case["SEALED_BP_RAW_DESCRIPTIVE"],
        "seeds.bin":{"bytes":16384,"sha256":partition["seed_table_sha256"]}}
    raw={name:read(path(root,name),pin,200000) for name,pin in expected.items()}
    import gzip,io
    with gzip.GzipFile(fileobj=io.BytesIO(raw["parent.json.gz"])) as stream:expanded=stream.read((1<<20)+1)
    if len(expanded)>1<<20:raise ValueError("bounded source parent JSON")
    base=decode(expanded);heads={"KEEP":dc.head(base)}
    for arm,name in (("SEALED_DIRECT","direct_head.f64"),("SEALED_BP_RAW_DESCRIPTIVE","bp_head.f64")):
        if len(raw[name])!=1568:raise ValueError("complete196F64 head")
        heads[arm]=np.frombuffer(raw[name],dtype="<f8").reshape(4,49)
    head_pins={arm:digest(head.tobytes()) for arm,head in heads.items()}
    if head_pins["KEEP"]!=case["parent_head_sha256"]:raise ValueError("original parent head")
    return base,heads,head_pins,raw["seeds.bin"],expected
