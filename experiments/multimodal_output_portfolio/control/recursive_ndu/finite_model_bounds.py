#!/usr/bin/env python3
"""Finite real-model bounds; numeric values are not outward-rounded certificates."""
import argparse, hashlib, itertools, json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "neural" / "v2"))
from checkpoint_numpy import load_checkpoint
BASE_SHA="9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
MANIFEST_SHA="520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def softplus(v):
    v=np.asarray(v,dtype="float64")
    return np.maximum(v,0)+np.log1p(np.exp(-np.abs(v)))
def paths(initial,costs,budget,cap=None):
    if (type(initial) is not int or type(budget) is not int or initial<0 or budget<initial
        or len(costs)!=4 or any(type(c) is not int or c<=0 for c in costs)):
        raise ValueError("positive integer action prices and feasible initial cost required")
    horizon=(budget-initial)//min(costs)
    if cap is not None:
        if type(cap) is not int or cap<0: raise ValueError("nonnegative integer cap required")
        horizon=min(horizon,cap)
    if horizon>8: raise ValueError("enumeration horizon exceeds bounded reference profile")
    out,frontier=[()], [()]
    for _ in range(horizon):
        after=[]
        for p in frontier:
            spent=initial+sum(costs[a] for a in p)
            after.extend(p+(a,) for a,c in enumerate(costs) if spent+c<=budget)
        out.extend(after); frontier=after
    counts=[sum(len(p)==d for p in out) for d in range(horizon+1)]
    return dict(initial=initial,costs=costs,budget=budget,explicit_horizon_cap=cap,
        positive_cost_horizon=(budget-initial)//min(costs),
        feasible_path_counts_by_depth=counts,feasible_paths=len(out),
        binary_noise_history_nodes=sum(n*2**d for d,n in enumerate(counts)),
        max_single_path_dense_macs=max(initial+sum(costs[a] for a in p) for p in out),
        eager_tree_dense_macs=initial+sum(costs[p[-1]] for p in out if p),paths=out)
def bounds(s,mode,horizon,noise):
    if mode not in ("hepta","ordinary") or type(horizon) is not int or not 0<=horizon<=8:
        raise ValueError("mode/horizon outside profile")
    if not math.isfinite(noise) or noise<0: raise ValueError("nonnegative finite noise required")
    if any(not np.isfinite(v).all() for v in s.values()): raise ValueError("nonfinite weights")
    w=len(s["core.bias"])
    rho,gamma=softplus(s["core.recovery"]),softplus(s["core.regeneration"])
    alpha,decay=softplus(s["core.adaptation"]),softplus(s["core.decay"])
    sigma=softplus(s["core.diffusion"])+1e-4
    bias=np.abs(s["core.bias"].astype("float64"))
    z0=1+np.abs(s["core.out.weight"].astype("float64")).sum(1)
    ln=np.abs(s["core.norm.weight"].astype("float64"))*math.sqrt(w-1)+np.abs(s["core.norm.bias"].astype("float64"))
    a,v=np.zeros(w),np.zeros(w); rows=[]
    for n in range(1,horizon+2):
        v=(1+.5*rho)*v+.5*(bias+1+gamma+a)
        if mode=="hepta": v+=sigma*math.sqrt(.5)*math.sqrt(2/math.pi)
        a=np.exp(-.5*decay)*a+alpha
        rows.append(dict(core_calls=n,refinement_steps=n-1,voltage_abs_bound=v.tolist(),
            adaptation_upper_bound=a.tolist(),latent_abs_bound=(z0+(n-1)*(1+noise)).tolist()))
    heads=[]
    for m in range(4):
        matrix=s[f"heads.{m}.2.weight"].astype("float64")
        offset=s[f"heads.{m}.2.bias"].astype("float64")
        heads.append((np.abs(matrix).sum(1)+np.abs(offset)).tolist())
    return dict(mode=mode,width=w,horizon=horizon,noise_coordinate_abs_bound=noise,
        c_absolute_bound=1.,event_interval=[0.,1.],initial_z_abs_bound=z0.tolist(),
        layernorm_signal_abs_bound=ln.tolist(),state_bounds_by_core_calls=rows,
        decoder_preactivation_abs_bounds=heads,
        adaptation_infinite_horizon_bound=(alpha/(-np.expm1(-.5*decay))).tolist(),
        joint_utility_interval=[0.,1.],raw_input_bounded_assumption=False,
        belief_markov_sufficiency_proved=False,outward_rounding_certificate=False)

def main(args):
    root=Path(args.base_results)
    if sha(root/"artifact-manifest.json")!=MANIFEST_SHA or sha(args.base_source)!=BASE_SHA:
        raise ValueError("frozen source/manifest mismatch")
    members={r["path"]:r for r in json.loads((root/"artifact-manifest.json").read_text())["files"]}
    result=dict(schema="hepta-finite-model-bound-v1",complete=False,source_sha256=sha(__file__),
        base_source_sha256=BASE_SHA,base_manifest_sha256=MANIFEST_SHA,models=[],path_inventory=[])
    for seed,mode in itertools.product((11,23,37),("hepta","ordinary")):
        name=f"checkpoint_{seed}_{mode}.pt"; path=root/name
        if sha(path)!=members[name]["sha256"] or path.stat().st_size!=members[name]["bytes"]:
            raise ValueError("checkpoint mismatch")
        cp=load_checkpoint(path)
        if cp["mode"]!=mode or cp["width"]!=12: raise ValueError("geometry mismatch")
        record=bounds(cp["generator"],mode,6,.2)
        record.update(seed=seed,checkpoint=members[name]); result["models"].append(record)
    for kind,costs in (("eager",[3504,3504,3600,5328]),("deferred_emit",[2448]*4)):
        for budget in (13872,17376,25184):
            for cap in (2,None):
                row=paths(10368,costs,budget,cap)
                if kind=="deferred_emit":
                    row["all_prefix_validation_dense_macs"]=4224+(row["feasible_paths"]-1)*2448+row["feasible_paths"]*6144
                    row.pop("eager_tree_dense_macs")
                row["paths_sha256"]=hashlib.sha256(json.dumps(row.pop("paths"),separators=(",",":")).encode()).hexdigest()
                row["paths_encoding"]="compact JSON arrays, ordered by depth and then lexicographic action tuple"
                row["execution_contract"]=kind; result["path_inventory"].append(row)
    result["complete"]=True
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(complete=True,models=len(result["models"]),inventories=len(result["path_inventory"]),
        output_sha256=sha(args.output),output_bytes=Path(args.output).stat().st_size,
        counts=[{k:r[k] for k in ("execution_contract","budget","explicit_horizon_cap",
            "feasible_paths","binary_noise_history_nodes","feasible_path_counts_by_depth")}
            for r in result["path_inventory"]])))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("base-results","base-source","output"): parser.add_argument("--"+name,required=True)
    main(parser.parse_args())

