#!/usr/bin/env python3
"""Posthoc cache-only comparison; no Actor, optimizer, random or new graph creation."""
import gzip
import hashlib
import json
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import numpy as np

ROOT=Path("/tmp/wsp77_joint_curvature_v1")
REFERENCE_ROOT=Path("/workspace/scratch/77ebb15844ef/joint196_repair/factorial_safeset_v1/closest_highest")
OUT=ROOT/"posthoc_reference"

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def read_raw(path, capture):
    b=path.read_bytes()
    capture.append({"path":str(path),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()})
    return b

def npz(b):
    with np.load(BytesIO(b),allow_pickle=False) as n:return {k:n[k].copy() for k in n.files}

def load_json(b):
    return json.loads(b)

def load_gz(b):
    return json.loads(gzip.decompress(b))

def bf(p,r):
    return r*(1-p)**2+(1-r)*p*p

def brier_interval_from_score(score,r):
    # Original q5 = fl(2*p - 1), p in [0,1].  Multiplication by 2 is exact.
    # One correctly rounded subtraction has absolute error <= 2^-53 on [-1,1].
    # Thus exact (q5+1)/2 encloses the original p within 2^-54.
    c=(F.from_float(float(score))+1)/2
    radius=F(1,1<<54)
    lo=max(F(0),c-radius);hi=min(F(1),c+radius)
    assert 0<=lo<=hi<=1
    low=r*(1-r) if lo<=r<=hi else min(bf(lo,r),bf(hi,r))
    high=max(bf(lo,r),bf(hi,r))
    return low,high

