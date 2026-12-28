"""Alternate delivery for the digit restoration task with known motion.

The original gradient gate is used only in frontier.py. These additional files
do not share its law and this script never changes the model.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.datasets import load_digits
import torch

from frontier import (ETA, LABEL_FEE, example, fingerprint, initialize, label_terms,
                      load_original, media_errors, media_moment)
from route import bins, ce, features, render


def neighbors(audio):
    """Center excluded, zero boundary extension, eight samples on each side."""
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(audio,8),17)
    return np.delete(windows,8,axis=1)


def audio_filter(rows):
    gram = np.eye(16)*1e-3
    rhs = np.zeros(16)
    for p,t,_ in rows:
        unseen = p["audio_mask"][0].numpy()==0
        X = neighbors(p["audio"][0].numpy())[unseen]
        gram += X.T@X
        rhs += X.T@t["audio"].numpy()[unseen]
    return np.linalg.solve(gram,rhs)


def decode(q):
    return {k:torch.from_numpy(q[k].astype(float))/(32767 if k=="audio" else 255)
            for k in ("image","video","audio")}


def repair(public,q,method,weights):
    y = decode(q)
    sign = 1 if int(public["tokens"][0,0])==ord("r") else -1
    def align(video):
        return torch.stack([torch.roll(v,-i*sign,-1) for i,v in enumerate(video)])
    prior = (y["image"]+align(y["video"]).mean(0))/2
    if method=="zero_visual_ridge":
        prior = torch.zeros_like(prior)
    count = public["image_mask"][0]+align(public["video_mask"][0]).sum(0)
    total = public["image"][0]+align(public["video"][0]).sum(0)
    image = torch.where(count>0,total/count.clamp_min(1),prior)
    video = torch.stack([torch.roll(image,i*sign,-1) for i in range(4)])
    x = public["audio"][0].numpy()
    mask = public["audio_mask"][0].numpy().astype(bool)
    if method=="projection":
        hidden = y["audio"].numpy()
    elif method=="linear":
        known = np.flatnonzero(mask)
        hidden = np.interp(np.arange(len(x)),known,x[mask]) if len(known) else np.zeros_like(x)
    elif method in ("ridge","zero_visual_ridge"):
        hidden = neighbors(x)@weights
    else:
        raise ValueError("Unknown repair")
    audio = np.where(mask,x,np.clip(hidden,-1.,1.))
    return {"image":image.numpy(),"video":video.numpy(),"audio":audio,
            "text":q["text"]},float((count>0).double().mean())


@torch.no_grad()
def study(api,model,train,test,seed,plans,weights,emit=None):
    centers = np.array([[np.mean([v for r,d0,v in train if r==right and d0==d],axis=0)
                         for d in range(2)] for right in range(2)])
    aggregate = {k:[] for k in ("original","projection","linear","ridge","zero_visual_ridge")}
    counts,coverages,silence = Counter(),[],[]
    for i,(p,t,_) in enumerate(test):
        key = seed+10*i
        plan = plans[int(bins([features(api,model,p,key)],centers,2)[0])]
        counts[plan]+=1
        q,hashes,state,budget = render(api,model,p,key,plan)
        factor,fixed,_,_ = label_terms(model.outputs(state),t,budget.spent)
        wrong = int((torch.from_numpy(q["text"])!=t["text"]).sum())
        label_multiplier = math.exp(ETA*LABEL_FEE*wrong)
        silence.append(float(t["audio"].square().mean()))
        for method,rows in aggregate.items():
            if method=="original":
                media,sha = q,hashes
            else:
                sample,coverage = repair(p,q,method,weights)
                with TemporaryDirectory() as tmp:
                    root = emit if emit and method=="ridge" and i==0 else Path(tmp)/"files"
                    media,sha = api.codec.write_observation(api.codec.quantize_sample(sample),root)
                if hashes["text"] != sha["text"]:
                    raise AssertionError("Repair changed text")
            e = media_errors(decode(media),t)
            m = media_moment(e)
            row = {k:float(v) for k,v in e.items()}
            row.update(marginal=float(m*factor),emitted=float(m*fixed)*label_multiplier,both_right=wrong==0,hashes=sha)
            rows.append(row)
            if method=="projection":
                coverages.append(coverage)
                old = aggregate["original"][-1]
                d = 1/(2*255)
                slack = 2*(1-coverage)*(2*d+d*d)
                if (row["sync"] != 0 or row["audio"]>old["audio"]+1e-14 or
                    row["image"]+row["video"]>old["image"]+old["video"]+slack+1e-14):
                    raise AssertionError("Projection escaped its rounding bound")
    out = {"samples":len(test),"paths":dict(counts),"silence_mse":float(np.mean(silence)),
           "mean_visible_union":float(np.mean(coverages))}
    for method,rows in aggregate.items():
        errors = {k:float(np.mean([r[k] for r in rows])) for k in ("image","audio","video","sync")}
        out[method] = {**errors,"pooled_snr_db":10*math.log10(out["silence_mse"]/errors["audio"]),
                       "marginal_ce":ce([r["marginal"] for r in rows]),
                       "emitted_ce":ce([r["emitted"] for r in rows]),
                       "receipts_sha256":fingerprint(rows),
                       "sample_hashes":rows[0]["hashes"]}
    return out


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--fsdd",required=True,type=Path)
    parser.add_argument("--checkpoint",required=True,type=Path)
    parser.add_argument("--route",required=True,type=Path)
    parser.add_argument("--emit",type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with TemporaryDirectory() as tmp:
        api = load_original(args.source,Path(tmp)/"original")
        model = initialize(api)
        model.load_state_dict(torch.load(args.checkpoint,map_location="cpu",weights_only=True))
        digits = load_digits()
        prior = json.loads(args.route.read_text())
        if prior["model_sha256"]!=api.digest(model.state_dict()):
            raise ValueError("Route model changed")
        train = [example(args.fsdd,digits,i) for i in range(96)]
        weights = audio_filter(train)
        centering = [(int(t["text"][0]),int(t["text"][1]),
                     features(api,model,p,prior["fit_seed"]+10*i)[2])
                     for i,(p,t,_) in enumerate(train)]
        result = {"filter":weights.tolist(),"checkpoint":prior["model_sha256"]}
        for k,n,fresh,seed in (("held_speakers",20,False,910000),
                               ("fresh_recordings",40,True,940000)):
            rows = [example(args.fsdd,digits,i,True,fresh=fresh) for i in range(n)]
            result[k] = study(api,model,centering,rows,seed,prior["route_table"]["after_shared"],
                              weights,args.emit if fresh else None)
            if result[k]["original"]["receipts_sha256"]!=prior[k]["after_shared"]["episode_sha256"]:
                raise ArithmeticError("Original single-example deliveries changed")
        print(json.dumps(result,indent=2,allow_nan=False,sort_keys=True))
