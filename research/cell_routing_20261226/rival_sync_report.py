"""Replay all fixed timing and accuracy decisions without re-selecting a schedule."""
import json
from statistics import median
from pathlib import Path
import sys

from massive_panel import body,require
from rival_sync import MODES,budget


def evaluate(rows):
    require(len(rows)==4,"two tasks, two placements")
    seen=set()
    grouped={}
    for x in rows:
        t=x["task"]
        p=x["placement"]
        tag=t+"_"+p
        require(t in ("A","B") and p in ("original","scheduled") and tag not in seen,"condition")
        seen.add(tag)
        d=x["modes"]
        require(set(d)==set(MODES),"methods")
        control=d["cg"]
        stats={}
        for k,v in d.items():
            a,g,w=budget(k,v["steps"])
            require(0<v["steps"]<=2048 and v["neighbor"]==a and v["global_rounds"]==g,"schedule")
            expected=[8*x["traffic"]["scalars"]*a,48*w]
            require(v["payload"]==expected and v["total"]==sum(expected),"payload")
            require(len(v["time_ns"])==9 and min(v["time_ns"])>0 and median(v["time_ns"])==v["median_ns"],
                    "ordered times")
            require(0<=v["distributed"]<2e-11 and 0<=v["residual"]<2e-11 and
                    v["safe"]=={"A":2712,"B":6000}[t] and v["min_margin"]>0,"quality")
            faster=sum(i<j for i,j in zip(v["time_ns"],control["time_ns"],strict=True))
            stats[k]=dict(faster=faster,time=faster>=7 and v["median_ns"]<control["median_ns"],
                          reductions=g<control["global_rounds"],bytes=v["total"]<control["total"],
                          speed=control["median_ns"]/v["median_ns"],relative_bytes=v["total"]/control["total"])
        grouped[tag]=stats
    for task in ("A","B"):
        require(len({x["actions"] for x in rows if x["task"]==task})==1,"placement invariance")
    return dict(groups=grouped,all_four={mode:{key:all(r[mode][key] for r in grouped.values())
                                 for key in ("time","reductions","bytes")} for mode in MODES[1:]})


def read(path):
    return [json.loads(line) for line in Path(path).read_bytes().splitlines()]


if __name__=="__main__":
    sys.stdout.buffer.write(body(evaluate(read(sys.argv[1])))+b"\n")
