"""CPU-authored budget-feature readout and orthogonal state probe; no fitting."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

FIELDS=("posterior_ready", "hold_endpoint_ready", "emit_endpoint_ready", "hold_value_div4",
        "emit_value_div4", "value_div4", "observed_cost_div4", "budget_margin_div256", "stop_value_div4")


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(4*1024*1024),b""):h.update(b)
    return h.hexdigest()


def compile_head(parent, output, source_root):
    sys.path.insert(0,str(Path(source_root).resolve()))
    from evaluate import read_manifest, read_tensor
    from compile_structured import checked_parent_layout
    root,m=read_manifest(parent)
    cfg,layout=checked_parent_layout(m)
    if m["design"]["rule_outputs_depend_on_nonlinear_branch_in_exact_arithmetic"] is not False:
        raise ValueError("this ablation requires the declared protected-lane parent")
    semantic=read_tensor(root,layout["input_projection.weight"])
    if semantic.shape!=(cfg.width,32):raise ValueError("expected a 32D semantic lane")
    index=np.arange(cfg.width,dtype=np.float64)+.5
    probe=np.sqrt(2/cfg.width)*np.cos(np.pi/cfg.width*index*32)
    readout=np.concatenate((semantic[:,:9].T,probe[None].astype(np.float32)),axis=0).astype("<f4")
    bias=np.zeros(10,dtype="<f4")
    encoder=np.zeros((32,9),dtype="<f4");encoder[:9]=np.eye(9,dtype="<f4")
    if "torch" in sys.modules:raise AssertionError("CPU readout construction imported Torch")
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    with (output/"weights.npz").open("xb") as f:np.savez(f,readout_weight=readout,readout_bias=bias,feature_encoder=encoder)
    body=dict(schema="hcsn.dense-budget-readout.v1",parent_identity=m["identity"],
        parent_manifest_sha256=sha(root/"manifest.json"),parent_preset=m["preset"],
        parent_total_parameters=m["total_parameters"],parent_config=m["config"],
        semantic_tensor_sha256=layout["input_projection.weight"]["sha256"],
        source_sha256=sha(__file__),weight_file="weights.npz",weight_sha256=sha(output/"weights.npz"),
        construction_device="cpu",training_examples=0,optimizer_steps=0,gpu_weight_optimization_steps=0,
        output_names=list(FIELDS)+["orthogonal_history_probe"],feature_fields=list(FIELDS),
        input_dimension=32,source_feature_dimension=9,action_columns=[8,3,4],action_order=["stop","hold","emit"],
        readout_shape=list(readout.shape),readout_float32_scalars=readout.size+bias.size,
        encoder_float32_scalars=encoder.size,probe_basis_frequency=32,
        probe_semantic_overlap_fp64=float(np.max(np.abs(semantic.astype(float).T@probe))),
        exact_arithmetic_semantic_body_contribution=0,
        probe_task_utility_claim=False,foundation_capability_claim=False,
        semantics="First nine outputs reconstruct explicit provider features; last output is only an orthogonal body-state diagnostic.")
    body["identity"]=hashlib.sha256(canonical(body)).hexdigest()
    (output/"manifest.json").write_bytes(canonical(body)+b"\n")
    print(json.dumps({k:body[k] for k in ("identity","parent_preset","parent_total_parameters","readout_float32_scalars","probe_semantic_overlap_fp64")}))
    return body


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","output","source-root"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args();compile_head(args.parent,args.output,args.source_root)
