import hashlib
import json
from pathlib import Path
import numpy as np

out = Path("/tmp/rsi_mixture_effect_bounds_26aed_v1")
out.mkdir(exist_ok=True)
paths = {
    "parent": (Path("/tmp/rsi_mixture_witness_26aed_v2/panel_parent.model.npz"), "2b48975f41b4f2a2123cd301b463d6163362fbbb049fa6d4f84472a7bf75ce1f"),
    "balanced_transfer": (Path("/workspace/scratch/26aed7e827ca/rsi_mixture_v2_attempt1/output/balanced_transfer.model.npz"), "7eff43a818e8c0fcb2974c0ce30265e4e8477b8547c1fbacd652b194e4f3bcd7"),
    "normalization_residual": (Path("/workspace/scratch/26aed7e827ca/rsi_mixture_v2_attempt1/output/normalization_residual.model.npz"), "853531aced7bfbb032ec57d089ebf778c93bb79cbcc1d79e0a3d706ca07fe0d7"),
}
models = {}
for label, (path, expected) in paths.items():
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    with np.load(path, allow_pickle=False) as z:
        arrays = {key: z[key].copy() for key in z.files if key != "metadata"}
        meta = json.loads(z["metadata"].tobytes())
    models[label] = (arrays, meta, {"bytes": len(raw), "sha256": expected})
parent, meta, parent_file = models["parent"]
width = json.loads(meta["config"])["width"]
rows = parent["readout"][:, width:width+4].tolist()
children = []
fields = ("schema", "config", "encoder", "backend", "runtime", "contract", "exact_receipt")
for label in ("balanced_transfer", "normalization_residual"):
    child, cm, ident = models[label]
    assert {k:meta[k] for k in fields} == {k:cm[k] for k in fields}
    assert set(parent) == set(child)
    fixed = sorted(set(parent)-{"memory_weights"})
    for key in fixed:
        a,b=parent[key],child[key]
        assert a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes(), key
    children.append({"name":label,"model_identity":cm["identity"],"file":ident,
                     "memory_weights":child["memory_weights"].tolist(),
                     "fixed_array_names":fixed})
original = Path("/workspace/scratch/26aed7e827ca/rsi_mixture_v2_attempt1/output/RESULT.json").read_bytes()
results = json.loads(original)
data = {"schema":"hepta.mixture-effect-inputs.v1","source_commit":"2004907ad3f061f9613e60d1edf00ca3111845e4",
        "source_model_git_blob":"c3feaf2f06fb22f424b668a4c3076c7284ff2ba9",
        "prior_evidence_commit":"2af327b36436334062f8a55beeb4fa616c65e3dd",
        "parent_identity":meta["identity"],"parent_file":parent_file,
        "readout_array_sha256":hashlib.sha256(parent["readout"].tobytes()).hexdigest(),
        "readout_array_shape":list(parent["readout"].shape),"memory_rows":rows,
        "parent_weights":parent["memory_weights"].tolist(),"children":children,
        "same_fixed_metadata_fields":list(fields),"only_memory_weights_array_changed":True,
        "original_result_sha256":hashlib.sha256(original).hexdigest(),
        "existing_witnesses":[{"name":c["name"],"actual_output_difference":c["actual_output_difference"]} for c in results["cases"]],
        "state_lower_literal":-1e-12,"state_upper_literal":1+1e-12,
        "materialization":{"numpy":np.__version__,"model_imports":0,"model_constructions":0,"forward_calls":0}}
payload=json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n"
(out/"INPUTS.json").write_text(payload)
print(json.dumps({"path":str(out/"INPUTS.json"),"bytes":len(payload.encode()),"sha256":hashlib.sha256(payload.encode()).hexdigest(),"readout_shape":list(parent["readout"].shape),"fixed_arrays_per_child":len(children[0]["fixed_array_names"]),"forward_calls":0,"inputs":data}))

