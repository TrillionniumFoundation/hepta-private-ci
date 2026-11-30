"""Recompute registered token/wall/full metrics and paired source-neighborhood uncertainty."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean,median
import numpy as np


def cluster_interval(vector,indices):
    ids=np.asarray(indices)//64
    unique=np.unique(ids)
    sums=np.array([vector[ids==u].sum() for u in unique])
    lengths=np.array([(ids==u).sum() for u in unique])
    rng=np.random.default_rng(119732)
    boot=[]
    for _ in range(20):
        pick=rng.integers(0,len(unique),size=(1000,len(unique)))
        boot.extend((sums[pick].sum(1)/lengths[pick].sum(1)).tolist())
    return {"mean_physical_minus_reference":float(vector.mean()),"conditional_ci95":np.quantile(boot,[.025,.975]).tolist(),
            "source_cluster_bytes":4096,"source_clusters":len(unique)}


def run(root):
    arms=("physical","reference","lif","transformer","hybrid","ngram")
    seeds=(17,41,73)
    groups={a:[json.loads((root/f"{a}-{s}.json").read_text()) for s in seeds] for a in arms}
    summs={};pairwise={}
    sizes=groups["physical"][0]["source"]["partitions"]
    for tag in ("2M","8M","wall","full8M"):
        full=tag=="full8M";markkey="8M" if full else tag
        include=arms if tag!="wall" else arms[:-1]
        vr="full_validation" if full else "validation";tr="full_test" if full else "test"
        chunks=sizes["test"]["full_blocks"]
        pos=np.arange(chunks) if full else np.rint(np.linspace(0,chunks-1,1024)).astype(np.int64)
        res={};tracks={}
        for a in include:
            points=[q["marks"][markkey] for q in groups[a]]
            if any("unavailable" in p for p in points):
                res[a]={"unavailable_by_seed":[p.get("unavailable") for p in points]};continue
            targets=[p["train_bytes"] for p in points]
            if tag!="wall":assert len(set(targets))==1 and targets[0] in (2097152,8388608)
            elif a!="ngram":assert all(p["fit_seconds"]>=180 for p in points)
            for p in points:
                for part in (tr,vr):
                    score=p[part]
                    assert abs(np.mean(score["chunk_nll"])/math.log(2)-score["bpc"])<1e-12
            tracks[a]=np.array([p[tr]["chunk_nll"] for p in points])/math.log(2)
            assert tracks[a].shape==(3,len(pos))
            res[a]={"train_bytes":targets,"fit_seconds":[p["fit_seconds"] for p in points],"updates":[p["updates"] for p in points],
                    "test_bpb":[p[tr]["bpc"] for p in points],"valid_bpb":[p[vr]["bpc"] for p in points],
                    "test_top1":[p[tr]["acc"] for p in points],"explicit_test_bytes_per_seed":points[0][tr]["n"]}
            if a=="ngram":res[a]["nonzero_counts"]=[p["sparse_counts"] for p in points]
        diffs={a:cluster_interval((tracks["physical"]-q).mean(0),pos) for a,q in tracks.items() if a!="physical"}
        summs[tag]=res;pairwise[tag]=diffs
    host_for={a:{str(seed):("ai395" if seed==73 and a in ("physical","hybrid","lif","transformer") else "original_xeon") for seed in seeds} for a in arms}
    matched={}
    for mark,records in summs.items():
        groups_at_mark={}
        for arm,record in records.items():
            if "test_bpb" not in record:continue
            common=[i for i,seed in enumerate(seeds) if host_for["physical"][str(seed)]==host_for[arm][str(seed)]]
            groups_at_mark[arm]={"same_machine_seeds":[seeds[i] for i in common],
                "physical_minus_arm_test_bpb":[records["physical"]["test_bpb"][i]-record["test_bpb"][i] for i in common]}
        matched[mark]=groups_at_mark
    return {"metrics":summs,"paired_conditional_deltas":pairwise,"execution_host_by_arm_seed":host_for,
            "same_machine_differences":matched,"parameters":{a:[groups[a][0]["params"],groups[a][0]["block_params"]] for a in arms[:-1]},
            "files_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/f"{a}-{s}.json" for a in arms for s in seeds)}}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    a.out.write_text(json.dumps(run(a.folder),sort_keys=True,indent=2,allow_nan=False)+"\n")
