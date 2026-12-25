"""Post hoc opportunity-matched and stratum-matched controls for VETO."""
from collections import defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from circuit import digest
from evaluate import require
from paid import neighbors, vote
from veto import HERE, FILES

ARMS = ("uniform", "uncertain", "vote", "vote_first", "vote_radius", "all")


def moments(values, take):
    n = len(values)
    require(0 <= take <= n, "quota")
    if take in (0,n):
        return F(sum(values) if take else 0), F(0)
    mu = F(sum(values),n)
    spread = F(sum(x*x for x in values),n) - mu**2
    return take*mu, F(take*(n-take),n-1)*spread


def controls(rows):
    # (vote count, first-neighbor agreement, outer radius, kept, utility)
    groups = {a:defaultdict(list) for a in ARMS}
    left = sum(row[3] for row in rows)
    for v,f,r,kept,value in rows:
        for a,k in zip(ARMS,(0,v,v,(v,f),(v,r),(v,f,r)),strict=True):
            groups[a][k].append((kept,value))
    res = {}
    for arm in ARMS:
        remaining = left
        mean = var = F(0)
        for key,bucket in sorted(groups[arm].items()):
            k = min(len(bucket),remaining) if arm=="uncertain" else sum(t[0] for t in bucket)
            a,b = moments([t[1] for t in bucket],k)
            mean += a
            var += b
            remaining -= k
        require(remaining==0,"spending")
        res[arm] = (mean,var)
    actual = sum(t[3]*t[4] for t in rows)
    require(res["all"]==(actual,0),"all does not recover veto")
    return res


def read(path, io, arm, suffix):
    name = path/(arm+suffix)
    require(digest(name)==io["arms"][arm]["sha256"][0 if suffix==".order" else 2],"pin")
    return json.loads(name.read_bytes())


def main(root):
    io = json.loads((HERE/"veto_io.json").read_bytes())
    base,new,output,changed = (read(root,io,arm,ext) for ext in (".order",".out")
                               for arm in ("combined","veto"))
    totals = {a:[F(0),F(0)] for a in ARMS}
    rows_by_source = {}
    with np.load(root/"sealed.npz",allow_pickle=False) as truth, np.load(root/"visible.npz",allow_pickle=False) as data:
        for i,(name,*_) in enumerate(FILES):
            source = {a:[F(0),F(0)] for a in ARMS}
            mixed = 0
            for seed,metric in np.ndindex(32,2):
                ix = i*64+seed*2+metric
                k = f"{i}_{seed}"
                p,q,x,y = [items[ix] for items in (base,new,output,changed)]
                require(p[:2]==x[:2]==y[:2]==[k,metric] and p[:5]==q[:5],"alignment")
                require(set(q[5])<=set(p[5]), "not a subset")
                a,c,bank,labels = [data[k+s] for s in ("_a","_c","","_y")]
                ref = bank[:,:c.shape[1]]
                _,ra = neighbors(a,ref,metric)
                median = np.sort(ra)[(len(a)-1)//2]
                ids,rc = neighbors(c,ref,metric)
                low,votes = vote(labels,ids)
                require(low.tolist()==p[4],"cheap")
                actual = low.copy()
                kept = set(q[5])
                replies = truth[k]
                rows = []
                for j in p[5]:
                    gain = 16*(int(x[2][j]==replies[j])-int(low[j]==replies[j]))-1
                    if j in kept:
                        actual[j] = x[2][j]
                    rows.append((int(votes[j]),int(labels[ids[j,0]]==low[j]),
                                 int(rc[j]>median),int(j in kept),gain))
                require(actual.tolist()==y[2],"outcome")
                mixed += int(0<len(kept)<len(rows))
                for arm,(mu,var) in controls(rows).items():
                    source[arm][0] += mu
                    source[arm][1] += var
                    totals[arm][0] += mu
                    totals[arm][1] += var
            qnet = io["arms"]["veto"]["sources"][name]["score"] - io["arms"]["never"]["sources"][name]["score"]
            require(source["all"][0]==qnet,"benefit")
            rows_by_source[name] = dict(mixed=mixed, advantage={a:float(qnet-source[a][0]) for a in ARMS})
    grand = totals["all"][0]
    summary = {a:dict(expected=float(s),variance=float(var),veto_minus=float(grand-s),
                      exact_advantage=str(grand-s),exact_variance=str(var)) for a,(s,var) in totals.items()}
    u,t,v,f,r,h = [totals[a][0] for a in ARMS]
    phi_first,phi_radius = (f-v+h-r)/2,(r-v+h-f)/2
    require(phi_first+phi_radius==h-v,"attribution")
    return dict(sources=rows_by_source,totals=summary,
                attribution=dict(vote_over_uniform=float(v-u),first=float(phi_first),radius=float(phi_radius)),
                positions=io["arms"]["combined"]["total"]["rows"])


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
