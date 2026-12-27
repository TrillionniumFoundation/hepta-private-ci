"""Exact overshoot family, Q28 envelopes and a real HIA magnitude admission test."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from quarter_bare import mapped

REF = "52075c9e6f0ee8e01348e46eefa0e8af8c03ec27b41731d6d081662ff5498503"
PIN = "d28e2a341cd6c04755e03ae49d9a7812407ee7b9c0ea0cbf5da828af5b17770e"
S,Q,H,BAD = 2**32,2**28,2**27,2**64-1
LIMITS = (4*Q,128*Q,H)
BETA,ETA = F(3,5),F(3,20)


def check(ok):
    if not ok:
        raise ValueError("curvature certificate")


def model(path):
    check(not path.is_symlink() and sha256(path.read_bytes()).hexdigest()==REF)
    spec = importlib.util.spec_from_file_location("exact_ndu",path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Gate:
    def __init__(self,folder):
        self.fds = []
        self.calls = Counter()
        self.api = mapped(folder,PIN,"curvature",self.fds)
        check(set(self.api)=={"ndu_allow","ndu_cap"})

    def run(self,key,g,k,h):
        args = (g,k,h)
        check(all(type(x)==int and 0<=x<=BAD for x in args))
        v = self.api[key](*args)
        self.calls[key] += 1
        if any(x>m for x,m in zip(args,LIMITS,strict=True)):
            check(v==BAD)
        elif key=="ndu_allow":
            check(v==int(h>0 and g*S>k*h))
        else:
            check(0<=v<=h and (v==0 or g*S>k*v))
            check(v==h or g*S<=k*(v+1))
        return v

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


def compare(gate):
    rng = random.Random(20261227)
    edge = [[0,1,m//2,m-1,m,m+1,BAD] for m in LIMITS]
    calls = Counter()
    def test(t):
        cap = gate.run("ndu_cap",*t)
        allow = gate.run("ndu_allow",*t)
        if cap==BAD:
            check(allow==BAD)
            calls["invalid"] += 1
            return
        g,k,h = t
        check(allow==int(cap==h and h>0))
        calls["valid"] += 1
        if g*S==k*h and h>0:
            check(cap<h and allow==0)
            calls["strict_ties"] += 1
    for t in product(*edge):
        test(t)
    for j in range(16384):
        test([rng.randrange(m+1) for m in LIMITS])
        test([j,32*j,H])
    return dict(calls)


def world(b,eps):
    # States have opposite intercepts and common action preference.
    drift = b/2
    preference = eps-BETA*drift
    reward = [[v-preference,v+preference] for v in (b,-b)]
    check(all(abs(x)<=F(1,5) for row in reward for x in row))
    return dict(terminal=[b,-b],initial=[F(1,2)]*2,reward=reward,
                transition=[[[F(1,4),F(3,4)],[F(3,4),F(1,4)]] for _ in range(2)],
                gamma=-ETA,beta=BETA)


def example(ref,gate,b,eps,horizon):
    w = world(b,eps)
    d = b/2
    zero = [F(0),F(0)]
    init,grad = ref.credit_gradient(zero,w,horizon,"recursive")
    check((init,grad)==ref.bellman_sensitivity(zero,w,horizon))
    # On [0,1/32], |u_j(x)| <= D_j x and 0 <= G_j x-u_j(x) <= K_j x^2.
    D = G = K = F(0)
    for _ in range(horizon):
        term = ETA*(d+D)**2
        G,D,K = eps+BETA*G,eps+BETA*D+term/32,BETA*K+term
    check(init==0 and grad==[G/2,G/2])
    g = int(Q*G)
    k = -((-2*Q*K)//1)
    check(g<=Q*G and k>=2*Q*K and 0<=g<=LIMITS[0] and 0<=k<=LIMITS[1])
    # Equal gradients give an exact normalized Q32 proposal on the diagonal.
    raw = H if G else 0
    cap = gate.run("ndu_cap",g,k,raw)
    check(gate.run("ndu_allow",g,k,cap)==int(cap>0))
    if cap<raw:
        check(gate.run("ndu_allow",g,k,cap+1)==0)
    def gain(q):
        x = F(q,S)
        u = F(0)
        for _ in range(horizon):
            u = eps*x+BETA*u-ETA*(u+d*x)**2
        check(0<=G*x-u<=K*x*x)
        check(u==ref.evaluate([x,x],w,horizon)[0])
        return u
    before,after = gain(raw),gain(cap)
    check((cap==0 and after==0) or (cap>0 and after>G*cap/(2*S)>0))
    return dict(b=str(b),epsilon=str(eps),horizon=horizon,gradient=str(G/2),
                gain_lower_q28=g,twice_penalty_upper_q28=k,
                normalized_q32=raw,safe_q32=cap,normalized_dot=float(G*raw/S),
                normalized_value=float(before),safe_value=float(after),
                reduced=cap<raw,overshoot=before<0,improved=after>0)


def main(folder,path):
    ref = model(path)
    gate = Gate(folder)
    try:
        domain = compare(gate)
        rows = [example(ref,gate,F(1,b),F(1,2**q) if q else F(0),n)
                for b,q,n in product((16,32,64),(0,14,16,18,20,22,24,26,28,31),(1,2,4,10))]
        focus = next(r for r in rows if (r["b"],r["epsilon"],r["horizon"])==("1/16","1/1048576",10))
        check(focus["normalized_dot"]>0 and focus["overshoot"] and focus["improved"])
        keys = ("overshoot","improved","reduced")
        summary = {k:sum(r[k] for r in rows) for k in keys}
        summary["unchanged"] = sum(r["safe_q32"]==0 for r in rows)
        summary["nonzero_gradient"] = sum(r["gradient"]!="0" for r in rows)
        summary["rescued"] = sum(r["improved"] and r["overshoot"] for r in rows)
        return dict(reference=REF,manifest=PIN,domains=domain,calls=dict(gate.calls),
                    examples=len(rows),summary=summary,example=focus,
                    grid_sha256=sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
                    exact=True,training=False,t5_reproduction=False)
    finally:
        gate.close()


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
