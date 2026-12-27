"""Finite-population exact decomposition for the already reported transfer."""
import base64
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

import numpy as np

from cross import BASES, HERE, Q
from cross_groups import verify
from writers import ensure

PIN = "28133570a5ae375c35810c3834783aa2cfb8b5493dba44d85ceab52331a37498"


def native(n,s,q,k):
    gap = s*Q-n*q
    d = (abs(gap)+(n+k-1)//2)//(n+k)
    return q+(d if gap>=0 else -d)


def gain(n,s,m,z,q):
    a,b = (native(n,s,q,k) for k in (16,8))
    return (b-a)*(2*z*Q-m*(a+b))


def term(n,s,m,z,q,N,S):
    ref = F(S,N)
    d = ref-F(q,Q)
    a,b = (F(n,n+k) for k in (16,8))
    v = ref*(1-ref)*F(N-n,n*(N-1)) if N>1 else F(0)
    stable = m*(b-a)*(2-a-b)*d*d
    variance = -m*(b-a)*(a+b)*v
    shift = 2*(b-a)*d*(z-m*ref)
    num = weight = 0
    for x in range(max(0,n+S-N),min(n,S)+1):
        w = comb(S,x)*comb(N-S,n-x)
        weight += w
        num += w*gain(n,x,m,z,q)
    ensure(weight==comb(N,n),"hypergeometric normalization")
    average = F(num,weight*Q**2)
    rounding = average-stable-variance-shift
    ensure(abs(rounding)<=F(2*m,Q),"rounding bound")
    return stable,variance,shift,rounding,average,gain(n,s,m,z,q)


def analyze(n,s,m,z,q):
    # n,s,m,z are [block,group] for one base. Empty bins revert to q for both programs.
    N,S = n.sum(0),s.sum(0)
    terms = [term(*[int(a[b,h]) for a in (n,s,m,z)],int(q[h]),int(N[h]),int(S[h]))
             for b,h in zip(*np.nonzero((n>0)&(m>0)),strict=True)]
    stable,noise,shift,rounding,expected,observed = map(sum,zip(*terms,strict=True))
    ensure(stable+noise+shift+rounding==expected,"decomposition")
    ensure(int(m.sum())==10000,"size")
    obs = F(observed,Q**2*10000)
    metrics = dict(stable=stable/10000,variance=noise/10000,shift=shift/10000,
                   rounding=rounding/10000,expected=expected/10000,observed=obs,
                   residual=obs-expected/10000)
    return dict(paired_bins=len(terms),max_n=int(n.max()),uncovered_rows=int(m[n==0].sum()),
                aggregate_numerator=observed,
                exact={k:str(v) for k,v in metrics.items()},
                values={k:float(v) for k,v in metrics.items()})


def compare(report,device):
    ensure(device["data"]==PIN and device["seed"]==61224037 and "T4" in device["device"],"run")
    for name,r in report.items():
        gpu = device["results"][name]
        ensure(gpu["observed"]==r["aggregate_numerator"] and gpu["draws"]==8192,"device score")
        d = abs(gpu["mean"]-r["values"]["expected"])/gpu["mcse"]
        ensure(d<6,"check permutation implementations")
        r["absolute_mc_se"] = d


def main():
    data = (HERE/"cross_groups.bin.gz").read_bytes()
    ensure(sha256(data).hexdigest()==PIN,"wrong count matrix")
    n,s,m,z,q = verify(data,(HERE/"cross_score.json").read_bytes())
    results = {base:analyze(n[i],s[i],m[i],z[i],q) for i,base in enumerate(BASES)}
    src = (HERE/"cross_device.py").read_text().replace('"@DATA@"',repr(base64.b64encode(data).decode()))
    src = src.replace('"@PIN@"',repr(PIN))
    if sys.argv[1:2]==["pack"]:
        with Path(sys.argv[2]).open("xb") as f:
            f.write(src.encode())
    elif sys.argv[1:2]==["check"]:
        compare(results,json.loads(Path(sys.argv[2]).read_bytes()))
    print(json.dumps(dict(data=PIN,device_source=sha256(src.encode()).hexdigest(),
                          results=results),indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
