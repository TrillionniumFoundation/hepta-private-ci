"""Conditional score bounds using the old repair mask and integer byte ranges."""
from fractions import Fraction as F
from collections import Counter
import argparse
import io
import json
import os
from pathlib import Path
import time
import zipfile
import numpy as np
from analyze import TRAIN,EVAL,summary,paired,measure,law
from prepare import BANK,BANK_JSON,AFTER,bound,dump,write,sha
from saved import check,decode,quality

METHODS = ("base","budget","neutral","projected","projected_budget","projected_neutral","copy")


def known(m):
    if m==1:
        k = np.ones((32,32,3),bool)
        k[8:24,8:24] = False
    elif m==2:
        k = np.ones(16000,bool)
        k[4000:12000] = False
    elif m==3:
        k = np.ones((4,32,32,3),bool)
        k[1:3] = False
    else:
        raise ValueError("integer media only")
    return k.ravel()


def improvement(a,b,obs,k,lo,hi):
    check(a.shape==b.shape==obs.shape==k.shape and a.dtype==b.dtype==obs.dtype==np.int64 and
          k.dtype==bool and 0<len(k)<=16000 and -32768<=lo<hi<=65535 and
          all(x.min()>=lo and x.max()<=hi for x in (a,b,obs)), "integer domain")
    diff = b-a
    endpoint = np.where(k,obs,np.where(diff>=0,lo,hi))
    return int(diff@(2*endpoint-a-b))


def propose(g,alt,draft,codec):
    decisions = {key:[] for key in METHODS}
    record = {}
    for j,old in enumerate(g["base"]):
        m = g["t"]["payloads"][j]["mode_index"]
        if m==0:
            for key in METHODS:
                decisions[key].append(draft[0] if key=="copy" else old)
            continue
        x = decode(m,old)
        obs = decode(m,draft[m])
        k = known(m)
        lo,hi = (-32768,32767) if m==2 else (0,255)
        def project(v):
            return np.where(k,obs,v)
        def encode(v):
            if m==2:
                raw = old[:44]+v.astype("<i2").tobytes()
            else:
                raw = codec.emit(m,(v/127.5-1).tolist())
            check(codec.decode(m,raw)[0] and np.array_equal(decode(m,raw),v),"projection roundtrip")
            return raw
        decisions["base"].append(old)
        decisions["copy"].append(draft[m])
        px = project(x)
        decisions["projected"].append(encode(px))
        for name,vals in alt.items():
            z = decode(m,vals[j])
            for projected in (False,True):
                key = ("projected_" if projected else "")+name
                a,b = (px,project(z)) if projected else (x,z)
                lower = improvement(a,b,obs,k,lo,hi)
                take = lower>0
                check(not projected or not take,"unrestricted target includes incumbent")
                check(not take or g["tags"][j] is not None,"observed first refresh")
                decisions[key].append(encode(b) if take else decisions["projected" if projected else "base"][j])
                if g["tags"][j] is not None:
                    record[key,j] = (m,lower,take)
        record["projected",j] = (m,improvement(x,px,obs,k,lo,hi),not np.array_equal(x,px))
    return decisions,record


def verify(g,choices,table,y):
    results = {}
    values = {}
    for name,outputs in choices.items():
        q = []
        for j,raw in enumerate(outputs):
            m = g["t"]["payloads"][j]["mode_index"]
            x = decode(m,raw)
            check(x is not None and (m or bool(x)),"complete")
            values[name,j] = x
            q.append(quality(m,x,y[m]))
        rows = []
        for n in range(73):
            a = [q[i] for i in g["leaves"][n]["state"]["payload_cache"]]
            rows.append(dict(q=a,gross={0:sum(a)/8+min(a)/2},valid=True,text=True,mass=g["mass"][n]))
        results[name] = dict(counted=measure(rows,0,law(rows)),immediate=measure(rows,0,{0:1.}))
    for (name,j),(m,lb,taken) in table.items():
        base = "projected" if name.startswith("projected_") else "base"
        x = values[base,j]-y[m]
        z = values[name,j]-y[m]
        gain = int(x@x-z@z)
        check(gain>=max(0,lb),"lower bound violation")
        if name=="projected":
            check(gain==lb,"known-coordinate equality")
        if not taken:
            check(gain==0,"frozen")
    return results


def study(case,bank,offline,trained,report,out,original=None):
    from lazy_check import load_model
    from stage_select import PROFILES, layout, updated, proposals
    os.umask(0o077)
    start = time.monotonic()
    out.mkdir(mode=0o700)
    model,features,guard = load_model(case,out,original)
    import neural_media_codecs as codec
    ref = json.loads(report.read_bytes())
    check(ref["checkpoint"]==AFTER,"model identity")
    data = zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK)))
    packets = json.loads(bound(data.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    def fetch(i,key):
        return [bound(data.read(p["name"]),p["sha256"]) for p in packets[i][key]]
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"old control")
    decoders = {k:updated(model,bound((trained/(k+".words")).read_bytes(),ref["fit"][k]["sha256"]))
                for k in PROFILES}
    plans = []
    for i in range(16):
        g = layout(full.read(f"11_{i:02d}.zip"))
        draft = fetch(i,"inputs")
        alt = {n:proposals(g,decoder) for n,decoder in decoders.items()}
        choices,table = propose(g,alt,draft,codec)
        plans.append((g,draft,choices,table))
    guard()
    write(out/"decisions.json",dump([{k:[sha(x) for x in v] for k,v in choices.items()}
                                     for _,_,choices,_ in plans]))
    ready = time.monotonic()-start
    scores,counts,verified = {},{},0
    for i,(g,draft,choices,records) in enumerate(plans):
        targets = [decode(m,b) for m,b in enumerate(fetch(i,"targets"))]
        for m in (1,2,3):
            k = known(m)
            check(np.array_equal(decode(m,draft[m])[k],targets[m][k]),"mask assumption")
            verified += int(k.sum())
        scores[i] = verify(g,choices,records,targets)
        counts[i] = {key:Counter((m,take) for (s,j),(m,lb,take) in records.items() if s==key)
                     for key in METHODS[1:-1]}
    result = {}
    for label,cases in [("train",TRAIN),("evaluation",EVAL)]:
        group = {}
        for law_name in ("counted","immediate"):
            rows = {s:[scores[i][s][law_name] for i in cases] for s in METHODS}
            group[law_name] = dict(metrics={k:summary(v) for k,v in rows.items()},
                                  versus_base={k:paired(rows["base"],rows[k]) for k in METHODS[1:4]})
        group["gates"] = {key:dict(accepted=[sum(counts[i][key][m,True] for i in cases)
                                              for m in (1,2,3)],
                                   checked=sum(sum(counts[i][key].values()) for i in cases))
                          for key in METHODS[1:-1]}
        result[label] = group
    return dict(checked_coordinates=verified,checks=sum(len(t) for g,d,c,t in plans),
                proposal_and_serialization_s=ready,elapsed_s=time.monotonic()-start,**result)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","bank","offline","trained","report","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = study(a.case,a.bank,a.offline,a.trained,a.report,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
