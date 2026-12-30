"""Identity-bound single shared-head margin study and original native replay."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import platform
import time
import numpy as np
import scipy
import margin_head_core as core
import one_row_construct as binding

SCHEMA="hepta.pft.discrete_margin_head.protocol.v1"
def identities(args,load=True):
    protocol,manifest,data=binding.identities(args,load=load)
    sm=json.loads(args.source_manifest.read_text())
    listed={(args.source_root/item["path"]).resolve() for item in sm["files"]}
    if Path(__file__).resolve() not in listed or Path(core.__file__).resolve() not in listed:
        raise ValueError("executing margin sources are not sealed")
    if protocol["schema"]!=SCHEMA:raise ValueError("wrong margin protocol")
    numerical=protocol["numerical_problem"]
    solve=numerical["solve_margin"];accept=numerical["accept_margin"]
    if (Fraction(solve["numerator"],solve["denominator"])!=core.fraction(core.SOLVE_MARGIN)
        or Fraction(accept["numerator"],accept["denominator"])!=core.fraction(core.ACCEPT_MARGIN)
        or numerical["maxiter"]!=2000 or numerical["ftol"]!=1e-14
        or numerical["solver_invocations"]!=1 or numerical["final_multiplier_or_update_clipping"]
        or protocol["constraint_count"]!=36):raise ValueError("frozen numerical controls changed")
    return protocol,manifest,data

def summary_logits(logits,slots):
    a=np.asarray(logits,dtype=np.float64)
    if not np.isfinite(a).all():return None
    shifted=a-a.max(axis=1,keepdims=True)
    logp=shifted-np.log(np.exp(shifted).sum(axis=1,keepdims=True))
    return {"argmax_slots":a.argmax(axis=1).tolist(),
            "correct_groups":int(np.sum(a.argmax(axis=1)==slots)),"group_count":len(slots),
            "target_probabilities":np.exp(logp[np.arange(len(slots)),slots]).tolist(),
            "mean_target_nll":float(-logp[np.arange(len(slots)),slots].mean())}

def construct(args,protocol,data,started):
    args.out.mkdir(parents=True,exist_ok=True)
    names=["HEAD_MARGIN_CONSTRUCTION_RESULTS.json","HEAD_MARGIN_CANDIDATE.private.npz",
           "HEAD_MARGIN_EXACT_WITNESS.private.json","HEAD_MARGIN_CONSTRUCTION_SEAL.json"]
    if any((args.out/name).exists() for name in names):raise ValueError("preserve existing construction outputs")
    arrays,witness={},{}
    result={"schema":"hepta.head_margin.construction.v1","complete":False,
            "input_sha256":protocol["input_sha256"],"protocol_sha256":args.protocol_sha256,
            "source_manifest_sha256":args.source_manifest_sha256,"candidate_id":"shared_head_margin_f32",
            "radius_constraint":None,"accept_margin":core.ACCEPT_MARGIN,"solve_margin":core.SOLVE_MARGIN}
    try:
        arrays,diagnostics=core.construct_head(data["captured_h3"],data["target_slots"],data["base_w3"],data["a3"],data["b3"])
        exact,witness=core.exact_stored_check(data["captured_h3"],data["target_slots"],data["base_w3"],data["a3"],data["b3"],arrays["a3_f32"])
        arrays["a3_row_f32"]=arrays["a3_f32"][0].copy()
        arrays["original_a3_f32"]=data["a3"].astype(np.float32)
        fixed={key:binding.array_sha(data[key].astype(np.float32)) for key in
               ("base_w3","base_b3","a3","b3","captured_h3","captured_logits")}
        result.update(status="constructed",solver=diagnostics,exact_stored=exact,
                      candidate_a3_sha256=binding.array_sha(arrays["a3_f32"]),
                      candidate_a3_shape=list(arrays["a3_f32"].shape),storage_dtype="float32",
                      original_f32_fields=fixed,constraint_count=len(arrays["alpha"]))
    except Exception as error:
        result.update(status="construction_failed",error={"type":type(error).__name__,"message":str(error)})
        if isinstance(error,core.ConstructionFailure):
            arrays=error.arrays;result["solver"]=error.diagnostics
    witness.update(input_sha256=protocol["input_sha256"],protocol_sha256=args.protocol_sha256,
                   source_manifest_sha256=args.source_manifest_sha256)
    np.savez_compressed(args.out/names[1],**arrays);(args.out/names[1]).chmod(0o600)
    binding.save(args.out/names[2],witness);(args.out/names[2]).chmod(0o600)
    identities(args,load=False)
    result.update(complete=True,candidate_archive_sha256=binding.sha(args.out/names[1]),
                  exact_witness_sha256=binding.sha(args.out/names[2]),
                  python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                  production_writes=0,model_forwards=0,winner_selected=False,
                  input_and_sources_unchanged=True,cost=binding.cost(started))
    binding.save(args.out/names[0],result)
    seal={"schema":"hepta.head_margin.seal.v1","input_sha256":protocol["input_sha256"],
          "protocol_sha256":args.protocol_sha256,"source_manifest_sha256":args.source_manifest_sha256,
          "files":[{"path":name,"bytes":(args.out/name).stat().st_size,"sha256":binding.sha(args.out/name)} for name in names[:3]]}
    binding.save(args.out/names[3],seal)
    print(json.dumps({"status":result["status"],"seal_sha256":binding.sha(args.out/names[3]),"cost":result["cost"]}))

def native(args,protocol,data,started):
    import torch
    from torch.nn import functional as f
    if str(torch.__version__)!="2.13.0+cpu" or torch.version.cuda is not None or torch.version.hip is not None:
        raise ValueError("original Torch CPU profile required")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads()!=1:torch.set_num_interop_threads(1)
    if binding.sha(args.construction_seal)!=args.construction_seal_sha256:raise ValueError("construction seal mismatch")
    seal=json.loads(args.construction_seal.read_text())
    for key,value in [("input_sha256",protocol["input_sha256"]),("protocol_sha256",args.protocol_sha256),
                      ("source_manifest_sha256",args.source_manifest_sha256)]:
        if seal[key]!=value:raise ValueError("construction seal binding mismatch")
    root=args.construction_seal.parent
    expected={"HEAD_MARGIN_CONSTRUCTION_RESULTS.json","HEAD_MARGIN_CANDIDATE.private.npz","HEAD_MARGIN_EXACT_WITNESS.private.json"}
    if {x["path"] for x in seal["files"]}!=expected:raise ValueError("sealed output coverage mismatch")
    for item in seal["files"]:
        p=root/item["path"]
        if p.stat().st_size!=item["bytes"] or binding.sha(p)!=item["sha256"]:raise ValueError("construction outputs changed")
    fit=json.loads((root/"HEAD_MARGIN_CONSTRUCTION_RESULTS.json").read_text())
    with np.load(root/"HEAD_MARGIN_CANDIDATE.private.npz",allow_pickle=False) as archive:
        candidate={key:archive[key].copy() for key in archive.files}
    args.out.mkdir(parents=True,exist_ok=True)
    output=args.out/"HEAD_MARGIN_NATIVE_RESULTS.json";private=args.out/"HEAD_MARGIN_NATIVE_ARRAYS.private.npz"
    witness_path=args.out/"HEAD_MARGIN_NATIVE_WITNESS.private.json"
    if any(p.exists() for p in (output,private,witness_path)):raise ValueError("preserve existing native outputs")
    tensor=lambda x:torch.from_numpy(np.array(x,dtype=np.float32,copy=True,order="C"))
    fixed={k:tensor(data[k]) for k in ("base_ln_weight","base_ln_bias","base_w1","base_b1","a1","b1","base_w3","base_b3","a3","b3")}
    before={k:binding.array_sha(value.numpy()) for k,value in fixed.items()}
    def replay(a3=None):
        use_a=fixed["a3"] if a3 is None else tensor(a3)
        values={k:[] for k in ("h1","z","h3","logits")}
        with torch.no_grad():
            for m in data["marker_m"]:
                h1=f.layer_norm(tensor(m[None]),(768,),fixed["base_ln_weight"],fixed["base_ln_bias"],1e-5)
                z=f.linear(h1,fixed["base_w1"],fixed["base_b1"]).index_add(
                    -1,torch.arange(4),f.linear(f.linear(h1,fixed["a1"]),fixed["b1"]))
                h3=f.gelu(z,approximate="none")
                logits=f.linear(h3,fixed["base_w3"][None],fixed["base_b3"]).index_add(
                    -1,torch.tensor([0]),f.linear(f.linear(h3,use_a),fixed["b3"])).squeeze(-1)
                for key,value in (("h1",h1),("z",z),("h3",h3),("logits",logits)):
                    values[key].append(value[0].numpy().copy())
        return {k:np.stack(v) for k,v in values.items()},binding.array_sha(use_a.numpy())
    baseline,_=replay()
    checks={}
    for key,source in (("h1","h1"),("z","native_z"),("h3","captured_h3"),("logits","captured_logits")):
        target=data[source].astype(np.float32)
        checks[key]={"bitwise_equal":bool(np.array_equal(baseline[key].view(np.uint32),target.view(np.uint32))),
                     "finite":bool(np.isfinite(baseline[key]).all()),
                     "actual_sha256":binding.array_sha(baseline[key]),"target_sha256":binding.array_sha(target)}
    record={"candidate_id":"shared_head_margin_f32","status":"not_exported"}
    arrays={"baseline_logits":baseline["logits"]};witness={};candidate_replays=0
    if fit.get("status")=="constructed":
        try:
            row=candidate["a3_f32"]
            if row.shape!=(1,768) or row.dtype!=np.float32 or binding.array_sha(row)!=fit["candidate_a3_sha256"]:
                raise ValueError("sealed candidate A3 shape/dtype/hash mismatch")
            candidate_replays+=1
            actual,used_a_sha=replay(row)
            finite=all(np.isfinite(a).all() for a in actual.values())
            preserved=all(binding.array_sha(actual[k])==binding.array_sha(baseline[k]) for k in ("h1","z","h3"))
            arrays["candidate_logits"]=actual["logits"]
            record.update(status="replayed" if finite else "native_nonfinite",native_finite=finite,
                          candidate_a3_sha256=used_a_sha,candidate_equals_sealed_a3=used_a_sha==fit["candidate_a3_sha256"],
                          body_h1_z_h3_bitwise_unchanged=preserved,
                          native_logits_sha256=binding.array_sha(actual["logits"]))
            if finite:
                _,_,order=core.constraints(data["captured_h3"],data["target_slots"])
                margins=[core.fraction(actual["logits"][g,t])-core.fraction(actual["logits"][g,k]) for g,t,k in order]
                witness={"constraint_order":order,"native_margins":[core.fraction_record(v) for v in margins],
                         "accept_margin":core.fraction_record(core.fraction(core.ACCEPT_MARGIN))}
                record.update(metrics=summary_logits(actual["logits"],data["target_slots"]),
                              native_minimum_margin_float=float(min(margins)),native_margin_count=len(margins),
                              all_exact_native_margins_ge_accept=all(v>=core.fraction(core.ACCEPT_MARGIN) for v in margins),
                              all_native_targets_unique_argmax=all(v>0 for v in margins))
        except Exception as error:
            record.update(status="native_failed",error={"type":type(error).__name__,"message":str(error)})
    constants_unchanged=all(binding.array_sha(value.numpy())==before[k] for k,value in fixed.items())
    baseline_ok=all(x["bitwise_equal"] and x["finite"] for x in checks.values())
    identities(args,load=False)
    for item in seal["files"]:
        if binding.sha(root/item["path"])!=item["sha256"]:raise ValueError("sealed output changed during native replay")
    if torch.cuda.is_initialized():raise ValueError("CPU profile invariant changed")
    witness.update(input_sha256=protocol["input_sha256"],construction_seal_sha256=args.construction_seal_sha256)
    np.savez_compressed(private,**arrays);private.chmod(0o600)
    binding.save(witness_path,witness);witness_path.chmod(0o600)
    passed=bool(baseline_ok and constants_unchanged and record.get("status")=="replayed"
                and record.get("native_finite") and record.get("candidate_equals_sealed_a3")
                and record.get("body_h1_z_h3_bitwise_unchanged")
                and record.get("native_margin_count")==36 and record.get("all_exact_native_margins_ge_accept")
                and fit.get("exact_stored",{}).get("exact_margin_count")==36
                and fit.get("exact_stored",{}).get("all_exact_margins_ge_accept"))
    result={"schema":"hepta.head_margin.native.v1","complete":True,
            "input_sha256":protocol["input_sha256"],"protocol_sha256":args.protocol_sha256,
            "source_manifest_sha256":args.source_manifest_sha256,
            "construction_seal_sha256":args.construction_seal_sha256,
            "baseline":checks,"baseline_all_bitwise_equal":baseline_ok,
            "baseline_metrics":summary_logits(baseline["logits"],data["target_slots"]),
            "record":record,"all_other_fields_unchanged":constants_unchanged,
            "all_declared_acceptance_gates_passed":passed,"optimality_proved":False,
            "native_arrays_sha256":binding.sha(private),"native_exact_witness_sha256":binding.sha(witness_path),
            "per_group_shape":[1,7,768],"groups_concatenated":False,"torch":str(torch.__version__),
            "dtype":"torch.float32","encoder_forwards":0,"production_writes":0,"winner_selected":False,
            "native_baseline_replays":1,"native_candidate_replays":candidate_replays,
            "input_and_sources_unchanged":True,"cost_includes_lazy_torch_import":True,"cost":binding.cost(started)}
    binding.save(output,result)
    print(json.dumps({"result_sha256":binding.sha(output),"status":record["status"],
                      "all_declared_acceptance_gates_passed":passed,"cost":result["cost"]}))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",choices=["construct","native"],required=True)
    for name in ("inputs","input-manifest","protocol","source-manifest","source-root","out"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("protocol-sha256","source-manifest-sha256"):p.add_argument("--"+name,required=True)
    p.add_argument("--construction-seal",type=Path);p.add_argument("--construction-seal-sha256")
    args=p.parse_args();started=time.perf_counter()
    if any(os.environ.get(k)!="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")):
        raise ValueError("fixed single-thread environment required")
    protocol,_,data=identities(args)
    if args.stage=="construct":construct(args,protocol,data,started)
    else:native(args,protocol,data,started)
if __name__=="__main__":main()





