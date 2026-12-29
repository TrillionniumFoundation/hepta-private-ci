"""Second implementation of the paired route analysis.

The only shared computation for the primary cross-check is decompression
and reading data. Integer hinge jumps run from high to low. The empirical
CVaR check finds a weighted quantile from the left and evaluates its excess
loss. The original proposal and actor code is used only in replay mode.
"""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from math import ceil, floor
from pathlib import Path
import gzip
import json
import os
import sys
import time

ANCHOR = "539ef6931761d9d27891ae73b34ff0e88c5947b4a8edf585448d590428062405"
REV = "6023848af2f5e98b519eecf336675cf21c1e4498"
N = 131072
K = 2**96
E = F(1,2**20)
WEIGHTS = {"e6":16, "full_mlp_adam_side":5, "naive_q46_b17_side":11}
DOMAIN = {"iid":1221,"ood":1641}
LAWS = ("learned","independent")
H = {"iid":946,"ood":896,"pooled":941}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return dict(bytes=len(data),sha256=sha256(data).hexdigest())


def dump(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def point(domain, laws):
    require(laws.keys()==WEIGHTS.keys(),"scheme")
    wins = actions = 0
    knots = Counter()
    over = Counter()
    empirical = ({},{})
    for name,mul in WEIGHTS.items():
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
        wins += sign*score*mul
        actions -= sign*expected*mul
        for x,p in probs.items():
            u = -x
            r0 = p.numerator*K//p.denominator
            empirical[s][u] = empirical[s].get(u,0)+r0*mul
            if s==0:
                knots[floor(800*u+E)] += r0
            else:
                over[ceil(800*u-E)] += -((-p.numerator*K*mul)//(16*p.denominator))
    return (floor(wins*K/16),floor(actions*K/16)),knots,over,empirical


def tail(hist, mass):
    slack = mass-sum(hist.values())
    require(0<=20*slack<mass,"tail mass")
    sorted_loss = sorted(hist)
    def cv(where):
        cum = 0
        for z in sorted_loss:
            cum += hist[z]+(slack if z==where else 0)
            if 20*cum>=19*mass:
                break
        excess = sum((v-z)*p for v,p in hist.items() if v>z)
        return z+F(20,mass)*(excess+max(0,where-z)*slack)
    return cv(sorted_loss[0]),cv(sorted_loss[-1])


def add_jump(out, a, b, da, db):
    # a+b*k changes at the next lower integer. Track the change of its
    # square including interactions with every already active hinge.
    out[0] += da
    out[1] += db
    out[2] += (2*a+da)*da
    out[3] += 2*(a*db+b*da+da*db)
    out[4] += (2*b+db)*db


def bound_stat(a, b, B):
    require(B>0,"bound")
    t = F(2,3*B)
    return t*(a-t*b)


class Reverse:
    def __init__(self, cohort, law):
        self.law = law
        self.cohort = cohort
        self.h = H[cohort]
        self.names = tuple(DOMAIN) if cohort=="pooled" else (cohort,)
        self.m = len(self.names)
        self.hi = max(DOMAIN[s] for s in self.names)
        self.start = [0]*5
        self.jumps = {}
        self.totals = [0,0]
        self.squares = [0,0]
        self.tables = (Counter(),Counter())
        self.n = 0

    def add(self, data):
        self.n += 1
        atoms = Counter()
        costs = 0
        pair = [0,0]
        for s in self.names:
            gains,p,q,table = data[s]
            for j in (0,1):
                pair[j] += gains[j]
                self.tables[j].update(table[j])
            atoms.update(p)
            excess = sum((x-self.h)*m for x,m in q.items() if x>self.h)
            costs += min(excess,K*max(DOMAIN[s]-self.h,0))
        for j,g in enumerate(pair):
            self.totals[j] += g
            self.squares[j] += g*g
        b = self.m*K
        a = -(self.h*b+(b>>19)+20*costs)
        add_jump(self.start,0,0,a,b)
        for z in sorted(atoms,reverse=True):
            mass = 20*atoms[z]
            da,db = mass*z,-mass
            add_jump(self.jumps.setdefault(z,[0]*5),a,b,da,db)
            a += da
            b += db

    def hinge_sums(self):
        a,b,c,d,e = self.start
        for k in range(self.hi,-801,-1):
            yield k,a+b*k,c+d*k+e*k*k
            if k in self.jumps:
                u,v,w,x,y = self.jumps[k]
                a,b,c,d,e = a+u,b+v,c+w,d+x,e+y

    def empirical(self):
        mass = self.n*self.m*K
        def interval(v):
            return F(v,mass),F(v+self.n*self.m,mass)
        p,q = (tail(t,mass*16) for t in self.tables)
        x,z = map(interval,self.totals)
        y = p[0]-q[1],p[1]-q[0]
        obj = tuple((100*a+25*b+c)/100 for a,b,c in zip(x,y,z,strict=True))
        return [[floor(lo*10**18),ceil(hi*10**18)] for lo,hi in (x,y,z,obj)]

    def report(self):
        highs = [DOMAIN[s] for s in self.names]
        B0 = ceil(F(K*(800*self.m+sum(highs)),800))+self.m
        B1 = 6*K*self.m
        sx,sz = (bound_stat(a,b,w) for a,b,w in zip(self.totals,self.squares,(B0,B1),strict=True))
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
                    above=[v>5 for v in (sx,sy,sz)],risk_above=sum(v>5 for v,_ in trial))


def publication(base):
    copy = json.loads((base/"nine_iut_receipt.json").read_bytes())
    raw = (base/"nine_iut_exact.json").read_bytes()
    receipt = json.loads(raw)
    require(sha256(raw).hexdigest()==ANCHOR==copy["anchor"],"original receipt")
    t = receipt["acquired_unix_ns"]
    require(copy["receipt"]==dict(receipt,acquired_unix_ns=t+45),"display metadata")
    intent = copy["intent"]
    require(digest(dump(intent))==receipt["frozen"],"intent")
    require(intent["revision"]==REV and intent["weights"]==[5,11] and
            tuple(intent["actors"])==tuple(WEIGHTS) and intent["pairs"]==N and
            intent["blocks"]==256 and intent["redraws"]==0,"commitment")
    for name,meta in intent["files"].items():
        require(digest((base/name).read_bytes())==meta,"frozen input")
    return receipt,intent


def read_run(out, path):
    receipt,plan = publication(Path(__file__).resolve().parent)
    require((out/"receipt.json").read_bytes()==dump(receipt),"live receipt")
    require((out/"intent.json").read_bytes()==dump(plan),"live plan")
    tape = (out/"entropy.private").read_bytes()
    require(digest(tape)==receipt["tape"] and len(tape)==N*32,"single draw")
    raw = path.read_bytes()
    result = json.loads(raw)
    require(result["anchor"]==ANCHOR and result["revision"]==REV and
            result["receipt"]==receipt and result["source"]==plan["files"],"score receipt")
    require(len(result["blocks"])==256 and result["pmfs"]==result["rng_calls"]==12*N and
            result["worlds"]==2*N and result["pairs"]==N and result["active"] is False and
            result["settlement"] is False,"coverage")
    return tape,plan,result,digest(raw)


def load_block(out,i,ref):
    prefix = out/("block_%03d"%i)
    m = json.loads(prefix.with_suffix(".json").read_bytes())
    data = prefix.with_suffix(".jsonl.gz").read_bytes()
    require(m==ref and m["anchor"]==ANCHOR and m["index"]==i and m["data"]==digest(data)
            and m["worlds"]==1024 and m["pmfs"]==6144,"block binding")
    return data


def recheck(out, path):
    _,_,r,pin = read_run(out,path)
    states = [Reverse(c,l) for c in H for l in LAWS]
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
                  log_scale=10**12,display_scale=10**18,threshold=5)
    require(dump(result)==dump(r["comparison"]),"secondary calculation")
    return dict(summary=pin,matched=True,blocks=256,pmfs=r["pmfs"],
                risk_coordinates=sum(x["thresholds"] for x in rows),panels=6,
                calculation="descending jumps / quantile plus excess",anchor=ANCHOR)


def indices():
    # The endpoints plus a deterministic probe in each consecutive stratum.
    return sorted({0,255}|{16*i+(int(ANCHOR[4*i:4*i+4],16)%16) for i in range(16)})


def replay(root,out,path):
    import nine_fresh
    tape,plan,r,pin = read_run(out,path)
    matched = []
    for i in indices():
        meta = r["blocks"][i]
        raw = load_block(out,i,meta)
        new,check = nine_fresh.generate(root,tape,plan["namespace"],i*512,512)
        require(raw==new,"replay data")
        for field in ("worlds","pmfs","forwards"):
            require(meta[field]==check[field],"replay count")
        matched.append(i)
        print("regenerated",i,flush=True)
    return dict(summary=pin,matched=matched,worlds=len(matched)*1024,
                pmfs=len(matched)*6144,source="replay existing draw",anchor=ANCHOR)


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
