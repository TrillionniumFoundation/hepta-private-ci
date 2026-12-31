"""Verify a sealed run. No imports from the upstream implementation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from renewal_data import read_manifest,read_proof,matrix,tables,grid,Q,S,K,F,RUN,check,emit
from renewal_defects import verify_defects,blocks
from renewal_chain import verify_one


def panel(meta,proof,hash_z):
    a,r,eps,eta,trans_width = matrix(meta,proof)
    length = meta["L"]
    tail_range,ref_width = tables(length,proof)
    signed,terms = verify_defects(proof,a,r,eps,eta)
    grouped = {k:blocks(a,signed,k) for k in (1,2,4)}
    rows = []
    for tag in range(2):
        out,tail_range = verify_one(meta,proof,a,r,terms,tail_range,grouped,tag)
        rows.append(out)
    check(meta["passed"]==all(x["original_passed"] for x in rows))
    return dict(key=meta["key"],mu=meta["mu"],L=length,nodes=len(r),
                q48_bytes=meta["bytes"],q48_sha=meta["field"],raw_proof_sha=meta["proof"],
                compressed_sha=hash_z,original_passed=meta["passed"],runs=rows,
                admissible_tail_integer=tail_range,max_reference_width=ref_width,
                max_transition_width=trans_width,storage_l1_160=eps,storage_reward_160=eta,
                defect_entries=len(r)*len(proof["defect"]))


def paired(coarse,fine,intervals):
    # Both grids contain the same four atoms. At shared times their references
    # and the four aligned refractory ages must be exactly the same integers.
    x,y = grid(4),grid(8)
    pairs = [(x.index(z),y.index(z)) for z in set(x)&set(y)]
    check(len(pairs)==4)
    pairs.extend((len(x)+j,len(y)+2*j) for j in range(4))
    count = 0
    for step,old in enumerate(coarse["reference"]):
        new = fine["reference"][2*step]
        for i,j in pairs:
            check(old[i]==new[j],"shared node or age")
            count += 1
    low = max(val[0] for val in intervals)
    high = min(val[1] for val in intervals)
    check(low<=high,"shared tail")
    return dict(identical_pairs=count,compatible_tail=[low,high])


def process():
    parent = read_manifest()
    groups = []
    shared = []
    failures = []
    for meta in parent["cases"]:
        proof,h = read_proof(meta)
        row = panel(meta,proof,h)
        groups.append(row)
        if meta["L"]==4:
            coarse = proof
        else:
            shared.append(paired(coarse,proof,[g["admissible_tail_integer"] for g in groups[-2:]]))
        for run in row["runs"]:
            for p in run["points"]:
                if not p["original_inside"]:
                    failures.append([row["key"],run["tag"],p["step"]])
    check(parent["ok"]==all(z["original_passed"] for z in groups))
    return dict(parent_manifest=RUN,original_panel_passed=parent["ok"],original_failures=failures,
                decimal_scale=K,interval_scale=S,weight_scale=Q,groups=groups,shared=shared)


def report(data):
    for panel in data["groups"]:
        for run in panel["runs"]:
            for p in run["points"]:
                if not p["original_inside"]:
                    print("original failure",panel["key"],run["tag"],p["step"],p["binary64_deviation"],
                          p["original_total"],p["original_parts"],
                          {g:(b["state"],b["projection"]) for g,b in p["post_hoc"].items()})
    print("official",data["original_panel_passed"],"failed points",data["original_failures"],flush=True)


if __name__=="__main__":
    result = process()
    report(result)
    emit("RECHECK.json",result)
