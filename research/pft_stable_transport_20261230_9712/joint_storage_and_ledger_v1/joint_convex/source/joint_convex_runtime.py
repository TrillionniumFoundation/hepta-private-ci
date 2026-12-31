"""Frozen standard-library gates for the two-archive complete-kappa scalar solve."""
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
CORE_SHA="c6b4f0ec1d439e7569255a30e8c5eaf7ffb93f93c67378361684274bd8b76657"
REUSED_PINS={'uniform_io.py': '189c562d3b65e11a86d746196ce9eb2cfc80e175c43924de8d15d31644bf0751', 'uniform_exact.py': '2b80f8490bf7890c108975b5d7d91d0cf5728d64ab9fec5721524f69fba9dcf3', 'uniform_evidence.py': '6f76dce88ee04b3aa95d2ff809a02fa24319c68b94c0e71eaf2127fe1576fbe0'}
SOLVER_PROOF_PINS={'solver_source/convex_joint.py': 'c6b4f0ec1d439e7569255a30e8c5eaf7ffb93f93c67378361684274bd8b76657', 'solver_source/frozen_scalar.py': 'df2fd2127c6f87bbcaeabdda0aef0ea1859cc3db4f04d62ca0b3f58f117f60f9', 'solver_source/test_convex_joint.py': '7db1e8a8d19a0897c5d402883a77418cfb959eca4ecc7381f8b35c65d2051846', 'solver_source/run_qualification.py': 'c72a53aa3aa28fcc66928d7df1505dc076f67450ab5d4f35f1c9c98ce02ae1ad', 'solver_source/THEORY_ZH.md': '8d01a138cbb84121f345fbfa7ee799451735adad774f9f8eb327240c84b6f23d', 'solver_source/QUALIFICATION_PROTOCOL_ZH.md': 'bef5d7f71c6771cda3dd0f5cd2012298c130c57f269ee904b2a1711d2eae7c42', 'solver_source/FROZEN_SCALAR_SOURCE_IDENTITY.json': '3b72d5d826ba5f845a404010365b92e252c500b57488fa60bf98bf0515f023d9', 'solver_source/QUALIFICATION_FREEZE_V1.json': '53ec410f0f6199503db5c59f838b501fc7d286dd09a67aa0c086a6f636c488c8', 'solver_source/qualification_v1/RESULTS.json': '0cd8027c6b27393d220bc7af09f93a1048001356e3ab9222d9f1323c4d4c8aa0', 'solver_source/qualification_v1/OPERATOR.json': 'da29057d99c1b506ad63461b65b788d06744d02a7dbcf9562d2bd970ea32ca0c', 'peer_review/CONVEX_JOINT_INDEPENDENT_REVIEW_V1_ZH.md': '3aac0e003872040a3217bf3d5db48acd0bbe12fbf6197e08331258b5df467264', 'peer_review/CONVEX_JOINT_REVIEW_IDENTITIES_V1.json': '05ff9b8f568987feecb464068875e9346582a5e3bc7af1c3b5578ffa2d600140', 'peer_review/AGGREGATE_KAPPA_GAIN_BOUND_V1_ZH.md': '76aa7164bb9179853a11e10286d881519a1358a97fc60a80200d56ba19a1ff18'}
EXECUTING={"solver_source/convex_joint.py","solver_source/frozen_scalar.py",
           "uniform_io.py","uniform_exact.py","uniform_evidence.py",
           "joint_convex_adapter.py","joint_convex_runtime.py","run_joint_convex_audit.py","run_joint_convex_operator.py"}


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
    if (freeze["schema"]!="hepta.joint-convex-readonly.freeze.v1" or freeze["profile"]!=PROFILE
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
    if not EXECUTING<=set(records) or records["solver_source/convex_joint.py"]["sha256"]!=CORE_SHA:
        raise ValueError("executing source closure is not frozen")
    if any(records[name]["sha256"]!=sha for name,sha in REUSED_PINS.items()):
        raise ValueError("reused frozen helper bytes differ")
    if not set(SOLVER_PROOF_PINS)<=set(records) or any(records[n]["sha256"]!=v for n,v in SOLVER_PROOF_PINS.items()):
        raise ValueError("new solver qualification/source/peer identities differ")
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
