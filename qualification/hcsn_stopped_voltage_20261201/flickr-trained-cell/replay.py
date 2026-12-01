"""Rebuild held f/z arrays from sealed ROG weights and score by an independent ranker."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from trained_cell import ALL_ARMS,PAIRS,SEEDS,TEST,Prices,frame_contributions,inputs,packet,sha
from cold_replay import independent_rows


def main(carrier,folder,output):
    output.mkdir(parents=True,exist_ok=True)
    result=json.loads((folder/"results.json").read_text())
    seal=json.loads((folder/"training_seal.json").read_text())
    assert sha(folder/"stage1.npz")==seal["stage1"]
    assert sha(folder/"training_seal.json")==result["training_seal_sha256"]
    with np.load(folder/"stage1.npz") as p:
        means=[p[f"mean_{j}"] for j in range(3)]
        W=[p[f"map_{j}"] for j in range(3)]
    all_views=inputs(carrier)
    held=[v[a:b].copy() for v,(a,b) in zip(all_views,TEST)]
    del all_views
    prices=Prices()
    checks={}
    for seed in SEEDS:
        for arm in ALL_ARMS:
            key=f"{seed}-{arm}"
            wpath=folder/f"weights-{key}.npz"
            assert sha(wpath)==seal["fitted"][key]
            fs={};zs={}
            with np.load(wpath) as p:
                for j,(label,v) in enumerate(zip(["image","speech","text"],held)):
                    x,s,_=frame_contributions(v,means[j],W[j],p["rotation"])
                    f,_=packet(x,s,p[f"rms_{j}"],arm,prices)
                    a=(f-p[f"head_mean_{j}"]) @ p[f"head_coef_{j}"]
                    fs[label]=f
                    zs[label]=(a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-12)).astype("f4")
            F=output/f"f-{key}.npz";Z=output/f"z-{key}.npz"
            np.savez_compressed(F,**fs);np.savez_compressed(Z,**zs)
            expected=folder/f"held-{key}.npz"
            assert sha(expected)==result["runs"][key]["held_sha256"]
            errors={}
            with np.load(expected) as rr:
                for r,i,j in PAIRS:
                    a=list(zs.values())
                    actual=independent_rows(a[i],a[j],r)
                    errors[r]=np.max(np.abs(actual-rr[r]),axis=0).tolist()
            checks[key]=dict(f_sha256=sha(F),z_sha256=sha(Z),
                             matches_rog_f_sha=sha(F)==result["runs"][key]["f_sha256"],
                             matches_rog_z_sha=sha(Z)==result["runs"][key]["z_sha256"],
                             max_score_differences_by_direction=errors)
    max_error=np.max([vals for item in checks.values() for vals in item["max_score_differences_by_direction"].values()],axis=0)
    report=dict(max_errors=max_error.tolist(),checks=checks,
                origin="held features and normalized embeddings independently reconstructed from sealed weights",
                exact_f_archives=sum(v["matches_rog_f_sha"] for v in checks.values()),
                exact_z_archives=sum(v["matches_rog_z_sha"] for v in checks.values()))
    (folder/"replay_summary.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report["max_errors"],report["exact_f_archives"],report["exact_z_archives"])


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("carrier",type=Path);p.add_argument("folder",type=Path);p.add_argument("output",type=Path)
    q=p.parse_args();main(q.carrier,q.folder,q.output)
