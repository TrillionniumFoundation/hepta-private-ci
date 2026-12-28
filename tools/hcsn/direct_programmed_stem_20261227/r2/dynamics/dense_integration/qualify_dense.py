"""GPU forward-only integration and body ablation of an authored budget readout."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

from compile_readout import canonical, sha, FIELDS


def qualify(parent, readout, fixture, output, source_root):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    readout=Path(readout);head=json.loads((readout/"manifest.json").read_text())
    identity=head.pop("identity")
    if hashlib.sha256(canonical(head)).hexdigest()!=identity:raise ValueError("readout identity mismatch")
    head["identity"]=identity
    if head["weight_file"]!="weights.npz" or sha(readout/"weights.npz")!=head["weight_sha256"]:
        raise ValueError("readout weight digest mismatch")
    data=json.loads(Path(fixture).read_text())
    if data["feature_fields"]!=list(FIELDS):raise ValueError("fixture/readout contract mismatch")
    q=np.array([[r["feature_vector_q24"] for r in e["records"]] for e in data["episodes"]],dtype=np.int64)
    source=q.astype(np.float64)/data["scale"]
    if source.shape!=(12,8,9) or not np.isfinite(source).all() or np.max(np.abs(source))>8:
        raise ValueError("unexpected frozen fixture shape or range")
    with np.load(readout/"weights.npz",allow_pickle=False) as z:
        if set(z.files)!={"readout_weight","readout_bias","feature_encoder"}:raise ValueError("readout inventory mismatch")
        arrays={k:z[k] for k in z.files}
    if any(v.dtype!=np.dtype("<f4") or not np.isfinite(v).all() for v in arrays.values()):
        raise ValueError("readout arrays must be finite FP32")
    values=(source.astype(np.float32)@arrays["feature_encoder"].T).astype(np.float32)
    source32=source.astype(np.float32)
    source_roundtrip=np.rint(source32.astype(float)*data["scale"]).astype(np.int64)
    assert np.array_equal(source_roundtrip,q),"fixture Q24 coordinates lost during FP32 encoding"
    sys.path.insert(0,str(Path(source_root).resolve()))
    from runtime import DirectStemRuntime
    import torch
    from torch.nn import functional as F
    if not torch.cuda.is_available():raise RuntimeError("GPU forward evaluation requested; GPU unavailable")
    torch.set_num_threads(4);torch.set_grad_enabled(False)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.cuda.reset_peak_memory_stats()
    protocol=dict(schema="hcsn.dense-budget-forward-protocol.v1",fixture_sha256=sha(fixture),
        readout_identity=identity,parent_identity=head["parent_identity"],
        qualifier_sha256=sha(__file__),source_root=str(Path(source_root).resolve()),
        execution_profile="original dense FP32 parent, DirectStemRuntime",device="cuda/ROCm",
        forward_only=True,optimizer_steps=0,gpu_weight_optimization_steps=0,
        timing_repetitions=3,timing_warmup="one full and one lane-only run before timed repetitions",
        tests=data["tests"],hypothesis=data["preregistered_hypothesis"],
        probe="one explicit DCT orthogonal-subspace readout, never used as a task utility")
    (output/"PROTOCOL.json").write_bytes(canonical(protocol)+b"\n")
    runtime=DirectStemRuntime(parent,device="cuda")
    if runtime.identity!=head["parent_identity"] or sha(runtime.root/"manifest.json")!=head["parent_manifest_sha256"]:
        raise ValueError("readout parent identity mismatch")
    model=runtime.model
    weights=torch.from_numpy(arrays["readout_weight"]).to("cuda")
    bias=torch.from_numpy(arrays["readout_bias"]).to("cuda")
    inputs=torch.from_numpy(values).to("cuda")
    calls=Counter();hooks=[]
    for name,module in model.editable_sites().items():
        hooks.append(module.register_forward_hook(lambda module,args,result,n=name:calls.update([n])))
    def cpu(x):return x.detach().cpu().numpy().copy()
    def read(x):return F.linear(x,weights,bias)
    def sync():torch.cuda.synchronize()
    with torch.inference_mode():
        full=model(inputs);full_outputs=read(full["hidden"]);sync()
        for hook in hooks:hook.remove()
        lane_outputs=read(model.input_projection(inputs));sync()
        full_times=[];lane_times=[]
        for _ in range(3):
            sync();t=time.perf_counter();again=model(inputs);current=read(again["hidden"]);sync();full_times.append(time.perf_counter()-t)
            sync();t=time.perf_counter();direct=read(model.input_projection(inputs));sync();lane_times.append(time.perf_counter()-t)
        alternate_state=[(torch.zeros((inputs.shape[0],runtime.config.width),device="cuda"),
                          torch.zeros((inputs.shape[0],runtime.config.width),device="cuda")) for _ in model.blocks]
        alternate=model(inputs,state=alternate_state);alternate_outputs=read(alternate["hidden"])
        state=None;stream=[]
        for t in range(inputs.shape[1]):
            item=model(inputs[:2,t:t+1],state=state);state=item["state"];stream.append(read(item["hidden"]))
        stream_outputs=torch.cat(stream,dim=1);sync()
        full_y,lane_y,alternate_y,stream_y=map(cpu,(full_outputs,lane_outputs,alternate_outputs,stream_outputs))
        hidden_effect=float(torch.max(torch.abs(alternate["hidden"]-full["hidden"])).item())
        sampled_hidden=cpu(full["hidden"][:2])
        final_states={f"sampled_layer_{i}_{name}":cpu(part[:2]) for i,pair in enumerate(full["state"]) for name,part in zip(("b","ready"),pair)}
    scale=data["scale"];columns=data["action_columns"];order=data["action_order"]
    baseline_actions=np.argmax(q[...,columns],axis=-1)
    full_actions=np.argmax(np.rint(full_y[...,columns].astype(float)*scale).astype(np.int64),axis=-1)
    lane_actions=np.argmax(np.rint(lane_y[...,columns].astype(float)*scale).astype(np.int64),axis=-1)
    mismatches=[]
    for i,e in enumerate(data["episodes"]):
        for t,r in enumerate(e["records"]):
            assert order[int(baseline_actions[i,t])]==r["selected_action_q24"]
            if full_actions[i,t]!=baseline_actions[i,t] or lane_actions[i,t]!=baseline_actions[i,t]:
                mismatches.append(dict(episode=i,step=t,expected=order[int(baseline_actions[i,t])],
                    full=order[int(full_actions[i,t])],lane_only=order[int(lane_actions[i,t])],
                    ambiguous=r["q24_action_ambiguous"],full_scores=full_y[i,t,columns].tolist(),
                    lane_scores=lane_y[i,t,columns].tolist(),source_scores=source[i,t,columns].tolist()))
    maximum=lambda x:float(np.max(np.abs(x)))
    errors=dict(full_vs_source=maximum(full_y[...,:9]-source),lane_vs_source=maximum(lane_y[...,:9]-source),
        exact_feature_copy=0.,full_vs_lane=maximum(full_y[...,:9]-lane_y[...,:9]),
        altered_body_state_semantic=maximum(alternate_y[...,:9]-full_y[...,:9]),
        stream_semantic=maximum(stream_y[...,:9]-full_y[:2,:,:9]),
        full_probe_max_abs=maximum(full_y[...,9]),lane_probe_max_abs=maximum(lane_y[...,9]),
        body_state_probe_effect=maximum(alternate_y[...,9]-full_y[...,9]),
        stream_probe=maximum(stream_y[...,9]-full_y[:2,:,9]))
    checks=dict(all_original_dense_sites_executed=set(calls)==set(model.editable_sites()) and all(v==1 for v in calls.values()),
        semantic_accuracy=errors["full_vs_source"]<=data["tests"]["semantic_atol"],
        lane_ablation_matches=errors["full_vs_lane"]<=data["tests"]["body_ablation_atol"],
        streaming_matches=errors["stream_semantic"]<=data["tests"]["stream_atol"] and errors["stream_probe"]<=data["tests"]["stream_atol"],
        body_state_affects_probe=errors["body_state_probe_effect"]>1e-6,
        parent_manifest_unchanged=sha(runtime.root/"manifest.json")==head["parent_manifest_sha256"],
        all_model_parameters_frozen=all(not p.requires_grad for p in model.parameters()))
    with (output/"FORWARD_ARRAYS.npz").open("xb") as f:
        np.savez(f,features_q24=q,inputs_fp32=values,full_outputs=full_y,lane_outputs=lane_y,
            alternate_state_outputs=alternate_y,stream_outputs=stream_y,sampled_full_hidden=sampled_hidden,
            full_actions=full_actions,lane_actions=lane_actions,reference_actions=baseline_actions,**final_states)
    result=dict(schema="hcsn.dense-budget-forward-result.v1",passed=all(checks.values()),
        parent_preset=head["parent_preset"],parent_identity=runtime.identity,readout_identity=identity,
        fixture_sha256=sha(fixture),readout_weight_sha256=head["weight_sha256"],
        forward_array_sha256=sha(output/"FORWARD_ARRAYS.npz"),protocol=protocol,
        original_dense_parameters=sum(p.numel() for p in model.parameters()),
        extra_readout_float32_scalars=head["readout_float32_scalars"],
        original_tensor_hashes_verified=len(runtime.manifest["tensors"]),
        dense_module_calls=dict(calls),cases=data["cases"],errors=errors,checks=checks,
        retained_array_scope="All 96 readouts and actions; hidden tensors and final recurrent states retained for the first two episodes.",
        full_decision_mismatches=int(np.count_nonzero(full_actions!=baseline_actions)),
        lane_decision_mismatches=int(np.count_nonzero(lane_actions!=baseline_actions)),decision_mismatches=mismatches,
        hidden_state_effect=hidden_effect,full_forward_seconds=full_times,lane_only_seconds=lane_times,
        median_full_forward_seconds=float(np.median(full_times)),median_lane_only_seconds=float(np.median(lane_times)),
        timings_scope="Three warmed forward-only measurements on the same GPU; local observation, not a cross-machine benchmark.",
        peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),torch=torch.__version__,hip=torch.version.hip,
        gpu=torch.cuda.get_device_name(),gpu_memory_total=torch.cuda.get_device_properties(0).total_memory,
        optimizer_steps=0,gpu_weight_optimization_steps=0,parent_artifact_write_operations=0,
        body_contributes_to_task_semantics_in_exact_arithmetic=False,
        body_contributes_to_diagnostic_probe=True,probe_used_for_decision=False,
        task_utility_gain_proved=False,foundation_capability_proved=False,scaling_gain_proved=False,
        outcome="Fixed semantic lane carries actual provider results; nonlinear body only contributes to the explicitly separate history probe.",
        elapsed_seconds=time.monotonic()-started)
    (output/"QUALIFICATION.json").write_bytes(canonical(result)+b"\n")
    print(json.dumps({k:result[k] for k in ("passed","parent_preset","original_dense_parameters","cases","errors",
        "full_decision_mismatches","lane_decision_mismatches","median_full_forward_seconds","median_lane_only_seconds","peak_gpu_allocated_bytes")}))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","readout","fixture","output","source-root"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args();qualify(args.parent,args.readout,args.fixture,args.output,args.source_root)
