"""Single-trajectory execution of a media gate. Targets are only used after serving."""
import argparse
import io
import json
import os
from pathlib import Path
from statistics import fmean, median
import time
import zipfile

from analyze import EVAL, TRAIN, COST
from lazy import serve
from lazy_check import load_model
from prepare import AFTER, BANK_JSON, BANK, bound, dump, write, sha
from saved import check, decode, quality
from stage_select import layout, updated, proposals
from visible import known, improvement, propose

import numpy as np
import torch


class Gate:
    def __init__(self, base, candidate, observed):
        self.base, self.candidate = base,candidate
        self.visible = {m:(decode(m,observed[m]),known(m)) for m in (1,2,3)}
        self.calls, self.taken, self.extra_ns = 0,0,0

    def head(self,h,m,sign):
        a = self.base.head(h,m,sign)
        t0 = time.perf_counter_ns()
        b = self.candidate.head(h,m,sign)
        obs,k = self.visible[m]
        lo,hi,scale,bias = ((-32768,32767,32767,0) if m==2 else (0,255,127.5,1))
        def represented(t):
            return np.rint((t.numpy().astype(np.float64)+bias)*scale).astype(np.int64)
        take = improvement(represented(a),represented(b),obs,k,lo,hi)>0
        self.calls += 1
        self.taken += int(take)
        self.extra_ns += time.perf_counter_ns()-t0
        return b if take else a


def elapsed(samples):
    return dict(mean_ms=fmean(samples),median_ms=median(samples),p95_ms=float(np.quantile(samples,.95)))


def report(batch):
    weights = np.array([r["mass"] for r in batch],float)
    weights /= weights.sum()
    t = np.array([r["extra"] for r in batch])
    baseline = np.array([r["original"] for r in batch])
    guarded = np.array([r["guarded"] for r in batch])
    v0 = -np.log(weights@np.exp(-baseline))
    def gain(price):
        return float(-np.log(weights@np.exp(-guarded+price*t))-v0)
    check(np.all(guarded>=baseline) and gain(0)>0 and t.min()>0,"strict total gain")
    lo,hi = 0.,1.
    while gain(hi)>0:
        hi *= 2.
    for _ in range(60):
        mid = (lo+hi)/2
        if gain(mid)>0:
            lo = mid
        else:
            hi = mid
    clock = {k:float(weights@np.array([r[k] for r in batch])*1e3)
             for k in ("base_time","gate_time","extra")}
    return dict(ce_original=float(v0),ce_gain=gain(0),weighted_ms=clock,
                weighted_calls=float(weights@np.array([r["calls"] for r in batch])),
                extra_price_using_mean=gain(0)/float(weights@t),extra_price_pathwise=[lo,hi],
                raw_witness_ms={k:elapsed([1e3*r[k] for r in batch])
                                for k in ("base_time","gate_time","extra")})


def run(case,bank,offline,trained,report_path,out,original=None):
    start = time.monotonic()
    os.umask(0o077)
    out.mkdir(mode=0o700)
    model,features,guard = load_model(case,out,original)
    import neural_media_codecs as codec
    ref = json.loads(report_path.read_bytes())
    check(ref["checkpoint"]==AFTER,"baseline model")
    decoder = updated(model,bound((trained/"budget.words").read_bytes(),ref["fit"]["budget"]["sha256"]))
    data = zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK)))
    packets = json.loads(bound(data.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    def fetch(i,key):
        return [bound(data.read(p["name"]),p["sha256"]) for p in packets[i][key]]
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"control")
    measured,logs,cache = {},[],{}
    mask = torch.ones(4)
    for i,x in enumerate(features):
        g = layout(full.read(f"11_{i:02d}.zip"))
        draft = fetch(i,"inputs")
        alt = {"budget":proposals(g,decoder)}
        selected,_ = propose(g,alt,draft,codec)
        orig = g["base"]
        used = selected["budget"]
        gate = Gate(model[0].base,decoder,draft)
        overrides = (None,gate,gate,gate)*2
        cache[i] = (g,orig,used)
        for j in range(73):
            tape = g["examples"][j]
            seen = {}
            calls,taken,extra = gate.calls,gate.taken,gate.extra_ns
            for new in [(i+j)%2,1-(i+j)%2]:
                rule = overrides if new else None
                tick = time.perf_counter_ns()
                result = serve(*model,x,mask,tape,72,head_filter=rule)
                sec = (time.perf_counter_ns()-tick)*1e-9
                seen[new] = (result,sec)
            a,b = seen[0][0],seen[1][0]
            leaf = g["leaves"][j]
            indices = leaf["state"]["payload_cache"]
            check(a.path==b.path==tuple(leaf["private_path"]) and a.physical==b.physical and
                  a.spent==b.spent==256*COST[j] and a.policy==b.policy,"history invariance")
            check(a.delivery==tuple(orig[k] for k in indices) and
                  b.delivery==tuple(used[k] for k in indices),"independent bytes")
            check(gate.calls-calls==3+int(j>8 and b.path[2]!=0),"extra decoder count")
            measured[i,j] = dict(base_time=seen[0][1],gate_time=seen[1][1],
                                 calls=gate.calls-calls,taken=gate.taken-taken,
                                 extra=(gate.extra_ns-extra)*1e-9,mass=leaf["count"])
            logs.append([i,j,measured[i,j].copy(),[sha(v) for v in b.delivery]])
    guard()
    write(out/"private.json",dump(logs))
    for i,(g,orig,used) in cache.items():
        y = [decode(m,p) for m,p in enumerate(fetch(i,"targets"))]
        for m in (1,2,3):
            k = known(m)
            check(np.array_equal(decode(m,fetch(i,"inputs")[m])[k],y[m][k]),"observation")
        for key,pays in (("original",orig),("guarded",used)):
            scores = []
            for v,p in zip(g["t"]["payloads"],pays):
                m = v["mode_index"]
                scores.append(quality(m,decode(m,p),y[m]))
            for j in range(73):
                q = [scores[v] for v in g["leaves"][j]["state"]["payload_cache"]]
                measured[i,j][key] = float(sum(q)/8+min(q)/2)-COST[j]
    aggregate = {}
    for split,ids in (("train",TRAIN),("evaluation",EVAL)):
        rows = [measured[i,j] for i in ids for j in range(73)]
        root = [dict(measured[i,0],mass=1) for i in ids]
        aggregate[split] = dict(counted=report(rows),immediate=report(root))
    return dict(pairs=len(logs),requests=2*len(logs),errors=0,
                extra_heads=sum(x["calls"] for x in measured.values()),
                accepted_occurrences=sum(x["taken"] for x in measured.values()),
                seconds=time.monotonic()-start,**aggregate)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","bank","offline","trained","report","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = run(a.case,a.bank,a.offline,a.trained,a.report,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
