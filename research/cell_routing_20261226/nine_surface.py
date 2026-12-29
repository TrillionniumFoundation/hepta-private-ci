"""Post-test development only. Reuse the completed, failed gate for design.

The trained actors stay fixed. Compute descriptive gains and variances over
the whole routing interval from two endpoint differences and their covariance.
Use independent marginal tail mixtures rather than a weighted sum of CVaRs.
"""
from collections import Counter
from fractions import Fraction as F
import gzip
import json
import math
from pathlib import Path
import sys

from nine_iut_check import (N,K,DOMAIN,LAWS,H,WEIGHTS,require,dump,
                            load_block,read_run,tail)

SUMMARY = "829667ee1582023d0fae31f73462c1c39b65320d9b8cbee6cafd3f0e05f1f94c"
GRID = 64


class Bilinear:
    def __init__(self):
        self.s = self.t = self.u = self.v = self.w = 0

    def add(self, x, y):
        self.s += x
        self.t += y
        self.u += x*x
        self.v += x*y
        self.w += y*y

    def at(self,a,b,total):
        m = a*self.s+b*self.t
        q = a*a*self.u+2*a*b*self.v+b*b*self.w
        var = F(N*q-m*m,(N-1)*total*total)
        # total includes N. var is the sample variance divided by N.
        require(var>=0,"variance")
        return float(F(m,total)),math.sqrt(float(var))


def read(path,report):
    _,_,r,pin = read_run(path,report)
    require(pin["sha256"]==SUMMARY and r["comparison"]["joint"] is False,
            "development only")
    hist = {(s,l,a):Counter() for s in DOMAIN for l in LAWS for a in WEIGHTS}
    stats = {(s,l):[Bilinear(),Bilinear()] for s in H for l in LAWS}
    for i,m in enumerate(r["blocks"]):
        lines = gzip.decompress(load_block(path,i,m)).splitlines()
        require(len(lines)==1024,"size")
        for j in range(512):
            per = {l:[] for l in LAWS}
            for pos,s in enumerate(DOMAIN):
                row = json.loads(lines[2*j+pos])
                require((row["index"],row["split"])==(512*i+j,s),"pair")
                for l in LAWS:
                    seq = []
                    for a in WEIGHTS:
                        rec = row["laws"][l][a]
                        seq.append((math.floor(F(rec["mean"])*K),math.floor(-F(rec["calls"])*K)))
                        h = hist[s,l,a]
                        for u,p in rec["payoff"]:
                            h[-F(u)] += math.floor(F(p)*K)
                    per[l].append([[seq[z][lane]-seq[0][lane] for z in (1,2)]
                                   for lane in (0,1)])
            for l,(i1,i2) in per.items():
                for lane in (0,1):
                    x,y = i1[lane]
                    z,w = i2[lane]
                    stats["iid",l][lane].add(x,y)
                    stats["ood",l][lane].add(z,w)
                    stats["pooled",l][lane].add(x+z,y+w)
        if (i+1)%32==0:
            print("development",i+1,flush=True)
    for l in LAWS:
        for a in WEIGHTS:
            hist["pooled",l,a] = hist["iid",l,a]+hist["ood",l,a]
    return stats,hist,r["comparison"]["rows"]


def analyze(path,report):
    stats,hist,ref = read(path,report)
    rows = []
    for row in ref:
        s,l = row["cohort"],row["law"]
        base = N*K*(1+(s=="pooled"))
        p,x,y = [hist[s,l,a] for a in WEIGHTS]
        parent = tail(p,base)
        grid = []
        for a in range(GRID+1):
            b = GRID-a
            (m,u),(d,v) = [z.at(a,b,base*GRID) for z in stats[s,l]]
            table = {k:a*x[k]+b*y[k] for k in x.keys()|y.keys() if a*x[k]+b*y[k]}
            lo,hi = tail(table,base*GRID)
            t = float(parent[0]-hi)
            require(0<=float(parent[1]-lo)-t<1e-15,"numeric tail width")
            if a==20:
                for value,edge in zip([m,t,d],row["empirical"][:3],strict=True):
                    require(abs(value-edge[0]/1e18)<2e-15,"frozen route")
            grid.append([m,t,d,u,v])
        rows.append(dict(cohort=s,law=l,grid=grid))
        print(s,l,len(p),len(x),len(y),flush=True)
    return dict(summary=SUMMARY,interpretation="post-test development only",
                denominator=GRID,first_actor=list(WEIGHTS)[1],pairs=N,rows=rows,
                columns=["payoff","tail","calls","payoff_sample_se","calls_sample_se"],
                certification=False,settlement=False)


if __name__=="__main__":
    d = analyze(*map(Path,sys.argv[1:3]))
    with Path(sys.argv[3]).open("xb") as f:
        f.write(dump(d))
