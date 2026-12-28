"""Reassemble both full timer records and charge the same trace under two dispatchers."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

from lineage_cost import METRICS,STAGES,expected
from lineage_source import check,digest,wire

MODES="EPLDJK"
ROWS=("EPKLJD","PLEDKJ","LDPJEK","DJLKPE","JKDELP","KEJPDL")


def reassemble(folder,host):
    def load(name):
        data=(folder/f"split_{host}_{name}.json").read_bytes()
        obj=json.loads(data)
        check(data==wire(obj))
        return obj
    base=load("meta")
    identity=base.pop("record")
    chunks=[load(i) for i in range(3)]
    check(all(len(c)==24 for c in chunks))
    base["runs"]=sum(chunks,[])
    check(digest(base)==identity)
    return base,identity


def paired(rows,control):
    out={}
    for key in (*METRICS,"work_ns","load_ns","update_ns"):
        r=[Fraction(x[key],y[key]) for x,y in zip(rows,control,strict=True)]
        out[key]=dict(low=float(min(r)),median=float(median(r)),high=float(max(r)),
                      wins=sum(v<1 for v in r),within=median(r)<=1)
    out["within"]=all(out[k]["within"] for k in METRICS)
    return out


def summarize(meta,known,manifest):
    check(len(ROWS)==len(MODES))
    check(all(set(c)==set(MODES) for c in zip(*ROWS,strict=True)))
    check({(i,j) for i in MODES for j in MODES if i!=j}==
          {p for row in ROWS for p in zip(row,row[1:])})
    check(set(meta["results"])==set(MODES))
    for k,r in meta["results"].items():
        check(r["mode"]==k and r["manifest"]==manifest)
        check(r["seals"]==known["E" if k in ("E","D") else "new"])
    check("".join(k for k,_ in meta["runs"])=="".join((*ROWS,*reversed(ROWS))))
    runs={k:[] for k in MODES}
    for k,r in meta["runs"]:
        ticks=r["timing"]
        check(set(ticks)==set(known["E"])|{"load"})
        for tag in known["E"]:
            check(set(ticks[tag])==set(STAGES))
        one=dict(cpu_us=r["user"]+r["system"],wall_ns=r["wall"],
                 peak_kib=r["peak"],load_ns=ticks["load"][0])
        for name in STAGES:
            one[name+"_ns"]=sum(ticks[t][name][0] for t in known["E"])
        one["work_ns"]=sum(one[name+"_ns"] for name in STAGES)
        check(all(type(v) is int and v>0 for v in one.values()))
        check(one["load_ns"]+one["work_ns"]<=1000*(one["cpu_us"]+1))
        runs[k].append(one)
    table={}
    for k,data in runs.items():
        check(len(data)==12)
        controls=["E","D"]+(["P"] if k=="L" else ["J"] if k=="K" else [])
        table[k]=dict(median={key:median(t[key] for t in data) for key in data[0]},
                      relative={x:paired(data,runs[x]) for x in controls})
    return table


def run(ab,c,pin,score,folder):
    check(sha256(pin.read_bytes()).hexdigest()=="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5")
    check(sha256(score.read_bytes()).hexdigest()=="7f30161341df3da02d95f0a4d8a2fd29a959c6af218ad03764b7263db669bd85")
    plan=json.loads(pin.read_bytes())
    scores=json.loads(score.read_bytes())
    rows=expected(ab,c,plan,scores)
    check(digest(rows)=="fea627345d649b1896370ff4602e8d05b13aaf9da9484e523c1e9a5ba0d9fe4f")
    manifest=digest([plan["manifest"],scores["manifest"]])
    hashes={}
    machines={}
    for host in ("r","p"):
        raw,hashes[host]=reassemble(folder,host)
        machines[host]=summarize(raw,rows,manifest)
    passed={b:[k for k in "PLJK" if all(m[k]["relative"][b]["within"] for m in machines.values())]
            for b in ("E","D")}
    return dict(passed=passed,sources=hashes,machines=machines,observations=digest(rows))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
