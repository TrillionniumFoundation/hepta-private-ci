"""Independent computation for the single-policy confirmatory sample.

Use the descending hinge and weighted quantile implementation from v1.
Recompute both gains from joint probabilities, with no mixture rounding.
The original policy is imported only for deterministic block regeneration.
"""
from collections import Counter
from fractions import Fraction as F
from math import ceil, floor
from pathlib import Path
import gzip
import json
import os
import sys
import time

from nine_iut_check import (require, dump, digest, Reverse, bound_stat, K, E,
                            H, DOMAIN, LAWS)

ANCHOR = "f460d9a07a0430bc767cd07121ddb8699ffdae7db153190eeede903ad4b2eb64"
REV = "c0f762c1ab326e47a6c441ceebd58af220ae4eae"
PIN = "6af7830e8308840dce14fca79af8436dffd5142b39c7ec20e9fac3000866e0db"
ACTORS = ("e6","naive_q46_b17_side")
N = 262144


def point(domain, laws):
    require(set(laws)==set(ACTORS),"scheme")
    wins = actions = 0
    knots = Counter()
    over = Counter()
    empirical = ({},{})
    for name in ACTORS:
        r = laws[name]
        sign = -1 if name=="e6" else 1
        s = int(sign==1)
        probs = Counter()
        expected = 0
        atoms = set()
        for x,t,p in r["joint"]:
            x,p = F(x),F(p)
            require(0<p<=1 and type(t) is int and 1<=t<=7 and (x,t) not in atoms,"joint")
            require(-800<=-800*x<=DOMAIN[domain],"support")
            atoms.add((x,t))
            probs[x] += p
            expected += p*t
        require(sum(probs.values())==1 and expected==F(r["calls"]),"mass/cost")
        require(sorted(probs.items())==sorted((F(x),F(y)) for x,y in r["payoff"]),"components")
        score = sum(x*p for x,p in probs.items())
        require(score==F(r["mean"]),"score")
        wins += sign*score
        actions -= sign*expected
        for x,p in probs.items():
            u = -x
            r0 = p.numerator*K//p.denominator
            empirical[s][u] = 16*r0
            if s==0:
                knots[floor(800*u+E)] += r0
            else:
                over[ceil(800*u-E)] += ceil(p*K)
    return (floor(wins*K),floor(actions*K)),knots,over,empirical


def linear(powers, B):
    # Common integer denominator for all four powers.
    a,b,c,d = powers
    q = 5*B
    return F(24*q**3*a-24*q*q*b+32*q*c-80*d,12*q**4)


class Verify(Reverse):
    def __init__(self,cohort,law):
        super().__init__(cohort,law)
        self.cubes = [0,0]
        self.fourth = [0,0]

    def add(self,data):
        super().add(data)
        for j in (0,1):
            y = sum(data[s][0][j] for s in self.names)
            self.cubes[j] += y**3
            self.fourth[j] += y**4

    def report(self):
        highs = [DOMAIN[s] for s in self.names]
        B0 = ceil(F(K*(800*self.m+sum(highs)),800))+self.m
        B1 = 6*K*self.m
        powers = list(zip(self.totals,self.squares,self.cubes,self.fourth,strict=True))
        sx,sz = (linear(p,w) for p,w in zip(powers,(B0,B1),strict=True))
        trial = []
        for k,a,b in self.hinge_sums():
            plus = (self.m*(k-self.h)+20*sum(max(0,u-k) for u in highs))*K
            minus = (self.m*(self.h-k)+20*sum(max(0,u-self.h) for u in highs))*K+self.m*(K>>19)
            B = max(plus,minus)
            require(a*a<=self.n*b<=self.n*self.n*B*B,"feasible moments")
            trial.append((bound_stat(a,b,B),k))
        sy,k = min(trial)
        return dict(pairs=self.n,law=self.law,cohort=self.cohort,eta=self.h,
                    empirical=self.empirical(),thresholds=len(trial),worst_k=k,
                    log_lower_floor=[floor(10**12*v) for v in (sx,sy,sz)],
                    linear_bounds=[str(B0),str(B1)],
                    moment_sums=[list(map(str,p)) for p in powers],
                    above=[v>7 for v in (sx,sy,sz)],risk_above=sum(v>7 for v,_ in trial))


def publication(base,copy_path):
    raw = copy_path.read_bytes()
    require(digest(raw)["sha256"]==PIN,"published bytes")
    copy = json.loads(raw)
    receipt,intent = copy["receipt"],copy["intent"]
    require(digest(dump(receipt))["sha256"]==copy["anchor"]==ANCHOR,"receipt")
    require(digest(dump(intent))==receipt["frozen"] and intent["revision"]==REV,"plan")
    require(tuple(intent["actors"])==ACTORS and intent["pairs"]==N and intent["cutoff"]==7
            and intent["blocks"]==512 and intent["redraws"]==0 and intent["retain_duplicates"]
            and intent["namespace"]=="hepta-single-528c-20261229-v2","design")
    for name,meta in intent["files"].items():
        require(digest((base/name).read_bytes())==meta,"frozen input")
    return receipt,intent


