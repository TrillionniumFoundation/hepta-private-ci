"""Four frozen NPZ decodes and one existing-parent mapping; no candidate reconstruction."""
import hashlib
from fractions import Fraction
import io
import json
from pathlib import Path
import struct
import sys
import time
import types
import zipfile

import numpy as np
import bound_storage_gap as bound

PARENT_MANIFEST_SHA = "ee21f45ea84ede19bf63448487365e7158e3fdf54a838f6bbae4f562c1cd483d"
PARENT_CORE_SHA = "5863f3cd889a4b89e00485b52f7471d5522929eec744bb4f820a3b150ae4025c"
PARENT_MANIFEST_BYTES = 4288
ARTIFACTS = {"input", "analytic", "coefficients", "candidate", "input_manifest",
             "analytic_manifest", "candidate_manifest", "public_results", "strict_results"}
ARCHIVES = ("input", "analytic", "coefficients", "candidate")
MAX_FILE_BYTES, MAX_ZIP_BYTES, MAX_ZIP_MEMBERS = 128*1024**2, 256*1024**2, 256


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def json_bytes(raw):
    def bad(value):
        raise ValueError("nonfinite JSON constant")
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=bad)


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def serializable(value):
    if isinstance(value,Fraction):
        def decimal(integer):
            sign="-" if integer<0 else ""
            integer=abs(integer)
            return sign+str(integer//10**18)+"."+str(integer%10**18).zfill(18)
        numerator=value.numerator*10**18
        low=numerator//value.denominator
        high=-((-numerator)//value.denominator)
        return {"numerator_hex":hex(value.numerator),"denominator_hex":hex(value.denominator),
                "decimal_lower":decimal(low),"decimal_upper":decimal(high)}
    if isinstance(value,dict): return {key:serializable(item) for key,item in value.items()}
    if isinstance(value,(list,tuple)): return [serializable(item) for item in value]
    return value


def read_reference(ref, label, result, limit=MAX_FILE_BYTES):
    row = {"alias":label,"attempted":True,"completed":False,"identity_qualified":False}
    result["file_read_ledger"].append(row)
    if type(ref) is not dict or set(ref) != {"path", "bytes", "sha256"}:
        raise ValueError("file reference schema mismatch")
    bound._digest(ref["sha256"])
    if type(ref["bytes"]) is not int or not 0 <= ref["bytes"] <= limit:
        raise ValueError("file size cap violated")
    if type(ref["path"]) is not str:
        raise ValueError("file path must be a string")
    path = Path(ref["path"])
    if not path.is_absolute() or path.is_symlink() or not path.is_file() or path.stat().st_size != ref["bytes"]:
        raise ValueError("file type or declared size changed")
    with path.open("rb") as stream:
        raw = stream.read(limit+1)
    row["completed"] = True
    row["python_read_bytes"] = len(raw)
    if len(raw) != ref["bytes"] or sha_bytes(raw) != ref["sha256"]:
        raise ValueError("file byte identity changed")
    row["identity_qualified"] = True
    row["sha256"] = ref["sha256"]
    return raw


def array_records(values):
    return {name:{"shape":list(a.shape),"dtype":str(a.dtype),
                  "sha256":sha_bytes(a.tobytes(order="C"))} for name,a in sorted(values.items())}


def load_archive(ref, label, expected, result):
    row={"alias":label,"attempted":True,"completed":False,"identity_qualified":False,
         "np_load_invoked":False,"np_load_returned":False,"members_attempted":0,"members_completed":0}
    result["npz_load_ledger"].append(row)
    if type(expected) is not dict or not 1 <= len(expected) <= MAX_ZIP_MEMBERS:
        raise ValueError("NPZ array manifest outside fixed cap")
    for name, record in expected.items():
        if (type(name) is not str or not name or "/" in name or "\\" in name
                or type(record) is not dict or set(record)!={"shape","dtype","sha256"}
                or type(record["shape"]) is not list or len(record["shape"])>3
                or any(type(n) is not int or not 0 <= n <= 768 for n in record["shape"])
                or record["dtype"] not in ("float32","float64","int64")):
            raise ValueError("invalid complete NPZ array record")
        elements=1
        for n in record["shape"]: elements*=n
        if elements>768*768:
            raise ValueError("NPZ array element count exceeds fixed cap")
        bound._digest(record["sha256"])
    raw=read_reference(ref,label,result)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info=archive.infolist()
        if (len(info)>MAX_ZIP_MEMBERS or len({x.filename for x in info})!=len(info)
                or sum(x.file_size for x in info)>MAX_ZIP_BYTES
                or any(x.is_dir() or "/" in x.filename or "\\" in x.filename for x in info)):
            raise ValueError("NPZ container exceeds fixed limits")
        if {x.filename for x in info}!={name+".npy" for name in expected}:
            raise ValueError("NPZ member roster mismatch")
    values={}
    row["np_load_invoked"]=True
    with np.load(io.BytesIO(raw),allow_pickle=False) as archive:
        row["np_load_returned"]=True
        if len(archive.files)!=len(set(archive.files)) or set(archive.files)!=set(expected):
            raise ValueError("NPZ decoded roster mismatch")
        for name in sorted(archive.files):
            row["members_attempted"]+=1
            values[name]=archive[name].copy()
            row["members_completed"]+=1
    row["completed"]=True
    if array_records(values)!=expected:
        raise ValueError("NPZ complete array identity mismatch")
    row["identity_qualified"]=True
    return values


def parent_source_gate(root, result):
    root=Path(root).resolve()
    manifest_path=root/"JOINT_SCALE_SOURCE_MANIFEST.json"
    manifest_ref={"path":str(manifest_path),"bytes":PARENT_MANIFEST_BYTES,"sha256":PARENT_MANIFEST_SHA}
    manifest_raw=read_reference(manifest_ref,"parent_source_manifest",result)
    manifest=json_bytes(manifest_raw)
    if manifest["schema"]!="hepta.joint_scale.source_freeze.v1" or len(manifest["files"])>128:
        raise ValueError("original source manifest schema/count mismatch")
    qualified, sources, refs={},{},{"parent_source_manifest":manifest_ref}
    for item in manifest["files"]:
        rel=Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) in qualified:
            raise ValueError("unsafe or repeated original source path")
        path=root/rel
        if not path.resolve().is_relative_to(root):
            raise ValueError("original source escaped fixed root")
        label="parent_source:"+str(rel)
        refs[label]={"path":str(path),"bytes":item["bytes"],"sha256":item["sha256"]}
        raw=read_reference(refs[label],label,result)
        qualified[str(rel)]=sha_bytes(raw)
        sources[str(rel)]=raw
    if qualified.get("joint_scale_core.py")!=PARENT_CORE_SHA:
        raise ValueError("original parameter mapper identity changed")
    result["parent_source_manifest_sha256"]=PARENT_MANIFEST_SHA
    return root,qualified,sources,refs


def map_original(data, root, sources, result):
    """Compile the verified original bytes directly, without cached bytecode."""
    closure=("reference.one_row_construct","column_shift_core","dyadic_norms",
             "joint_scale","joint_scale_core")
    names=("reference",)+closure
    previous={name:sys.modules.get(name) for name in names}
    try:
        package=types.ModuleType("reference")
        package.__path__=[str(root/"reference")]
        sys.modules["reference"]=package
        for name in closure:
            rel=name.replace(".","/")+".py"
            row={"module":name,"sha256":sha_bytes(sources[rel]),"attempted":True,"completed":False}
            result["parent_module_ledger"].append(row)
            module=types.ModuleType(name)
            module.__file__=str(root/rel)
            module.__package__=name.rpartition(".")[0]
            sys.modules[name]=module
            exec(compile(sources[rel],module.__file__,"exec",dont_inherit=True),module.__dict__)
            if "." in name: setattr(package,name.rpartition(".")[2],module)
            row["completed"]=True
        core=sys.modules["joint_scale_core"]
        if (core.base is not sys.modules["column_shift_core"]
                or core.ref is not sys.modules["reference.one_row_construct"]
                or core.parameters.__code__.co_filename!=str(root/"joint_scale_core.py")):
            raise ValueError("original mapper dependency identity mismatch")
        result["original_parent_mapping_attempted"]+=1
        original=core.parameters(data)
        result["original_parent_mapping_completed"]+=1
        return original
    finally:
        for name,old in previous.items():
            if old is None: sys.modules.pop(name,None)
            else: sys.modules[name]=old


def link_record(record, ref, filename_key="name"):
    if (record["sha256"]!=ref["sha256"] or record["bytes"]!=ref["bytes"]
            or record[filename_key]!=Path(ref["path"]).name):
        raise ValueError("manifest file cross-link mismatch")


def link_metadata(request, documents, qualified, sources):
    refs=request["artifacts"]
    im,am,cm,pub,strict=(documents[k] for k in
        ("input_manifest","analytic_manifest","candidate_manifest","public_results","strict_results"))
    protocol=json_bytes(sources["JOINT_SCALE_PROTOCOL.json"])
    if (im["schema"]!="hepta.laya_gelu.input_binding.v1"
            or refs["input_manifest"]["sha256"]!=qualified["GELU_INPUT_MANIFEST.json"]
            or am["schema"]!="hepta.joint_scale.candidate_manifest.v1"
            or am["input_sha256"]!=refs["input"]["sha256"]
            or protocol["input_sha256"]!=refs["input"]["sha256"]
            or am["protocol_sha256"]!=qualified["JOINT_SCALE_PROTOCOL.json"]
            or am["source_manifest_sha256"]!=PARENT_MANIFEST_SHA):
        raise ValueError("original analytic/input/source lineage mismatch")
    link_record(im["private_artifact"],refs["input"],"filename")
    link_record(am["analytic"],refs["analytic"])
    if (cm["schema"]!="hepta.rank2-piecewise.candidate-manifest.v1"
            or pub["schema"]!="hepta.rank2-piecewise.construction.v1"
            or pub["status"]!="constructed_and_receivers_verified"
            or pub["new_candidates_attempted"]!=1 or pub["new_candidates_completed"]!=1
            or pub["bound_bytes_unchanged"] is not True
            or pub["freeze_sha256"]!=cm["freeze_sha256"]):
        raise ValueError("candidate/public-result lineage or completion mismatch")
    link_record(cm["candidate"],refs["candidate"])
    link_record(cm["coefficient_archive"],refs["coefficients"])
    if (set(cm["candidate_arrays"])!=set(bound.FIELDS)|{"selected_rows","targets","left","right","u"}
            or set(cm["coefficient_arrays"])!={"a0","a1","v","w","q0","q1"}
            or set(cm["original_fields"])!=set(bound.FIELDS)
            or cm["final_fields"]!={k:cm["candidate_arrays"][k] for k in bound.FIELDS}):
        raise ValueError("complete new archive/ten-field roster mismatch")
    if (strict["schema"]!="hepta.rank2-optimized-strict.result.v1" or strict["status"]!="evaluated"
            or strict["bound_bytes_unchanged"] is not True or strict["unchanged_other_eight_fields"] is not True):
        raise ValueError("strict external result incomplete")
    for key,role in (("candidate","candidate"),("coefficients","coefficients"),
                     ("manifest","candidate_manifest"),("result","public_results")):
        if strict["new_artifact_sha256"][key]!=refs[role]["sha256"]:
            raise ValueError("strict result refers to different new artifacts")
    if strict["new_artifact_sha256"]["freeze"]!=cm["freeze_sha256"]:
        raise ValueError("strict result freeze differs")
    for evidence in (pub["parent_artifact_sha256"],strict["original_artifact_sha256"]):
        for key,role in (("input","input"),("input_manifest","input_manifest"),
                         ("analytic","analytic"),("candidate_manifest","analytic_manifest")):
            if evidence[key]!=refs[role]["sha256"]:
                raise ValueError("parent artifact cross-link mismatch")
        if (evidence["source_manifest"]!=PARENT_MANIFEST_SHA
                or evidence["protocol"]!=qualified["JOINT_SCALE_PROTOCOL.json"]):
            raise ValueError("parent source/protocol cross-link mismatch")


def audit_files(request, *, trace=None):
    """Four archive decodes; partial ledgers survive ordinary Python failures."""
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError("trace must be None or an empty ordinary dict")
    result={} if trace is None else trace
    result.update(schema="hepta.storage-gap.file-audit.v1",status="running",phase="validation",
        completed=False,error_type=None,file_read_ledger=[],npz_load_ledger=[],parent_module_ledger=[],
        original_parent_mapping_attempted=0,original_parent_mapping_completed=0,
        bound_adapter_attempted=0,bound_adapter_completed=0,bound_adapter_trace={},
        arrays_or_model_constructed=0,packet_decodes=0,model_forwards=0,optimizations=0,
        logical_io_bytes=None,physical_io_bytes=None,post_binding_attempted=False,post_binding_completed=False)
    started,cpu=time.perf_counter(),time.process_time()
    post_refs={}
    try:
        if (sys.byteorder!="little" or type(request) is not dict
                or set(request)!={"schema","artifacts","parent_source","dimensions"}
                or request["schema"]!="hepta.storage-gap.file-request.v1"
                or type(request["artifacts"]) is not dict or set(request["artifacts"])!=ARTIFACTS):
            raise ValueError("file request schema/host mismatch")
        if (type(request["dimensions"]) is not dict
                or set(request["dimensions"])!={"feature","selected","constraints"}
                or any(type(x) is not int for x in request["dimensions"].values())):
            raise ValueError("declared dimensions schema mismatch")
        refs=request["artifacts"]
        result["artifact_sha256"]={k:v["sha256"] for k,v in refs.items()}
        result["phase"]="parent_source"
        root,qualified,sources,parent_refs=parent_source_gate(request["parent_source"],result)
        post_refs.update(parent_refs)
        result["phase"]="metadata"
        documents={}
        for role in sorted(ARTIFACTS-set(ARCHIVES)):
            documents[role]=json_bytes(read_reference(refs[role],role,result))
            post_refs[role]=refs[role]
        link_metadata(request,documents,qualified,sources)
        manifests={"input":documents["input_manifest"]["arrays"],
            "analytic":documents["analytic_manifest"]["analytic_arrays"],
            "coefficients":documents["candidate_manifest"]["coefficient_arrays"],
            "candidate":documents["candidate_manifest"]["candidate_arrays"]}
        arrays={}
        for role in ARCHIVES:
            result["phase"]="decode_"+role
            arrays[role]=load_archive(refs[role],role,manifests[role],result)
            post_refs[role]=refs[role]
        data,analytic,coeff,candidate=(arrays[k] for k in ARCHIVES)
        result["phase"]="original_parent_mapping"
        original=map_original(data,root,sources,result)
        cm=documents["candidate_manifest"]
        if array_records(original)!=cm["original_fields"]:
            raise ValueError("original ten-field mapper output differs from frozen parent")
        rows=candidate["selected_rows"]
        if (rows.dtype!=np.dtype("<i8") or rows.ndim!=1 or rows.size<1
                or np.any(rows<4) or np.any(rows>=original["base_w1"].shape[0])
                or np.any(rows[1:]<=rows[:-1])):
            raise ValueError("candidate selected rows outside original physical scope")
        identities=array_records({"w":coeff["w"]})["w"]
        if (array_records({"w":analytic["original_selected_head"]})["w"]!=identities
                or array_records({"w":data["head"][rows]})["w"]!=identities):
            raise ValueError("frozen stored physical-head mapping differs")
        measured={"feature":int(original["base_w1"].shape[0]),"selected":int(rows.size),
                  "constraints":int(analytic["C"].shape[0])}
        if measured!=request["dimensions"]:
            raise ValueError("measured dimensions differ from fixed request")
        groups={"coefficients":{k:coeff[k] for k in bound.ROSTERS["coefficients"]},
            "analytic":{k:analytic[k] for k in bound.ROSTERS["analytic"]},
            "original_fields":original,"final_fields":{k:candidate[k] for k in bound.FIELDS},
            "candidate_aux":{k:candidate[k] for k in bound.ROSTERS["candidate_aux"]}}
        scalar=documents["public_results"]["scalar"]
        u=scalar["u_binary64"]
        if type(u) is not float or not 0<u<=1:
            raise ValueError("public stored-u must be a finite binary64 in (0,1]")
        binding={"schema":bound.SCHEMA,"parent_id":cm["parent_id"],
            "u_binary64_bits_hex":format(struct.unpack("<Q",struct.pack("<d",u))[0],"016x"),
            "proxy_energy":scalar["binary64_u_exact_proxy_energy"],
            "groups":{"coefficients":{k:cm["coefficient_arrays"][k] for k in groups["coefficients"]},
                "analytic":{k:manifests["analytic"][k] for k in groups["analytic"]},
                "original_fields":cm["original_fields"],"final_fields":cm["final_fields"],
                "candidate_aux":{k:cm["candidate_arrays"][k] for k in groups["candidate_aux"]}}}
        result["phase"]="bound_exact_storage_gap"
        result["bound_adapter_attempted"]+=1
        output=bound.bind_and_audit(groups,binding,trace=result["bound_adapter_trace"])
        result["bound_adapter_completed"]+=1
        result.update(dimensions=measured,parent_id=cm["parent_id"],
            stored_head_mapping_verified=True,physical_head_recomputed_here=False,
            strict_probability_bounds_recomputed_here=False,
            strict_result_linked_as_existing_evidence=True,file_provenance_verified_here=True,
            output=serializable(output))
        result["completed"]=True
        return result
    except BaseException as exc:
        result["error_type"]=type(exc).__name__
        raise
    finally:
        result["phase_at_exit"]=result["phase"]
        if post_refs:
            result["post_binding_attempted"]=True
            try:
                for label,ref in sorted(post_refs.items()):
                    read_reference(ref,"post:"+label,result)
                result["post_binding_completed"]=True
            except BaseException as exc:
                result.update(completed=False,post_binding_error_type=type(exc).__name__)
                raise
            finally:
                result["status"]="completed" if result["completed"] else "failed"
                result["internal_cost"]={"wall_seconds":time.perf_counter()-started,
                                         "cpu_seconds":time.process_time()-cpu}
        else:
            result["status"]="failed"
            result["internal_cost"]={"wall_seconds":time.perf_counter()-started,
                                     "cpu_seconds":time.process_time()-cpu}
