"""Pathwise monotone edits and an aggregate-gate diagnostic over the full finite menu."""
import argparse
import io
import json
import os
from pathlib import Path
import time
import zipfile

from analyze import EVAL, TRAIN, paired, summary
from lazy_check import load_model
from prepare import AFTER, BANK_JSON, bound, dump, write
from saved import check, decode, quality
from stage_select import (PROFILES, updated, layout, proposals, prepared, row,
                          benchmark, exact_change)


def signs(graphs, alts, y, cases):
    table = [dict(better=0,equal=0,worse=0,invalid=0) for _ in range(8)]
    for i in cases:
        g = graphs[i]
        for j,k in enumerate(g["tags"]):
            if k is None:
                check(alts[i][j]==g["base"][j],"feedback")
                continue
            m = k%4
            orig = decode(m,g["base"][j])
            new = decode(m,alts[i][j])
            if new is None or (m==0 and not new):
                table[k]["invalid"] += 1
            d = quality(m,new,y[i][m])-quality(m,orig,y[i][m])
            table[k]["better" if d>0 else "worse" if d<0 else "equal"] += 1
    return table


def choose(table):
    return sum(1<<k for k,v in enumerate(table)
               if not v["invalid"] and not v["worse"] and v["better"])


def assess(samples, mask, immediate):
    base = [row(b,t,0,immediate) for b,t in samples]
    edit = [row(b,t,mask,immediate) for b,t in samples]
    d = exact_change(samples,mask,immediate)
    return dict(actual=summary(edit),change=paired(base,edit),exact=d)


def frontier(samples,table):
    base = summary([row(b,t,0,False) for b,t in samples])
    path,agg = set(),set()
    for m in range(256):
        if all(not ((m>>j)&1) or not (r["invalid"] or r["worse"]) for j,r in enumerate(table)):
            path.add(m)
        values = [row(b,t,m,False) for b,t in samples]
        s = summary(values)
        if (s["ce"]-base["ce"]>=1e-6 and s["pooled"]>base["pooled"]
                and s["nonempty"]==s["valid"]==1. and min(exact_change(samples,m,False))>=0):
            agg.add(m)
    return path,agg


def run(case,offline,trained,report,out,original=None):
    start = time.monotonic()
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
    decoders = {k:updated(model,bound((trained/(k+".words")).read_bytes(),ref["fit"][k]["sha256"]))
                for k in PROFILES}
    y = {i:targets(i) for i in TRAIN}
    alts = {k:[proposals(g,d) for g in graphs] for k,d in decoders.items()}
    decisions = {}
    for k in PROFILES:
        mask = choose(signs(graphs,alts[k],y,TRAIN))
        decisions[k] = dict(counted=dict(mask=mask),immediate=dict(mask=mask&15))
    write(out/"locked.json",dump(decisions))
    print("locked",decisions,flush=True)
    timing = {k:benchmark(model,features,d,graphs,alts[k],decisions[k]) for k,d in decoders.items()}
    guard()
    y.update({i:targets(i) for i in EVAL})
    result = {}
    for k in PROFILES:
        result[k] = {}
        sets = []
        for split,cases in (("train",TRAIN),("evaluation",EVAL)):
            samples = [(graphs[i],prepared(graphs[i],alts[k][i],y[i])) for i in cases]
            table = signs(graphs,alts[k],y,cases)
            report = {law:assess(samples,decisions[k][law]["mask"],law=="immediate")
                      for law in ("counted","immediate")}
            report["payloads"] = table
            path,agg = frontier(samples,table)
            report.update(pathwise_including_equality=len(path),aggregate_pass=len(agg))
            sets.append((path,agg))
            result[k][split] = report
        result[k]["both"] = dict(pathwise_including_equality=len(sets[0][0]&sets[1][0]),
                                  aggregate_pass=len(sets[0][1]&sets[1][1]))
    return dict(choices=decisions,timing=timing,results=result,elapsed_s=time.monotonic()-start)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","offline","trained","report","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = run(a.case,a.offline,a.trained,a.report,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