def read_run(out, path):
    receipt,plan = publication(path.resolve().parent,
                               Path(__file__).resolve().with_name("nine_single_receipt.json"))
    require((out/"receipt.json").read_bytes()==dump(receipt),"live receipt")
    require((out/"intent.json").read_bytes()==dump(plan),"live plan")
    tape = (out/"entropy.private").read_bytes()
    require(digest(tape)==receipt["tape"] and len(tape)==N*32,"single draw")
    raw = path.read_bytes()
    result = json.loads(raw)
    require(result["schema"]=="hepta.single.score.v2" and result["anchor"]==ANCHOR and result["revision"]==REV and
            result["receipt"]==receipt and result["source"]==plan["files"],"score receipt")
    require(len(result["blocks"])==512 and result["pmfs"]==8*N and result["rng_calls"]==12*N and
            result["worlds"]==2*N and result["pairs"]==N and result["active"] is False and
            result["conditional_generator_only"] is True and result["settlement"] is False,"coverage")
    return tape,plan,result,digest(raw)


def load_block(out,i,ref):
    prefix = out/("block_%03d"%i)
    m = json.loads(prefix.with_suffix(".json").read_bytes())
    data = prefix.with_suffix(".jsonl.gz").read_bytes()
    require(m==ref and m["anchor"]==ANCHOR and m["index"]==i and m["data"]==digest(data)
            and m["worlds"]==1024 and m["pmfs"]==4096,"block binding")
    return data


def recheck(out, path):
    _,_,r,pin = read_run(out,path)
    states = [Verify(c,l) for c in H for l in LAWS]
    unique = set()
    calls = 0
    for i,m in enumerate(r["blocks"]):
        lines = gzip.decompress(load_block(out,i,m)).splitlines()
        require(len(lines)==1024,"length")
        calls += m["forwards"]
        for j in range(512):
            values = {l:{} for l in LAWS}
            for pos,s in enumerate(DOMAIN):
                ob = json.loads(lines[j*2+pos])
                require((ob["index"],ob["split"])==(i*512+j,s) and
                        set(ob["laws"])==set(LAWS),"order")
                unique.add(ob["signature"])
                for l in LAWS:
                    values[l][s] = point(s,ob["laws"][l])
            for state in states:
                state.add(values[state.law])
        if (i+1)%16==0:
            print("verified",i+1,flush=True)
    require(r["forwards"]==calls and len(unique)+r["retained_duplicates"]==2*N,"counts")
    rows = [s.report() for s in states]
    result = dict(rows=rows,joint=all(all(s["above"]) for s in rows),
                  log_scale=10**12,display_scale=10**18,threshold=7)
    require(dump(result)==dump(r["comparison"]),"secondary calculation")
    return dict(summary=pin,matched=True,blocks=512,pmfs=r["pmfs"],
                risk_coordinates=sum(x["thresholds"] for x in rows),panels=6,
                calculation="descending jumps / quantile plus excess",anchor=ANCHOR)


def indices():
    # The endpoints plus a deterministic probe in each consecutive stratum.
    # When a stratum selects an endpoint, add its adjacent interior block.
    picks = {32*i+int(ANCHOR[4*i:4*i+4],16)%32 for i in range(16)}
    return sorted({0,511}|{min(510,max(1,b)) for b in picks})


def replay(root,out,path):
    import nine_single
    tape,plan,r,pin = read_run(out,path)
    matched = []
    for i in indices():
        meta = r["blocks"][i]
        raw = load_block(out,i,meta)
        new,check = nine_single.generate(root,tape,plan["namespace"],i*512,512)
        require(raw==new,"replay data")
        for field in ("worlds","pmfs","forwards"):
            require(meta[field]==check[field],"replay count")
        matched.append(i)
        print("regenerated",i,flush=True)
    return dict(summary=pin,matched=matched,worlds=len(matched)*1024,
                pmfs=len(matched)*4096,source="replay existing draw",anchor=ANCHOR)


if __name__=="__main__":
    os.umask(0o077)
    op,root,out,reported,dest = sys.argv[1:]
    before = time.monotonic()
    if op=="recheck":
        value = recheck(Path(out),Path(reported))
    elif op=="replay":
        value = replay(Path(root),Path(out),Path(reported))
    else:
        raise ValueError(op)
    value["seconds"] = time.monotonic()-before
    with Path(dest).open("xb") as f:
        f.write(dump(value))
    print(dump(value).decode(),flush=True)
