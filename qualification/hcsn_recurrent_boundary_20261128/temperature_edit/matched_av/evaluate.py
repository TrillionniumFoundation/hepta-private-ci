"""Decompose checkpoint discrimination on same-actor crossed voice/image pairs."""
import argparse
from collections import defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch

ARMS = ("stationary", "irreversible", "returning", "lif", "sdpa")
SEEDS = (137,311,557)
RUNGS = ("time120","time900")
FACTORS = {"utterance": (2,1), "emotion": (1,2)}
METRICS = ("audio_log_odds","video_log_odds","audio_positive","video_positive","interaction")
SOURCE_HASH = {"network.py": "8b1b7108444bddabf0b34dde45524fd689e69373a2d601209657e6e918160be8",
               "study.py": "69e8cf12bcfcd414175250405ac08286901457377d76c1ad28f08d33a775dbc1",
               "encoder.py": "1c5ee669c47adaca3bec2ae3def64aec117596c8628345beb300e143628824df",
               "hcsn_temporal.py":"1c5ee332f549e3d9ffbff21bfeeef0e181d34e0606e5c27b38bcc66a48ae5eec"}


def sha(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(v, msg):
    if not v:
        raise ValueError(msg)


def read(p):
    return json.loads(p.read_text())


def write(p, x):
    tmp = p.with_name(p.name+".tmp")
    tmp.write_text(json.dumps(x,indent=2,allow_nan=False)+"\n")
    tmp.replace(p)


def pairs(ids, y, condition):
    fixed, varying = FACTORS[condition]
    records = [str(name).split("_") for name in ids]
    groups = defaultdict(list)
    for idx,row in enumerate(records):
        groups[row[0],row[fixed]].append(idx)
    matched = []
    for _, indices in sorted(groups.items()):
        edges = []
        for i,j in itertools.combinations(sorted(indices,key=lambda k:ids[k]),2):
            if records[i][varying] != records[j][varying]:
                check(y[i]!=y[j],"factor swap retained class")
                name = f"{condition}\0{ids[i]}\0{ids[j]}".encode()
                edges.append((hashlib.sha256(name).digest(),str(ids[i]),str(ids[j]),i,j))
        used = set()
        for _,_,_,i,j in sorted(edges):
            if i not in used and j not in used:
                used.update((i,j))
                matched.append((i,j))
    result = np.asarray(matched,dtype=np.int64)
    check(len(np.unique(result))==result.size,"matched pairs reuse a clip")
    return result


@torch.no_grad()
def infer(model, data, visual_ids, audio_ids, prompt):
    outputs = []
    for ids in np.array_split(np.arange(len(visual_ids)), (len(visual_ids)+31)//32):
        h = model.encode(model.front(data.v[visual_ids[ids]],data.audio[audio_ids[ids]]))
        outputs.append(12*(h@prompt.T))
    return torch.cat(outputs).cpu().numpy()


def odds(z, a, b):
    idx = np.arange(len(a))
    return z[idx,a].astype(np.float64) - z[idx,b].astype(np.float64)


def check_inputs(run, data_root):
    data_path=data_root/"data/data.npz"
    check(sha(data_path)=="18423277257e2e487521d83a8c116bc7cf5599411f4ff769e569bd849beae6ad","input changed")
    for name, digest in SOURCE_HASH.items():
        path=(run if name in ("network.py","study.py") else data_root/"src")/name
        check(sha(path)==digest,"code changed "+name)
    sys.path[:0] = [str(run),str(data_root/"src")]


def run_panel(code, data_root, dest, mode):
    check_inputs(code,data_root)
    import network, study
    run = code / "run"
    if mode=="held":
        check(all((run/n).is_file() for n in ("seal.json","terminal.json","verification.json","strict_verification.json")),"original panel pending")
        terminal=read(run/"terminal.json")
        check(terminal["seal_sha"]==sha(run/"seal.json"),"wrong seal")
    torch.set_num_threads(1)
    data=study.Data(data_root)
    ids = data.dev if mode=="development" else data.test
    names, y = data.names[ids], data.y[ids].numpy()
    actors=np.array([name.split("_")[0] for name in names])
    dest=dest/mode
    dest.mkdir(parents=True,exist_ok=True)
    matched = {name:pairs(names,y,name) for name in FACTORS}
    assignment=dest/"pairs.npz"
    with assignment.open("wb") as f:
        np.savez_compressed(f,ids=names,labels=y,**matched)
    receipts={}
    for arm, seed in itertools.product(ARMS, SEEDS):
        cell_key=f"{arm}-{seed}"
        base=run/cell_key
        hist=read(base/"progress.json")["history"]
        for rung in RUNGS:
            key=f"{cell_key}-{rung}"
            start=time.perf_counter()
            r=hist[rung]
            weight=base/r["file"]
            check(sha(weight)==r["weight_sha"],"native weight changed")
            if mode=="development":
                score_file,score_sha=r["score_file"],r["score_sha"]
            else:
                obs=terminal["panels"][cell_key][str(r["step"])]
                score_file,score_sha=obs["file"],obs["sha"]
            check(sha(base/score_file)==score_sha,"native score changed")
            model=network.make_model(data_root,code,arm,seed,data)
            model.load_state_dict(torch.load(weight,map_location="cpu",weights_only=True),strict=True)
            model.eval()
            with torch.no_grad():
                prompt=model.encode(model.text(data.tokens))
            aligned=infer(model,data,ids,ids,prompt)
            with np.load(base/score_file,allow_pickle=False) as native:
                check(np.array_equal(aligned,native["logits"]),"unaltered native path mismatch")
            controls={}
            measures={}
            for factor,pair in matched.items():
                i,j=pair.T
                forward=infer(model,data,ids[i],ids[j],prompt)
                reverse=infer(model,data,ids[j],ids[i],prompt)
                Dii,Dij,Dji,Djj=[odds(z,y[i],y[j]) for z in (aligned[i],forward,reverse,aligned[j])]
                audio=(Dii-Dij+Dji-Djj)/2
                video=(Dii-Dji+Dij-Djj)/2
                interaction=(Dii-Dij-Dji+Djj)/2
                check(np.max(np.abs(audio+video-Dii+Djj))<1e-10,"decomposition")
                measures[factor]=np.stack([audio,video,audio>0,video>0,interaction],axis=1)
                controls[factor]=np.stack([Dii,Dij,Dji,Djj],axis=1)
            path=dest/(key+".npz")
            with path.open("wb") as stream:
                np.savez_compressed(stream,**controls)
            receipts[key]={"weight_sha256":r["weight_sha"],"native_aligned_scores_sha256":score_sha,
                           "pair_scores_sha256":sha(path),"identical_original_logits":int(aligned.size),
                           "seconds":time.perf_counter()-start,
                           "means":{k:v.mean(axis=0).tolist() for k,v in measures.items()}}
            print(key,"both crossed factors complete",round(receipts[key]["seconds"],2),flush=True)
            write(dest/"progress.json",receipts)
    summary={}
    for arm, rung in itertools.product(ARMS,RUNGS):
        summary[f"{arm}-{rung}"]={}
        for factor in FACTORS:
            summary[f"{arm}-{rung}"][factor]=np.mean([receipts[f"{arm}-{s}-{rung}"]["means"][factor] for s in SEEDS],axis=0).tolist()
    primary={}
    for factor,ix in matched.items():
        diffs=[]
        for s in SEEDS:
            sides=[]
            for arm in ("returning","sdpa"):
                with np.load(dest/f"{arm}-{s}-time900.npz",allow_pickle=False) as stored:
                    arr=stored[factor]
                sides.append((arr[:,0]-arr[:,1]+arr[:,2]-arr[:,3]>0).astype(np.float64))
            diffs.append(sides[0]-sides[1])
        contrast=np.mean(diffs,axis=0)
        actor=actors[ix[:,0]]
        groups=[actor==a for a in np.unique(actor)]
        counts=np.array([g.sum() for g in groups])
        totals=np.array([contrast[g].sum() for g in groups])
        boot=np.random.default_rng(7828).integers(0,len(groups),(4000,len(groups)))
        ci=np.quantile(totals[boot].sum(1)/counts[boot].sum(1),[.0125,.9875])
        primary[factor]={"difference":contrast.mean(),"actor_97_5pct":ci.tolist(),
                         "per_actor":{str(a):[int(n),float(t)] for a,n,t in zip(np.unique(actor),counts,totals)}}
    result={"mode":mode,"protocol":"a75523997a46d85fb8d0382b3faeece18691ae2a",
            "code_sha256":sha(Path(__file__)),"original_inputs_sha256":sha(data_root/"data/data.npz"),
            "pairs_sha256":sha(assignment),"architectures":5,"seeds":3,"rungs":RUNGS,
            "clips":len(ids),"actors":len(np.unique(actors)),
            "pairs":{k:len(p) for k,p in matched.items()},"metrics":METRICS,"primary":primary,"summary":summary,
            "native_scores_replayed":sum(row["identical_original_logits"] for row in receipts.values())}
    write(dest/"summary.json",result)
    print(json.dumps({k:v for k,v in result.items() if k not in ("summary","primary")}),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("code",type=Path)
    p.add_argument("data",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("mode",choices=("development","held"))
    a=p.parse_args()
    run_panel(a.code,a.data,a.out,a.mode)
