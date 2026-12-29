"""Validate the two-order aggregate against the old confirmation and replay."""
from collections import defaultdict
import json
from math import fsum, isfinite, isclose
from pathlib import Path
import sys

from nine_cost import (PICKS, ACTORS, SPLITS, LAWS, BLOCK, PLAN, ANCHOR,
                       check, pin, wire)

METRICS = ("predict_cpu_ns","predict_wall_ns","callback_cpu_ns","callback_wall_ns")
PANELS = (*LAWS,"enumerated")
OLD = "0a1c0d53f94f35791f44273b6ede94ff97188881f4cf125b50c7e3ff32f6dc06"
REPLAY = "e92f22e868dfd2c0f67d295a90f1a271c7b09c9f5aca04a3a30d78939abd7448"
COST = "1d83ec88c1357156535ce7683c6fc91334fda76b6f14f7d1fc501bd305ac2915"


def source(path,digest):
    b = path.read_bytes()
    check(pin(b)["sha256"]==digest,"file")
    return json.loads(b)


def read(root):
    old = source(root/"nine_single_result.json",OLD)
    replay = source(root/"nine_single_replay.json",REPLAY)
    doc = source(root/"nine_cost.json",COST)
    check(pin((root/"nine_cost.py").read_bytes())==doc["measure"],"code")
    return doc,old,replay


def unpack(doc,old,replay):
    check(doc["anchor"]==old["anchor"]==replay["anchor"]==ANCHOR and
          doc["revision"]==old["revision"] and doc["plan"]==PLAN and
          doc["settlement"] is False and doc["active"] is False,"scope")
    check(doc["columns"]==["split","law","label","calls",*METRICS],"columns")
    check(doc["blocks"]==replay["matched"]==list(PICKS),"indices")
    schedule = [(bid,o) for j,bid in enumerate(PICKS)
                for o in ((False,True) if j%2==0 else (True,False))]
    keys = sorted((s,l,a) for s in SPLITS for l in PANELS for a in ACTORS)
    data = {}
    for r,(bid,o) in zip(doc["rows"],schedule,strict=True):
        b = old["blocks"][bid]
        check(r["index"]==b["index"]==bid and r["reverse"] is o,"order")
        check(r["data"]==b["data"] and r["forwards"]==b["forwards"] and
              b["anchor"]==ANCHOR and b["worlds"]==2*BLOCK and b["pmfs"]==8*BLOCK,"replay")
        total = 0
        for row,k in zip(r["totals"],keys,strict=True):
            check(len(row)==8 and tuple(row[:3])==k,"coordinate")
            v = row[3:]
            check(all(type(x) in (int,float) and isfinite(x) and x>0 for x in v),"values")
            check(v[3]>=v[1] and v[4]>=v[2],"timer nesting")
            check(v[0]>=BLOCK,"roots")
            if k[1]=="enumerated":
                check(all(int(x)==x for x in v),"counts")
                total += int(v[0])
            else:
                check(v[0]<=7*BLOCK,"horizon")
            data[bid,o,*k] = v
        check(total==r["forwards"],"forwards")
    for (bid,o,s,l,a),v in data.items():
        check(v[0]==data[bid,not o,s,l,a][0],"order changed calls")
        check(all(x<=y for x,y in zip(v,data[bid,o,s,"enumerated",a],strict=True)),
              "occupancy")
    return data


def ratio(e,c):
    b = e[0]/c[0]
    costs = {}
    for j,k in enumerate(METRICS,1):
        u = (c[j]/c[0])/(e[j]/e[0])
        t = c[j]/e[j]
        check(isclose(t,u/b,rel_tol=1e-14),"ratio")
        costs[k] = dict(per_call=u,total=t)
    return dict(break_even=b,cost=costs)


def panel(data,orders,splits,law):
    def sumover(blocks):
        return [[fsum(data[b,o,s,law,a][j] for b in blocks for o in orders for s in splits)
                 for j in range(5)] for a in ACTORS]
    e,c = sumover(PICKS)
    summary = ratio(e,c)
    summary["totals"] = dict(zip(ACTORS,(e,c),strict=True))
    chunks = [sumover([i]) for i in PICKS]
    for j,k in enumerate(METRICS,1):
        r = [y[j]/x[j] for x,y in chunks]
        leave = [(c[j]-y[j])/(e[j]-x[j]) for x,y in chunks]
        summary["cost"][k].update(wins=sum(x<1 for x in r),
            worst=max(r),best=min(r),omit_one=[min(leave),max(leave)])
    summary["blocks_lower_calls"] = sum(y[0]<x[0] for x,y in chunks)
    return summary


def run(root):
    data = unpack(*read(root))
    summary = {name:{s:{l:panel(data,o,(s,) if s!="pooled" else SPLITS,l)
                      for l in PANELS} for s in (*SPLITS,"pooled")}
               for name,o in [("forward",(False,)),("reverse",(True,)),("both",(False,True))]}
    return dict(aggregate=COST,old=OLD,replay=REPLAY,paired_blocks=len(PICKS),
                unique_worlds=2*BLOCK*len(PICKS),pmfs_checked=16*BLOCK*len(PICKS),
                forwards=int(fsum(v[0] for k,v in data.items() if k[3]=="enumerated")),
                vector=["calls",*METRICS],panels=summary,settlement=False,active=False)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(__file__).resolve().parent)))
