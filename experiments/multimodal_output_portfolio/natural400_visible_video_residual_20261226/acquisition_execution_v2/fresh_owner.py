"""Restore complete original accepted weights, never regenerate them from edit codes."""
from hashlib import sha256
import io
import numpy as np
import natural400_input as inputs
import natural400_heads as heads
import natural400_core as core
import conditional_repair as route
from fresh_io import parse,checked

NAMES=tuple(inputs.SHAPES)+tuple(v for m in range(4) for v in ("head%d_w"%m,"head%d_b"%m))+tuple(core.SHAPES)

def load(root,manifest_raw,manifest_sha,*,store):
    if type(manifest_raw) is not bytes or sha256(manifest_raw).hexdigest()!=manifest_sha:
        raise ValueError("Root-bound export of original complete accepted owner")
    manifest=parse(manifest_raw)
    if (manifest.get("schema")!="natural400.frozen-accepted-owner-export.v1"
        or manifest.get("owner_identity")!=route.EXPECTED_OWNER
        or tuple(r["parameter_id"] for r in manifest["parameters"])!=NAMES):
        raise ValueError("All seventeen original blocks in canonical order")
    values={}
    for record in manifest["parameters"]:
        name=record["parameter_id"]
        raw=checked(root,record["file"],8*1024**2)
        store.capture("accepted_owner_original_"+name,raw)
        value=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=4096)
        store.capture("accepted_owner_array_"+name,value)
        if type(value) is not np.ndarray or value.dtype!=np.dtype("<f8") or not np.isfinite(value).all():
            raise ValueError("Finite original F64 block")
        if list(value.shape)!=record["shape"] or value.dtype.str!=record["dtype"]:
            raise ValueError("Original block shape/dtype differs")
        values[name]=value
    iw=inputs.weights(*(values[n] for n in inputs.SHAPES))
    ho=heads.make_owner(tuple(values["head%d_w"%m] for m in range(4)),tuple(values["head%d_b"%m] for m in range(4)))
    owner=core.make_owner(iw,ho,*(values[n] for n in core.SHAPES))
    store.capture("accepted_owner_restored",owner)
    if owner.identity!=route.EXPECTED_OWNER or sum(a.size for a in values.values())!=825327:
        raise ValueError("Full original accepted owner identity differs")
    return owner

def export_original(owner,origin,*,output,store):
    """Transport only: save original array values from an already authenticated capture."""
    owner.validate()
    if owner.identity!=route.EXPECTED_OWNER:raise ValueError("Exact original accepted-text owner")
    required={"result_commit","capture_name","source_manifest_sha256","original_frame_sha256"}
    if (type(origin) is not dict or set(origin)!=required
        or origin["result_commit"]!="e7106124bdf9aa75a50d07619d4819e454976270"
        or origin["capture_name"]!="snapshot_001114_selected_complete_owner_after_cohort_gate"
        or any(type(origin[k]) is not str or len(origin[k])!=64 for k in ("source_manifest_sha256","original_frame_sha256"))):
        raise ValueError("Root-authenticated actual accepted capture provenance")
    values=dict(owner.input_weights.arrays())
    for mode in range(4):
        values["head%d_w"%mode]=owner.head_owner.weights[mode]
        values["head%d_b"%mode]=owner.head_owner.biases[mode]
    values.update(dict(owner.arrays()))
    rows=[]
    for name in NAMES:
        array=values[name];store.capture("original_owner_export_array_"+name,array)
        stream=io.BytesIO();np.save(stream,array,allow_pickle=False);raw=stream.getvalue()
        item=output.put("parameters/"+name+".npy",raw)
        rows.append({"parameter_id":name,"dtype":array.dtype.str,"shape":list(array.shape),"file":item})
    return {"schema":"natural400.frozen-accepted-owner-export.v1","owner_identity":owner.identity,
            "parameters":rows,"origin":origin,"original_F64_values_preserved":True,
            "NPY_headers_are_new_transport_not_claimed_old_file_bytes":True,"initializer_or_model_replayed":False}
