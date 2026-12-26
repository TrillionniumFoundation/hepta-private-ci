"""Separate verifier for the prediction bank, the fixed-share trajectory and its suffix."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import fsum, log
from pathlib import Path
import struct
import sys

from share_core import HERE, Kernel, digest, encode, require

SCALE, UNIT = 16777216, 16384
INPUT = struct.Struct(">BBBHHHHHHH")
TAPE = struct.Struct(">8HQQ")
STAY = F(32761,32768)
CHANGE = F(1,32768)
SHRINK = F(SCALE, SCALE+7)


def certify(task, record, bank, work, built):
    key = task["tag"]
    def read(root,kind,identity):
        q = root/(key+"."+kind)
        require(digest(q)==identity,"source "+kind)
        return q.read_bytes()
    prior, data, answers = [read(bank,k,task["pins"][k]) for k in ("prior","inputs","answers")]
    cells = json.loads(prior)
    snap = json.loads(read(work,"cold",record["restart"]))
    raw = read(work,"raw",record["tape"])
    n = task["queries"]
    require(n*INPUT.size==len(data) and n*TAPE.size==len(raw) and n==len(answers),"shape")
    weights = [2097152]*8
    hia = Kernel(built)
    best = [log(8)]*8
    costs, losses = [], []
    payment = 0
    same, change = -log(STAY), -log(CHANGE)
    lead_vs = [0,0]
    for i,y in enumerate(answers):
        if i==n//2:
            require(snap==dict(index=i,prior=cells,weights=weights),"full checkpoint")
            # Deserialise only state carried over from the first executable.
            weights = snap["weights"]
            cells = snap["prior"]
        parent,lag,_,a,b,c,d,e,f,g = INPUT.unpack_from(data,INPUT.size*i)
        (t,s),hist = cells[parent]
        m,v = hist[lag]
        fraction = (v+F(16*(2*s+1),2*t+2))/(m+16)
        online = min(16383,max(1,int(16384*fraction+F(1,2))))
        ps = [a,b,c,d,online,e,f,g]
        num = sum(u*r for u,r in zip(weights,ps,strict=True))
        den = 16384*sum(weights)
        require(TAPE.unpack_from(raw,TAPE.size*i)==(*ps,num,den),"forecast")
        high = 2*num>=den
        payment += 1+int(high!=y)
        if y==2:
            continue
        if high != (2*f>=UNIT):
            lead_vs[int(high==y)] += 1
        actual = [p if y else UNIT-p for p in ps]
        costs.append(-log((num if y else den-num)/den))
        losses.append(((num-den*y)/den)**2)
        prev_min = min(best)
        best = [min(old+same,prev_min+change)-log(p/UNIT)
                if len(costs)>1 else old-log(p/UNIT)
                for old,p in zip(best,actual,strict=True)]
        mass = [x*r for x,r in zip(weights,actual,strict=True)]
        z = sum(mass)
        require(all(0<j<=z for j in mass), "nonzero")
        exact = [512+(16773120*j+z-1)//z for j in mass]
        if i>=n//2:
            require(hia.next(weights,ps,y)==exact,"restored native transition")
        weights = exact
        for counter in (cells[parent][0],hist[lag]):
            counter[0] += 1
            counter[1] += y
    require(sha256(encode([weights,cells])).hexdigest()==record["head"],"restored endpoint")
    paid, brier, total = record["table"]["share"]
    require(payment==paid and abs(brier-fsum(losses)) < 1e-9
            and abs(total-fsum(costs)) < 1e-9,"independent totals")
    bound = min(best)-(len(costs)-1)*log(SHRINK)
    require(total <= bound+1e-9,"path bound")
    return dict(tag=key,restored_calls=hia.calls,queries=n,losses=len(costs),
                hist_disagreements=lead_vs,log_path_bound=bound,slack=bound-total)


def show_failure(built):
    # The unique accurate expert votes below 1/2. All eight predictors stay in the accepted domain.
    half = F(1,2)
    top = (1-F(1,4096))*(half+F(1,UNIT))+F(1,32768)+F(1,SCALE)
    require(top<half,"invariance")
    native = Kernel(built)
    ps = [8191]+[8193]*7
    w = [2097152]*8
    seen = {}
    i = 0
    while tuple(w) not in seen:
        require(i<200000 and 2*w[0]<sum(w),"wrong decision")
        seen[tuple(w)] = i
        w = native.next(w,ps,0)
        i += 1
    # For zero sharing the likelihood ratio is exact. Ties choose the high side.
    first = 0
    left,right = 1,7
    while left<=right:
        first += 1
        left *= 8193
        right *= 8191
    # A separate action learner charges one bit per incorrect first choice.
    # At equality, the same high-side tie rule applies.
    penalty = 0
    while (1<<penalty) <= 7:
        penalty += 1
    return dict(invariant_ceiling=[top.numerator,top.denominator],first_repeated=i,
                transient=seen[tuple(w)],period=i-seen[tuple(w)],weight=w,
                native_calls=native.calls,zero_share_errors=first,action_errors=penalty)


def review(bank,work,built):
    results = json.loads((HERE/"share_results.json").read_bytes())
    require(digest(bank/"bank.json")==results["bank"],"bank")
    tasks = json.loads((bank/"bank.json").read_bytes())["tasks"]
    rows = [certify(t,r,bank,work,built) for t,r in zip(tasks,results["results"],strict=True)]
    require(len(rows)==16,"review scope")
    return dict(suffix_calls=sum(r["restored_calls"] for r in rows),
                min_slack=min(r["slack"] for r in rows),results=rows,
                counterexample=show_failure(built),score=digest(HERE/"share_results.json"))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(review(*map(Path,sys.argv[1:]))))
