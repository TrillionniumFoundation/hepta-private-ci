"""Offline comparison, using every completed non-overlapping window on the five old groups."""
from collections import Counter
import json
from pathlib import Path
import sys

from cause_sources import MODE,records
from episode_fit import GROUPS,PRICE,episodes
from priced_audit import solve
from priced_supervise import expected
from sense_prepare import HERE,check,digest
from station_data import START,basis
from transfer_stream import members
from withheld_complete import solve as binary
from year_clock import outcome


def streams(mode,repo):
    entries = records(mode,repo) if mode==MODE else members(mode,repo)
    for m,x in entries:
        scale = basis(x[:START])
        rows = []
        for t in range(START,len(x)-15,17):
            rows.append([outcome(*x[i-1:i+2],scale)[2] for i in range(t,t+16,2)])
        check([(tuple(int(v>0) for v in row[:7]),row[-1],1) for row in rows]==episodes(x),"same tasks")
        yield m["oid"],rows


def results(gains):
    n = Counter()
    for g in gains:
        for k in range(4):
            v = g[:3+k]+g[-2:]
            old = binary(tuple(int(y>0) for y in v))
            ref = solve(v)
            _,trace = expected(v)
            check(all(ref[a]==trace[a] for a in trace),"signed means")
            p = "k"+str(k)+"_"
            a,b = old["recovered"][-1],ref["recovered"][-1]
            check(old["adopted"][0]==ref["adopted"][0],"first update")
            n[p+"n"] += 1
            n[p+"old"] += a*g[-1]-k*PRICE
            n[p+"new"] += b*g[-1]-k*PRICE
            n[p+"first"] += ref["adopted"][0]
            n[p+"both"] += int(all(ref["adopted"]))
            n[p+"both_old"] += int(all(old["adopted"]))
            n[p+"tie"] += int(g[-2]==0)
            n[p+"changed"] += int(a!=b)
            n[p+"better"] += int((b-a)*g[-1]>0)
            n[p+"worse"] += int((b-a)*g[-1]<0)
            if a!=b:
                category = "zero" if g[-2]==0 else "nonzero"
                n[p+category+"_gap"] += (b-a)*g[-1]
    return n


def run(repo):
    prior = json.loads((HERE/"episode_fit.json").read_bytes())["folds"]
    total = Counter()
    summaries = {}
    for k in GROUPS:
        merges = Counter()
        vals = []
        for (oid,rows),before in zip(streams(k,repo),prior[k]["files"],strict=True):
            q = results(rows)
            check(oid==before["oid"] and len(rows)==before["n"],"corpus")
            for j in (0,3):
                check(q[f"k{j}_old"]==before["policies"]["table"+str(j)][0],"unchanged comparator")
            for j in range(4):
                p = f"k{j}_"
                check(q[p+"new"]-q[p+"old"]==q[p+"nonzero_gap"]+q[p+"zero_gap"],"ties")
                if j==0:
                    check(q[p+"both_old"]==0,"binary obstruction")
            merges.update(q)
            vals.append([oid]+[q[f"k{i}_new"]-q[f"k{i}_old"] for i in range(4)])
        summaries[k] = dict(counts=merges,changes=vals)
        total.update(merges)
    return dict(domains=summaries,total=total,
                source={k:digest(HERE/k) for k in ("episode_fit.json","priced_audit.py",
                  "priced_supervise.py","priced_transfer.py","withheld_complete.py")})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
