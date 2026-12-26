"""Select trained decoders only where there is no feedback to future actors."""
from fractions import Fraction as F
import argparse
import io
import json
import math
import os
from pathlib import Path
from statistics import fmean
import time
import zipfile
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import numpy as np
import torch

from analyze import EVAL, TRAIN, COST, paired, summary
from lazy import serve
from lazy_check import load_model, witness
from prepare import AFTER, BANK_JSON, bound, dump, write
from saved import counts, check, decode, quality, position
from joint_train import clone, pack

NAMES = ("text","image","audio","video")
PROFILES = ("budget","neutral")


def updated(original,raw):
    import joint_recording
    obj = clone(original)
    offset = 0
    with torch.no_grad():
        for n,t in joint_recording.full_parameters(*obj):
            size = t.numel()*t.element_size()
            if n.startswith("base.head"):
                w = torch.from_numpy(np.frombuffer(raw[offset:offset+size],"<f4").copy())
                check(torch.isfinite(w).all() and w.abs().max()<=4,"decoder box")
                t.copy_(w.reshape(t.shape))
            offset += size
    check(offset==len(raw),"checkpoint size")
    return obj[0].base


def layout(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        t = json.loads(z.read("GENERATION.json"))
        payload = [bound(z.read(p["original_file"]),p["sha256"]) for p in t["payloads"]]
    check(t["model_after"]==t["model_before"],"frozen")
    laws = [tuple(counts(n)) for n in t["policy_nodes"]]
    leaves = {position(v["private_path"]):v for v in t["leaves"]}
    mass = [leaves[j]["count"] for j in range(73)]
    tags = []
    for p in t["payloads"]:
        m,s = p["mode_index"],p["private_innovation"]
        tags.append(m if not s else m+4 if p["source_node"] else None)
    return dict(t=t,base=payload,laws=laws,leaves=leaves,mass=mass,
                examples=witness(laws,mass),tags=tags)


@torch.no_grad()
def proposals(batch, decoder):
    import neural_media_codecs as codec
    t = batch["t"]
    result = []
    for j,p in enumerate(t["payloads"]):
        if batch["tags"][j] is None:
            result.append(batch["base"][j])
            continue
        state = t["policy_nodes"][p["source_node"]]["state"]
        h = torch.from_numpy(np.frombuffer(bytes.fromhex(state["readout_f32_le_hex"]),"<f4").copy())
        m = p["mode_index"]
        head = decoder.head(h,m,p["private_innovation"])
        result.append(codec.emit(m,head.argmax(-1).tolist() if not m else head.tolist()))
    return result


def prepared(batch,proposal,labels):
    mat = []
    for j,p in enumerate(batch["t"]["payloads"]):
        m = p["mode_index"]
        def score(raw):
            x = decode(m,raw)
            return quality(m,x,labels[m]), x is not None, m!=0 or bool(x)
        mat.append((score(batch["base"][j]),score(proposal[j])))
    tables = []
    for i in range(73):
        cache = batch["leaves"][i]["state"]["payload_cache"]
        sel = [0 if batch["tags"][j] is None else 1<<batch["tags"][j] for j in cache]
        table = {}
        for b in range(256):
            code = b & sum(sel)
            if code in table:
                continue
            q,v,x = zip(*(mat[j][int(bool(b&k))] for j,k in zip(cache,sel)))
            g = sum(q)/8+min(q)/2
            table[code] = (*q,g,all(v),all(x),math.exp(COST[i]-float(g)))
        tables.append((sum(sel),table))
    return tables


def row(batch,tables,mask,immediate):
    nums = [1024] if immediate else batch["mass"]
    v = [t[s&mask] for s,t in tables[:len(nums)]]
    def average(j):
        return math.fsum(k*float(rec[j]) for k,rec in zip(nums,v))/1024
    metrics = dict(ce=-math.log(average(7)),gross=average(4),valid=average(5),nonempty=average(6),
                   fee=math.fsum(k*c for k,c in zip(nums,COST))/1024,
                   stop=nums[0]/1024,**{name:average(j) for j,name in enumerate(NAMES)})
    return metrics


def exact_change(data,mask,immediate):
    # Compare signs with exact integer masses and rational modal / joint scores.
    delta = [F(0)]*5
    for batch,tables in data:
        for (pat,t),n in zip(tables,[1024] if immediate else batch["mass"]):
            if pat & mask:
                a,b = t[0],t[pat&mask]
                for j in range(5):
                    delta[j] += n*(b[j]-a[j])
    return [float(v/(1024*len(data))) for v in delta]


def decide(samples,immediate):
    keep = []
    for m in range(256):
        r = summary([row(b,t,m,immediate) for b,t in samples])
        if m==0:
            base = r
        if (r["valid"]==r["nonempty"]==1 and r["pooled"]>=base["pooled"] and r["ce"]>=base["ce"]
                and min(exact_change(samples,m,immediate))>=0):
            keep.append((r["pooled"],-m.bit_count(),-m))
    check(keep,"fallback")
    return dict(mask=-max(keep)[2],eligible=len(keep),choices=256,distinct_choices=16 if immediate else 256)


def benchmark(model,features,decoder,graphs,alts,masks):
    timing = []
    count = 0
    for label,choice in masks.items():
        m = choice["mask"]
        immediate = label=="immediate"
        override = tuple(decoder if (m>>i)&1 else None for i in range(8))
        for i,obs in enumerate(features):
            g = graphs[i]
            for idx,tape in ([(0,0)] if immediate else g["examples"].items()):
                t0 = time.perf_counter()
                y = serve(*model,obs,torch.ones(4),tape,33 if immediate else 72,head_filter=override)
                timing.append((time.perf_counter()-t0)*1000)
                leaf = g["leaves"][idx]
                check(list(y.path)==leaf["private_path"] and y.spent/256==COST[idx] and
                      y.physical.hex()==leaf["state"]["physical_f64_le_hex"],"physical trajectory")
                for node,(p,k) in zip(([0] if idx==0 else [0,position(y.path[:2])]),y.policy,strict=True):
                    ref = g["t"]["policy_nodes"][node]
                    check(k==tuple(ref["integer_counts"]) and p.hex()==ref["policy_f32_le_hex"],"counts")
                ref = tuple((alts[i] if g["tags"][j] is not None and m&(1<<g["tags"][j]) else g["base"])[j]
                            for j in leaf["state"]["payload_cache"])
                check(y.delivery==y.cache==ref and y.heads==4+leaf["depth"],"byte parity")
                count += 1
    return dict(requests=count,mean_ms=fmean(timing),median_ms=float(np.median(timing)),
                p95_ms=float(np.quantile(timing,.95)),errors=0)


def run(case,offline,trained,report,out,original=None):
    started = time.monotonic()
    os.umask(0o077)
    out.mkdir(mode=0o700)
    model,features,guard = load_model(case,out,original)
    ref = json.loads(report.read_bytes())
    check(ref["checkpoint"]==AFTER,"model identity")
    data = zipfile.ZipFile(case/"inputs/panel.zip")
    packets = json.loads(bound(data.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    def targets(i):
        return [decode(m,bound(data.read(v["name"]),v["sha256"])) for m,v in enumerate(packets[i]["targets"])]
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"baseline")
    graphs = [layout(full.read(f"11_{i:02d}.zip")) for i in range(16)]
    decoders = {key:updated(model,bound((trained/(key+".words")).read_bytes(),ref["fit"][key]["sha256"]))
                for key in PROFILES}
    y = {i:targets(i) for i in TRAIN}
    alts,table,decisions = {},{},{}
    for key,decoder in decoders.items():
        alts[key] = [proposals(g,decoder) for g in graphs]
        table[key] = {i:prepared(graphs[i],alts[key][i],y[i]) for i in TRAIN}
        samples = [(graphs[i],table[key][i]) for i in TRAIN]
        decisions[key] = {label:decide(samples,label=="immediate") for label in ("counted","immediate")}
    write(out/"decisions.json",dump(decisions))
    print("locked",decisions,flush=True)
    timing = {key:benchmark(model,features,decoder,graphs,alts[key],decisions[key])
              for key,decoder in decoders.items()}
    guard()
    y.update({i:targets(i) for i in EVAL})
    for key in PROFILES:
        table[key].update({i:prepared(graphs[i],alts[key][i],y[i]) for i in EVAL})
    result = {}
    for split,indices in (("train",TRAIN),("evaluation",EVAL)):
        result[split] = {}
        for label in ("counted","immediate"):
            emit = label=="immediate"
            data0 = [row(graphs[i],table["budget"][i],0,emit) for i in indices]
            rows = {key:[row(graphs[i],table[key][i],decisions[key][label]["mask"],emit)
                         for i in indices] for key in PROFILES}
            detail = dict(base=summary(data0))
            for key in PROFILES:
                samples = [(graphs[i],table[key][i]) for i in indices]
                detail[key] = dict(actual=summary(rows[key]),change=paired(data0,rows[key]),
                                   exact=exact_change(samples,decisions[key][label]["mask"],emit))
            detail["budget_minus_neutral"] = paired(rows["neutral"],rows["budget"])
            result[split][label] = detail
    return dict(decisions=decisions,timing=timing,elapsed_s=time.monotonic()-started,**result)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","offline","trained","report","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = run(a.case,a.offline,a.trained,a.report,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
