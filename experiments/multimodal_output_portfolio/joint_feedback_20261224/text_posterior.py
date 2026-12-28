"""Train-only text forecasts, finite posterior law, and explicitly costed preview."""
import argparse
from collections import Counter
from functools import lru_cache
from math import exp,fsum,log
from pathlib import Path
from statistics import fmean
import io
import json
import os
import time
import zipfile

from lazy_check import load_model
from prepare import AFTER,BANK,BANK_JSON,bound,dump,write
from saved import check,position,fraction
from live_owner import EVAL,TRAIN,COST,outcomes,layout
from text_distance import prior,moment
import numpy as np
import torch

SECOND = ((9,10),(17,18))


def text(g,pos):
    return g["base"][g["leaves"][pos]["state"]["payload_cache"][0]]


def decision(x,one,two):
    # x is the loss for stopping. one, two are losses for each first outcome.
    if two is None:
        two = (float("inf"),)*2
    enter = fmean(min(a,b) for a,b in zip(one,two)) < x-1e-14
    if not enter:
        return [0]*4
    return [pos for j,(a,b) in enumerate(zip(one,two)) for pos in
            (SECOND[j] if b<a-1e-14 else (j+1,j+1))]


def policy(g,donors,x,weights,other):
    @lru_cache(None)
    def z(t):
        return moment(t,x,weights,other)
    init = z(text(g,0))*exp(COST[0])
    # Anticipate the best common second-stage decision without consulting held previews.
    one = fmean(z(text(d,k)) for d in donors for k in (1,2))*exp(COST[1])
    two = fmean(z(text(d,k)) for d in donors for pair in SECOND for k in pair)*exp(COST[9])
    blind = [0]*4
    if min(one,two)<init-1e-14:
        blind = []
        for j in (0,1):
            # Only the current first proposal is observed for this continuation.
            value = z(text(g,j+1))*exp(COST[1])
            blind.extend(SECOND[j] if two<value-1e-14 else [j+1,j+1])
    # The preview paths consult all eligible bytes before entering.
    a = [z(text(g,i))*exp(COST[i]) for i in (1,2)]
    b = [fmean(z(text(g,i))*exp(COST[i]) for i in pair) for pair in SECOND]
    first = decision(init,a,None)
    full = decision(init,a,b)
    check(text(g,1)!=text(g,2) or all(text(g,i)==text(g,j) for i,j in zip(*SECOND)),
          "visible alias")
    return dict(blind=blind,preview1=first,preview2=full),z.cache_info().currsize


def evaluate(ids,scores,previews):
    vals = np.array([[scores[i][k]-COST[k] for k in ids[i]] for i in EVAL])
    depth = np.array([[0 if k==0 else 1 if k<=8 else 2 for k in ids[i]] for i in EVAL])
    extra = np.maximum(0,previews-depth)
    base = np.array([scores[i][0]-COST[0] for i in EVAL])
    def ce(v):
        return float(-np.log(np.exp(-v).mean()))
    def margin(price):
        return ce(vals-price*extra)-ce(base)
    lo = 0.
    if previews and margin(0)>0:
        hi = 1.
        for _ in range(60):
            mid = (lo+hi)/2
            if margin(mid)>0:
                lo = mid
            else:
                hi = mid
    win = -np.log(np.exp(-vals).mean(1))-base
    return dict(pooled=ce(vals),gain=margin(0),paths_by_depth=np.bincount(depth.ravel(),minlength=3).tolist(),
                wins=int(sum(win>1e-12)),losses=int(sum(win< -1e-12)),extra_previews=float(extra.mean()),
                break_even_per_extra=lo if previews else None,net_at_full_text_fee=margin(4/256))


@torch.no_grad()
def preview(model,x):
    import neural_media_codecs as codec
    state = model[0].begin(x,torch.ones(4),model[1])
    def call(mode,sign):
        h = model[0].head(state,mode,sign)
        raw = codec.emit(mode,h.argmax(-1).tolist() if mode==0 else h.tolist())
        check(codec.decode(mode,raw)[0],"codec")
        return raw
    cache = tuple(call(m,0) for m in range(4))
    return cache,[call(0,s) for s in (-1,1)]


def run(case,bank,offline,out,original=None):
    start = time.monotonic()
    os.umask(0o077)
    out.mkdir(mode=0o700)
    model,emb,guard = load_model(case,out,original)
    panel = zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK)))
    entries = json.loads(bound(panel.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    def fetch(i,field):
        a = entries[i][field][0]
        return bound(panel.read(a["name"]),a["sha256"])
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"control")
    gs = [layout(full.read(f"11_{i:02d}.zip")) for i in range(16)]
    def lab(i):
        return json.loads(full.read(f"11_{i:02d}.json"))
    corpus = [fetch(i,"targets") for i in TRAIN]
    media = {}
    for i in TRAIN:
        g = gs[i]
        raw = lab(i)
        outcomes(g,raw)
        leaf = raw["leaves"][g["leaves"][0]["index"]]
        media[i] = [float(fraction(v)) for v in leaf["modal_quality"][1:]]
    letters = prior(corpus)
    all_rules = {"immediate":{},"one":{},"two":{}}
    n,elapsed = 0,[]
    for i in EVAL:
        draft = fetch(i,"inputs")
        tick = time.perf_counter()
        cache,pair = preview(model,emb[i])
        elapsed.append(1000*(time.perf_counter()-tick))
        check(cache==tuple(gs[i]["base"][:4]) and pair==[text(gs[i],j) for j in (1,2)],"live previews")
        near = sorted(TRAIN,key=lambda j:(emb[j].double()-emb[i].double()).square().sum().item())[:4]
        other = np.mean([media[j] for j in near],axis=0)
        for method,w in (("posterior",letters),("raw",{95:1})):
            policies,size = policy(gs[i],[gs[j] for j in near],draft,w,other)
            for k,ids in policies.items():
                all_rules.setdefault(method+"_"+k,{})[i] = ids
                if k=="preview1":
                    for j in ids:
                        check(text(gs[i],j)==(cache[0] if not j else pair[j-1]),"correct reuse")
            n += size
        all_rules["immediate"][i] = [0]*4
        all_rules["one"][i] = [1,1,2,2]
        all_rules["two"][i] = [9,10,17,18]
    guard()
    write(out/"policy.json",dump(all_rules))
    pre = time.monotonic()-start
    scores = {i:outcomes(gs[i],lab(i)) for i in EVAL}
    oracle = {}
    for i,y in scores.items():
        draft,target = fetch(i,"inputs"),fetch(i,"targets")
        check(len(draft)==len(target) and all(a==95 or a==b for a,b in zip(draft,target)),"mask")
        loss = np.exp(COST-y)
        oracle[i] = decision(loss[0],loss[1:3],[fmean(loss[list(pair)]) for pair in SECOND])
    all_rules["oracle"] = oracle
    records = {k:evaluate(ids,scores,2 if k.endswith("preview1") else 6 if k.endswith("preview2") else 0)
               for k,ids in all_rules.items()}
    return dict(cases=8,forecasts=n,verified_root_calls=8,head_calls=48,mean_six_head_ms=fmean(elapsed),
                generation_and_fit_s=pre,total_s=time.monotonic()-start,results=records)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","bank","offline","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = run(a.case,a.bank,a.offline,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
