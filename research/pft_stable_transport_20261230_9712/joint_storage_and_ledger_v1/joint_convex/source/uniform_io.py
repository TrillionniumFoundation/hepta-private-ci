"""Bound source/evidence reads and three selective NPZ decodes."""
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np

PINS={
 "original":{"name":"JOINT_SCALE_SOURCE_MANIFEST.json","bytes":4288,
  "sha256":"ee21f45ea84ede19bf63448487365e7158e3fdf54a838f6bbae4f562c1cd483d",
  "schema":"hepta.joint_scale.source_freeze.v1"},
 "global":{"name":"GLOBAL_FREEZE_V1.json","bytes":5784,
  "sha256":"c3dc7e2f3fcec8e61c1a37c14bab3b1a90846e2fee50cef81acaf4c9ca4964fa",
  "schema":"hepta.rank2-piecewise.freeze.v1"},
 "strict":{"name":"OPTIMIZED_STRICT_FREEZE_V1.json","bytes":5283,
  "sha256":"a982c6b42596db81f004e5be633d1ff3f4503be83dfbfadb10f79125ab6d9585",
  "schema":"hepta.rank2-optimized-strict.audit-freeze.v1"}}
WANTED={"input":{"base_w1","base_w3","head"},
        "analytic":{"C","D","original_selected_head"},
        "coefficients":{"a0","a1","v","w"}}
MAX_FILE_BYTES,MAX_ZIP_BYTES,MAX_MEMBERS=128*1024**2,256*1024**2,256


def sha(raw): return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")


def digest(value):
    if type(value) is not str or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("complete lowercase SHA256 required")


def decode_json(raw):
    def pairs(items):
        out={}
        for key,value in items:
            if key in out: raise ValueError("duplicate JSON key")
            out[key]=value
        return out
    def bad(value): raise ValueError("nonfinite JSON value")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)


def read_ref(ref,label,trace,limit=MAX_FILE_BYTES):
    row={"alias":label,"attempted":True,"completed":False,"identity_qualified":False}
    trace["file_read_ledger"].append(row)
    if type(ref) is not dict or set(ref)!={"path","bytes","sha256"}:
        raise ValueError("file reference schema mismatch")
    digest(ref["sha256"])
    if type(ref["path"]) is not str or type(ref["bytes"]) is not int or not 0<=ref["bytes"]<=limit:
        raise ValueError("file path/size outside fixed bounds")
    path=Path(ref["path"])
    if not path.is_absolute() or path.is_symlink() or not path.is_file() or path.stat().st_size!=ref["bytes"]:
        raise ValueError("frozen file type or size changed")
    with path.open("rb") as stream: raw=stream.read(limit+1)
    row.update(completed=True,python_read_bytes=len(raw))
    if len(raw)!=ref["bytes"] or sha(raw)!=ref["sha256"]:
        raise ValueError("frozen file bytes changed")
    row.update(identity_qualified=True,sha256=ref["sha256"])
    return raw


def array_record(array):
    return {"shape":list(array.shape),"dtype":str(array.dtype),"sha256":sha(array.tobytes(order="C"))}


def records(arrays): return {key:array_record(a) for key,a in sorted(arrays.items())}


def check_record(record):
    if (type(record) is not dict or set(record)!={"shape","dtype","sha256"}
            or type(record["shape"]) is not list or len(record["shape"])>3
            or any(type(n) is not int or not 0<=n<=768 for n in record["shape"])
            or record["dtype"] not in ("float32","float64","int64")):
        raise ValueError("array identity record outside fixed schema")
    count=1
    for n in record["shape"]: count*=n
    if count>768*768: raise ValueError("array element count outside fixed cap")
    digest(record["sha256"])


