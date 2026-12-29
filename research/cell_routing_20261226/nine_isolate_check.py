"""ABBA/BAAB process separation with the same weighted call totals."""
import json
from math import isfinite
from pathlib import Path
import sys

from nine_isolate import ACTORS,PICKS,SPLITS,ANCHOR,pin,wire,check,schedule
from nine_cost_check import read,unpack,panel,PANELS,METRICS,source

PLAN = "2dc721b272d91f3694d3d9f74b582fcc4df6ef5c"
RAW = "4f034be0a8a3b4b11eb629d878c37a4584ecf57873cc2817d3b2f5d44d4183e2"


def verify(doc,old,base):
    check(doc["plan"]==PLAN and doc["anchor"]==ANCHOR and
          doc["settlement"] is False and doc["active"] is False,"scope")
    schedule_rows = []
    check(doc["blocks"]==list(PICKS),"index")
    for j,bid in enumerate(PICKS):
        labels = schedule(j)
        for k,a in enumerate(labels):
            reverse = labels[k//2*2]==ACTORS[1]
            schedule_rows.append((bid,a,reverse))
    data = {}
    for r,(bid,a,o) in zip(doc["rows"],schedule_rows,strict=True):
        b = old["blocks"][bid]
        check((r["index"],r["label"],r["revision"])==(bid,a,old["revision"]),"schedule")
        check(r["data"]==b["data"] and r["pmfs"]*2==b["pmfs"],"binding")
        keys = sorted((s,l,a) for s in SPLITS for l in PANELS)
        performed = 0
        for v,k in zip(r["totals"],keys,strict=True):
            check(tuple(v[:3])==k and len(v)==8,"key")
            values = v[3:]
            i = (bid,o,*k)
            check(i not in data and base[i][0]==values[0],"coverage")
            check(all(type(z) in (int,float) and isfinite(z) and z>0 for z in values),"time")
            check(v[6]>=v[4] and v[7]>=v[5],"nesting")
            if k[1]=="enumerated":
                check(all(int(z)==z for z in values),"integral")
                performed += values[0]
            data[i] = values
        check(r["forwards"]==performed,"forwards")
    check(set(data)==set(base),"records")
    for (bid,o,s,l,a),v in data.items():
        check(all(x<=y for x,y in zip(v,data[bid,o,s,"enumerated",a],strict=True)),"mass")
    return data


def analyze(root):
    pair,old,prior = read(root)
    doc = source(root/"nine_isolate.json",RAW)
    check(doc["measure"]==pin((root/"nine_isolate.py").read_bytes()),"source")
    data = verify(doc,old,unpack(pair,old,prior))
    views = {}
    for mode,orders in (("both",(False,True)),("AB",(False,)),("BA",(True,))):
        views[mode] = {s:{l:panel(data,orders,(s,) if s!="pooled" else SPLITS,l)
                        for l in PANELS} for s in (*SPLITS,"pooled")}
    return dict(plan=PLAN,source=RAW,processes=len(doc["rows"]),
                pmfs=sum(r["pmfs"] for r in doc["rows"]),
                forwards=sum(r["forwards"] for r in doc["rows"]),
                columns=["calls",*METRICS],panels=views,active=False,settlement=False)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(analyze(Path(__file__).resolve().parent)))
