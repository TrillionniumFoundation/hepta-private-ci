"""Read-only publication/source/environment admission; no numerical qualification."""
import decimal
import fractions
import _decimal
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sys

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read_file(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular nonsymlink file required: "+str(path))
    return path.read_bytes()

def environment():
    def info(path):
        path=Path(path).resolve()
        data=read_file(path)
        return {"path":str(path),"bytes":len(data),"sha256":digest(data)}
    return {"python_version":sys.version,"executable_argument":sys.executable,
            "executable":info(sys.executable),"platform":platform.platform(),
            "cpu_count":os.cpu_count(),
            "affinity":sorted(os.sched_getaffinity(0)),
            "libmpdec_version":_decimal.__libmpdec_version__,
            "stdlib":{"decimal":info(decimal.__file__),"fractions":info(fractions.__file__),
                      "decimal_extension":info(_decimal.__file__)}}

def admit(root,publication_path,expected_manifest,require_affinity):
    root=Path(root)
    if not re.fullmatch(r"[0-9a-f]{64}",expected_manifest):
        raise ValueError("invalid source manifest identity")
    raw=read_file(root/"SOURCE_MANIFEST.json")
    if digest(raw)!=expected_manifest:
        raise ValueError("source manifest mismatch")
    manifest=json.loads(raw)
    if manifest.get("schema")!="hepta-frozen-first-passage-source-v1":
        raise ValueError("source manifest schema")
    indexed={}
    for row in manifest["files"]:
        name=row["path"]
        if not isinstance(name,str) or Path(name).name!=name or name in indexed:
            raise ValueError("non-flat or duplicate source member")
        data=read_file(root/name)
        if len(data)!=row["bytes"] or digest(data)!=row["sha256"]:
            raise ValueError("source member mismatch: "+name)
        indexed[name]={"bytes":len(data),"sha256":digest(data)}
    actual=set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("source tree symlink")
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
    if actual!=set(indexed)|{"SOURCE_MANIFEST.json"}:
        raise ValueError("source inventory mismatch")
    publication_raw=read_file(publication_path)
    publication=json.loads(publication_raw)
    if (publication.get("publication_verified") is not True
        or publication.get("repository")!="TrillionniumFoundation/hepta-private-ci"
        or publication.get("source_manifest_sha256")!=expected_manifest
        or not re.fullmatch(r"[0-9a-f]{40}",publication.get("source_commit",""))):
        raise ValueError("actual immutable publication receipt required")
    pub={}
    for row in publication["files"]:
        name=row["source_relative_path"]
        if name in pub or not re.fullmatch(r"[0-9a-f]{40}",row["git_blob"]):
            raise ValueError("duplicate publication or missing Git blob")
        if row["git_path"].split("/")[-1]!=name:
            raise ValueError("publication source/Git path binding")
        pub[name]={"bytes":row["bytes"],"sha256":row["sha256"]}
    expected=dict(indexed)
    expected["SOURCE_MANIFEST.json"]={"bytes":len(raw),"sha256":expected_manifest}
    if pub!=expected:
        raise ValueError("publication file set mismatch")
    protocol=json.loads(read_file(root/"PROTOCOL.json"))
    if protocol.get("schema")!="hepta-frozen-first-passage-protocol-v1":
        raise ValueError("protocol schema")
    lock=json.loads(read_file(root/"ENVIRONMENT_LOCK.json"))
    observed=environment()
    for key in ("python_version","executable","platform","cpu_count","libmpdec_version","stdlib"):
        if observed[key]!=lock["observed"][key]:
            raise ValueError("environment identity mismatch: "+key)
    for row in lock["startup_modules"]:
        module=sys.modules.get(row["module"])
        filename=getattr(module,"__file__",None)
        if not filename:
            raise ValueError("normal startup module not loaded")
        path=Path(filename).resolve()
        data=read_file(path)
        if {"module":row["module"],"path":str(path),"bytes":len(data),"sha256":digest(data)}!=row:
            raise ValueError("normal startup module identity mismatch")
    dependency_lock=json.loads(read_file(root/"DEPENDENCY_LOCK.json"))
    if dependency_lock.get("schema")!="hepta-frozen-first-passage-dependency-lock-v1":
        raise ValueError("dependency lock schema")
    if dependency_lock["startup_modules"]!=lock["startup_modules"]:
        raise ValueError("startup/dependency identity mismatch")
    if dependency_lock["python_executable_sha256"]!=observed["executable"]["sha256"]:
        raise ValueError("dependency interpreter mismatch")
    for row in dependency_lock["files"]:
        data=read_file(row["path"])
        if len(data)!=row["bytes"] or digest(data)!=row["sha256"]:
            raise ValueError("retained dependency file mismatch")
    if not sys.dont_write_bytecode:
        raise ValueError("bytecode generation must be disabled")
    if require_affinity and observed["affinity"]!=protocol["resources"]["affinity"]:
        raise ValueError("run affinity mismatch")
    if any(os.environ.get(k)!=v for k,v in protocol["resources"]["thread_environment"].items()):
        raise ValueError("run thread environment mismatch")
    if protocol["numeric"]!={"precision":90,"rounding":"ROUND_HALF_EVEN",
                            "identity_tolerance":"1e-50","fd_epsilon":"1e-16","fd_tolerance":"1e-24"}:
        raise ValueError("numeric profile drift")
    from common import R_LEVELS,B_VALUES,NU_VALUES,S_VALUES
    if protocol["matrix"]!={"r":list(R_LEVELS),"b":[str(v) for v in B_VALUES],
                            "nu":[str(v) for v in NU_VALUES],"s":[str(v) for v in S_VALUES]}:
        raise ValueError("fixed matrix drift")
    return {"schema":"hepta-frozen-first-passage-admission-v1",
            "source_commit":publication["source_commit"],"source_manifest_sha256":expected_manifest,
            "publication_sha256":digest(publication_raw),
            "source_members":len(indexed),"environment":observed,"protocol":protocol}
