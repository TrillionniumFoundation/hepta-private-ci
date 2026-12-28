"""Verify the frozen deployment, paid GEPA path and matched per-implementation costs."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

from lineage_source import GEN,SITES,check,digest,events,wire
from lineage_rule import fit,output,predict

SEQUENCE="EPVHPHEVHVPEVEHPVEHPHVPEPHEVEPVH"
METRICS=("cpu_us","wall_ns","peak_kib")
STAGES=("fit","query","update","output")


def expected(ab,c,plan,scores):
    entries={"E":{},"new":{}}
    for site in SITES:
        for g in GEN:
            record=plan["track"][site][g-1]
            phase=events(ab,site,g,c)
            model=fit(phase["A"])
            sel=record["selection"]
            for method in entries:
                seq=[]
                for i,day in enumerate(phase["C"]):
                    for h,b,x,z,y in day:
                        row=output(predict(model,(h,b,x,z)),x,z,sel["used"])
                        seq.append([i,h,b,x,z,row[method]])
                carry=digest([sel["successor"],sel["state"]]) if method=="new" else None
                entries[method][site+str(g)]=dict(trace=digest(record["gepa"]),query_labels=record["paid"]["reads"],
                    used=sel["used"][method],transfer=carry,n=len(seq),forecast=digest(seq),
                    loss=scores["site"][site][str(g)]["loss"][method])
    return entries


def measure(meta,known,manifest):
    check(set(meta["results"])==set("EPVH"))
    for mode,r in meta["results"].items():
        check(r["mode"]==mode and r["manifest"]==manifest)
        check(r["seals"]==known["E" if mode=="E" else "new"])
    check("".join(mode for mode,t in meta["runs"])==SEQUENCE)
    panels={k:[] for k in "EPVH"}
    for mode,meter in meta["runs"]:
        stage=meter["timing"]
        check(set(stage)==set(known["E"])|{"load"})
        totals=dict(cpu_us=meter["user"]+meter["system"],wall_ns=meter["wall"],
                    peak_kib=meter["peak"])
        check(min(totals.values())>0)
        totals["load_ns"]=stage["load"][0]
        for k in STAGES:
            totals[k+"_ns"]=sum(stage[t][k][0] for t in known["E"])
        totals["work_ns"]=sum(totals[k+"_ns"] for k in STAGES)
        check(0<totals["work_ns"]+totals["load_ns"]<=totals["cpu_us"]*1000+1000)
        panels[mode].append(totals)
    summary={}
    for k,rows in panels.items():
        check(len(rows)==8)
        summary[k]={"median":{name:median(t[name] for t in rows) for name in rows[0]},"ratio":{}}
        ok=True
        for name in (*METRICS,"work_ns"):
            sample=[Fraction(t[name],b[name]) for t,b in zip(rows,panels["E"],strict=True)]
            summary[k]["ratio"][name]=dict(low=float(min(sample)),median=float(median(sample)),
                                          high=float(max(sample)),wins=sum(x<1 for x in sample))
            if name in METRICS:
                ok=ok and median(sample)<=1
        summary[k]["within"]=ok
    return summary


def run(ab,c,pin,score,times):
    check(sha256(pin.read_bytes()).hexdigest()=="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5")
    check(sha256(score.read_bytes()).hexdigest()=="7f30161341df3da02d95f0a4d8a2fd29a959c6af218ad03764b7263db669bd85")
    plan=json.loads(pin.read_bytes())
    scores=json.loads(score.read_bytes())
    expected_rows=expected(ab,c,plan,scores)
    check(len(times)==2)
    manifests=digest([plan["manifest"],scores["manifest"]])
    tested=[measure(json.loads(p.read_bytes()),expected_rows,manifests) for p in times]
    return dict(observations=digest(expected_rows),machines=tested,
                matched=[k for k in "PVH" if all(v[k]["within"] for v in tested)],
                sources=[sha256(p.read_bytes()).hexdigest() for p in times])


if __name__=="__main__":
    paths=list(map(Path,sys.argv[1:]))
    sys.stdout.buffer.write(wire(run(*paths[:4],paths[4:])))