def load_selected(ref,role,manifest,trace):
    row={"role":role,"attempted":True,"np_load_invoked":False,"np_load_returned":False,
         "members_attempted":[],"members_completed":[],"completed":False,"used_identities_qualified":False}
    trace["npz_load_ledger"].append(row)
    if role not in WANTED or type(manifest) is not dict or not 1<=len(manifest)<=MAX_MEMBERS:
        raise ValueError("archive role/manifest count invalid")
    if not WANTED[role]<=set(manifest): raise ValueError("required used array absent")
    for name,record in manifest.items():
        if type(name) is not str or not name or "/" in name or "\\" in name:
            raise ValueError("unsafe array member name")
        check_record(record)
    raw=read_ref(ref,role,trace)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos=archive.infolist()
        if (len(infos)>MAX_MEMBERS or len({x.filename for x in infos})!=len(infos)
                or sum(x.file_size for x in infos)>MAX_ZIP_BYTES
                or any(x.is_dir() or "/" in x.filename or "\\" in x.filename for x in infos)
                or {x.filename for x in infos}!={name+".npy" for name in manifest}):
            raise ValueError("complete ZIP member roster/limit mismatch")
    values={};row["np_load_invoked"]=True
    with np.load(io.BytesIO(raw),allow_pickle=False) as archive:
        row["np_load_returned"]=True
        if len(archive.files)!=len(set(archive.files)) or set(archive.files)!=set(manifest):
            raise ValueError("complete decoded archive roster mismatch")
        row["member_roster_count"]=len(archive.files)
        for name in sorted(WANTED[role]):
            row["members_attempted"].append(name)
            a=archive[name].copy()
            row["members_completed"].append(name)
            if a.dtype not in (np.dtype("<f4"),np.dtype("<f8"),np.dtype("<i8")) or not np.isfinite(a).all():
                raise ValueError("nonfinite or unsupported used array")
            if array_record(a)!=manifest[name]: raise ValueError("used array identity mismatch")
            a.flags.writeable=False
            values[name]=a
    row.update(completed=True,used_identities_qualified=True,
               all_members_decoded=set(WANTED[role])==set(manifest))
    return values


def source_gate(role,root,trace):
    if role not in PINS or type(root) is not str or not Path(root).is_absolute():
        raise ValueError("source root/role invalid")
    root=Path(root).resolve(); pin=PINS[role]
    ref={"path":str(root/pin["name"]),"bytes":pin["bytes"],"sha256":pin["sha256"]}
    manifest=decode_json(read_ref(ref,role+":freeze",trace,4*1024**2))
    if manifest["schema"]!=pin["schema"] or type(manifest["files"]) is not list or len(manifest["files"])>128:
        raise ValueError("pinned source manifest schema/count mismatch")
    refs={role+":freeze":ref};sources={};hashes={}
    for item in manifest["files"]:
        rel=Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) in sources:
            raise ValueError("source path unsafe or repeated")
        path=root/rel
        if not path.resolve().is_relative_to(root): raise ValueError("source escaped root")
        alias=role+":source:"+str(rel)
        refs[alias]={"path":str(path),"bytes":item["bytes"],"sha256":item["sha256"]}
        sources[str(rel)]=read_ref(refs[alias],alias,trace,4*1024**2)
        hashes[str(rel)]=item["sha256"]
    required={"original":{"GELU_INPUT_MANIFEST.json","JOINT_SCALE_PROTOCOL.json"},
        "global":{"packet.py","coefficient_model.py","scalar_global.py","run_global_candidate.py"},
        "strict":{"joint_audit_bindings_v1.py","run_optimized_strict_v1.py"}}
    if not required[role]<=set(sources): raise ValueError("required source/pipeline closure absent")
    return {"manifest":manifest,"sha256":pin["sha256"],"sources":sources,"hashes":hashes,"refs":refs}


def link_file(record,ref,filename_key="name"):
    if (record["sha256"]!=ref["sha256"] or record["bytes"]!=ref["bytes"]
            or record[filename_key]!=Path(ref["path"]).name):
        raise ValueError("evidence file link mismatch")