def main():
    OUT.mkdir(exist_ok=False)
    capture=[]
    result=load_json(read_raw(ROOT/"output/RESULT.json",capture))
    old_result=load_json(read_raw(REFERENCE_ROOT/"RESULT.json",capture))
    if old_result["candidate_sha256"]!="b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870":
        raise ValueError("wrong frozen reference")
    rows=[]
    private=[]
    totals={}
    for item in result["world_summaries"]:
        wi,phase,index=item["world"],item["phase"],item["index"]
        old_prefix="%s_%02d"%(phase,index)
        new_prefix="%02d_%s_%02d"%(wi,phase,index)
        fn=REFERENCE_ROOT/(old_prefix+"_full_replay.npz")
        fv=REFERENCE_ROOT/(old_prefix+"_exact_values.json.gz")
        ref_np_raw=read_raw(fn,capture)
        ref_v_raw=read_raw(fv,capture)
        rn=npz(ref_np_raw);rv=load_gz(ref_v_raw)
        # Preserve exact reference source bytes as new posthoc inputs.
        (OUT/fn.name).write_bytes(ref_np_raw)
        (OUT/fv.name).write_bytes(ref_v_raw)
        cn=npz(read_raw(ROOT/"output/replay"/(new_prefix+"_forward.npz"),capture))
        cv=load_gz(read_raw(ROOT/"output/replay"/(new_prefix+"_values.json.gz"),capture))
        world=load_gz(read_raw(ROOT/"inputs/private/worlds"/(old_prefix+"_inputs.json.gz"),capture))
        n=len(world["states"]);assert rn["candidate_q"].shape==cn["q"].shape==(n,6)
        masks=np.asarray(world["masks"],dtype=bool)
        assert np.array_equal(np.where(masks,rn["candidate_q"],-np.inf).argmax(1),rn["candidate_actions"])
        assert np.array_equal(np.where(masks,cn["q"],-np.inf).argmax(1),cn["actions"])
        assert np.array_equal(cn["q"][:,5],2*cn["belief"]-1)
        actual_changes=int(np.sum(rn["candidate_actions"]!=cn["actions"]))
        row={"phase":phase,"index":index,"states":n,
             "actions_changed_from_reference":actual_changes,"laws":{}}
        priv={"phase":phase,"index":index,"laws":{}}
        for law in ("independent","learned"):
            newV=list(map(F,cv[law]["candidate"]))
            refV=list(map(F,rv[law]["candidate_values"]))
            assert list(map(F,cv[law]["parent"]))==list(map(F,rv[law]["parent_values"]))
            delta=[a-b for a,b in zip(newV,refV)]
            posterior=world["raw_laws"][law]["posterior"]
            new_brier=F(0);old_lo=F(0);old_hi=F(0)
            for i in range(n):
                p=F.from_float(float(cn["belief"][i]))
                r=F.from_float(float(posterior[i]))
                assert 0<=p<=1 and 0<=r<=1
                l,u=brier_interval_from_score(rn["candidate_q"][i,5],r)
                new_brier+=bf(p,r);old_lo+=l;old_hi+=u
            root=int(world["root"])
            summary={"root_delta_new_minus_reference_exact":str(delta[root]),
                "root_delta_new_minus_reference":float(delta[root]),
                "states_worse_than_reference":sum(x<0 for x in delta),
                "states_equal_reference":sum(x==0 for x in delta),
                "states_better_than_reference":sum(x>0 for x in delta),
                "minimum_state_difference_exact":str(min(delta)),
                "maximum_state_difference_exact":str(max(delta)),
                "new_expected_brier":float(new_brier/n),
                "reference_expected_brier_lower_exact":str(old_lo/n),
                "reference_expected_brier_upper_exact":str(old_hi/n),
                "new_expected_brier_exact":str(new_brier/n),
                "brier_difference_lower_exact":str((new_brier-old_hi)/n),
                "brier_difference_upper_exact":str((new_brier-old_lo)/n)}
            row["laws"][law]=summary
            priv["laws"][law]={"new_minus_reference_values":[str(v) for v in delta],
                "worse_state_indices":[i for i,d in enumerate(delta) if d<0],
                "better_state_indices":[i for i,d in enumerate(delta) if d>0]}
            for domain in (phase,"all_design"):
                key=(domain,law)
                t=totals.setdefault(key,{"worlds":0,"states":0,"root":[F(0),0,0,0],
                    "new_brier_sum":F(0),"ref_brier_lo_sum":F(0),"ref_brier_hi_sum":F(0),
                    "new_brier_world_sum":F(0),"ref_brier_world_lo_sum":F(0),"ref_brier_world_hi_sum":F(0),
                    "state_worse":0,"state_better":0,"state_equal":0})
                t["worlds"]+=1;t["states"]+=n;t["root"][0]+=delta[root]
                t["root"][1]+=delta[root]<0;t["root"][2]+=delta[root]>0;t["root"][3]+=delta[root]==0
                t["new_brier_sum"]+=new_brier;t["ref_brier_lo_sum"]+=old_lo;t["ref_brier_hi_sum"]+=old_hi
                t["new_brier_world_sum"]+=new_brier/n;t["ref_brier_world_lo_sum"]+=old_lo/n;t["ref_brier_world_hi_sum"]+=old_hi/n
                t["state_worse"]+=sum(d<0 for d in delta);t["state_better"]+=sum(d>0 for d in delta);t["state_equal"]+=sum(d==0 for d in delta)
        rows.append(row);private.append(priv)
    agg={}
    for (domain,law),t in totals.items():
        N=t["states"];W=t["worlds"]
        agg.setdefault(domain,{})[law]={
            "worlds":W,"states":N,"root_difference_mean_exact":str(t["root"][0]/W),
            "root_difference_mean":float(t["root"][0]/W),
            "root_worse_worlds":t["root"][1],"root_better_worlds":t["root"][2],"root_equal_worlds":t["root"][3],
            "states_worse":t["state_worse"],"states_better":t["state_better"],"states_equal":t["state_equal"],
            "state_weighted_expected_brier_new":float(t["new_brier_sum"]/N),
            "state_weighted_expected_brier_reference_mid":float((t["ref_brier_lo_sum"]+t["ref_brier_hi_sum"])/(2*N)),
            "state_weighted_brier_difference_lower_exact":str((t["new_brier_sum"]-t["ref_brier_hi_sum"])/N),
            "state_weighted_brier_difference_upper_exact":str((t["new_brier_sum"]-t["ref_brier_lo_sum"])/N),
            "equal_world_expected_brier_new":float(t["new_brier_world_sum"]/W),
            "equal_world_expected_brier_reference_mid":float((t["ref_brier_world_lo_sum"]+t["ref_brier_world_hi_sum"])/(2*W)),
            "equal_world_brier_difference_lower_exact":str((t["new_brier_world_sum"]-t["ref_brier_world_hi_sum"])/W),
            "equal_world_brier_difference_upper_exact":str((t["new_brier_world_sum"]-t["ref_brier_world_lo_sum"])/W)}
    summary={"schema":"hepta-joint-v1-reference-cache-only-posthoc-v1",
             "new_actor_calls":0,"new_optimizer_calls":0,"new_worlds":0,"new_seeds":0,"test_worlds_read":0,
             "basis":"all 33 existing design worlds; descriptive, no independent generalization",
             "brier":"expected Bernoulli Brier using stored law posterior; unweighted states and equal-world means separately",
             "reference_belief":"original cache retained only q5; use rigorously enclosed p=(q5+1)/2 +- 2^-54, not a fabricated exact original belief",
             "aggregate":agg,"worlds":rows,
             "degraded_root_details":[r for r in rows if any(F(v["root_delta_new_minus_reference_exact"])<0 for v in r["laws"].values())]}
    (OUT/"REFERENCE_COMPARISON.json").write_bytes(canonical(summary)+b"\n")
    (OUT/"PRIVATE_STATE_DIFFERENCES.json.gz").write_bytes(gzip.compress(canonical(private),mtime=0))
    (OUT/"POSTHOC_INPUT_MANIFEST.json").write_bytes(canonical({"files":capture})+b"\n")
    print(json.dumps({"aggregate":agg,"degraded_roots":[{"phase":r["phase"],"index":r["index"],
        "laws":{k:v["root_delta_new_minus_reference"] for k,v in r["laws"].items()}} for r in summary["degraded_root_details"]]},sort_keys=True,indent=2))

if __name__=="__main__":
    main()
