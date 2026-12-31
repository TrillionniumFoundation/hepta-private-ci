"""Frozen standard-library gates for the two-archive kappa domination audit."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource

PROFILE={"cpus":1,"threads":1,"memory_bytes":512*1024**2,"file_bytes":8*1024**2,
         "cpu_seconds":180,"wall_seconds":180,"python":"3.12.16",
         "numpy":"2.3.5","scipy":"1.17.0"}
UPSTREAM_SHAS={"original":"ee21f45ea84ede19bf63448487365e7158e3fdf54a838f6bbae4f562c1cd483d",
               "global":"c3dc7e2f3fcec8e61c1a37c14bab3b1a90846e2fee50cef81acaf4c9ca4964fa",
               "strict":"a982c6b42596db81f004e5be633d1ff3f4503be83dfbfadb10f79125ab6d9585"}
CORE_SHA="9e975571133463e30a3a5005aefd0b2c1170a0046a47aac8a49b039d6e27878e"
REUSED_PINS={'uniform_io.py': '189c562d3b65e11a86d746196ce9eb2cfc80e175c43924de8d15d31644bf0751', 'uniform_exact.py': '2b80f8490bf7890c108975b5d7d91d0cf5728d64ab9fec5721524f69fba9dcf3', 'uniform_evidence.py': '6f76dce88ee04b3aa95d2ff809a02fa24319c68b94c0e71eaf2127fe1576fbe0'}
EXECUTING={"kappa_domination.py","uniform_io.py","uniform_exact.py","uniform_evidence.py",
           "kappa_adapter.py","kappa_runtime.py","run_kappa_audit.py","run_kappa_operator.py"}


def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result: raise ValueError("duplicate JSON key")
            result[key]=value
        return result
    def bad(value): raise ValueError("nonfinite JSON value")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)


def digest(value):
    if type(value) is not str or len(value)!=64 or any(x not in "0123456789abcdef" for x in value):
        raise ValueError("complete lowercase SHA256 required")


def identity(path,limit=4*1024**2):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:
        raise ValueError("frozen source/request file outside type/size bounds")
    with path.open("rb") as stream: raw=stream.read(limit+1)
    if len(raw)>limit: raise ValueError("read exceeded file cap")
    return raw,{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def freeze_gate(root,freeze_path,expected_sha,request_path):
    digest(expected_sha)
    root=Path(root).resolve()
    raw,fr=identity(freeze_path)
    if fr["sha256"]!=expected_sha: raise ValueError("audit freeze identity mismatch")
    freeze=strict_json(raw)
    if (freeze["schema"]!="hepta.kappa-domination.freeze.v1" or freeze["profile"]!=PROFILE
            or freeze["upstream_source_freezes"]!=UPSTREAM_SHAS
            or freeze["qualification"]["passed"] is not True
            or type(freeze["files"]) is not list or not 1<=len(freeze["files"])<=128):
        raise ValueError("audit freeze/profile/qualification mismatch")
    if any(type(freeze["profile"][key]) is not type(value) for key,value in PROFILE.items()):
        raise ValueError("profile value types differ")
    records={}
    for item in freeze["files"]:
        if type(item) is not dict or set(item)!={"path","bytes","sha256"}:
            raise ValueError("freeze source entry schema mismatch")
        rel=Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) in records:
            raise ValueError("unsafe/repeated frozen path")
        path=root/rel
        if not path.resolve().is_relative_to(root): raise ValueError("frozen path escaped source root")
        digest(item["sha256"])
        _,observed=identity(path)
        if observed!={"bytes":item["bytes"],"sha256":item["sha256"]}:
            raise ValueError("frozen source bytes changed")
        records[str(rel)]=observed
    if not EXECUTING<=set(records) or records["kappa_domination.py"]["sha256"]!=CORE_SHA:
        raise ValueError("executing source closure is not frozen")
    if any(records[name]["sha256"]!=sha for name,sha in REUSED_PINS.items()):
        raise ValueError("reused frozen helper bytes differ")
    request_raw,request_id=identity(request_path,128*1024)
    if request_id!=freeze["request"]:
        raise ValueError("frozen request identity mismatch")
    return freeze,strict_json(request_raw),{"freeze":fr,"request":request_id,"sources":records}


def profile_gate(numpy_version,scipy_version):
    observed={"cpus":len(os.sched_getaffinity(0)),"python":platform.python_version(),
              "numpy":numpy_version,"scipy":scipy_version}
    if any(observed[key]!=PROFILE[key] for key in observed):
        raise ValueError("fixed CPU/software profile differs")
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        if os.environ.get(name)!="1": raise ValueError("single-thread environment required")
    for kind,key in ((resource.RLIMIT_AS,"memory_bytes"),(resource.RLIMIT_FSIZE,"file_bytes"),
                     (resource.RLIMIT_CPU,"cpu_seconds")):
        if resource.getrlimit(kind)!=(PROFILE[key],PROFILE[key]):
            raise ValueError("resource soft/hard limits differ from frozen profile")
    return dict(PROFILE)


def save(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False)
        stream.write("\n")
