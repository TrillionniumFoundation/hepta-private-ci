"""Independent cumulative counts, exact gate thresholds and HIA bisection."""
from functools import lru_cache
from hashlib import sha256
import json
from math import comb
import os
from pathlib import Path
import sys

from catalog_prior import BETA, F, L, S, check, parameters
from quarter_bare import mapped

HERE = Path(__file__).resolve().parent
PIN = "5af08cb64b4360c70b80088dc314a235db6bfc9d46983e836921259cdfe0d6f2"
RISK = "f99b2e10104c204d79868dc0341487822c8c8e9e6ef07d8088d543a1a9dca069"
M = 3**32
N = 3**12
BAD = 2**64-1
D = [1,1,128,64,32]
W = 2**216
EPS = 10**12


def prefixes():
    rows = []
    for a in range(33):
        t = [0]
        for b in range(33-a):
            t.append(t[-1]+comb(32,a)*comb(32-a,b))
        rows.append(t)
    check(sum(t[-1] for t in rows)==M)
    return rows


ROWS = prefixes()


def below(values,bound):
    # At fixed a, the affine loss predicate in b is a prefix or suffix.
    x,y,z = values
    if y<z:
        y,z = z,y
    slope = y-z
    n = 0
    base = bound-32*z
    for row in ROWS:
        if base>=0:
            if slope==0 or base>=(len(row)-2)*slope:
                n += row[-1]
            else:
                n += row[base//slope+1]
        base -= x-z
    return n


def measure(lo,hi):
    lost = below(hi,-1)
    check(lost==below(lo,0))
    bad = sum(i<0 for i in hi)
    check(bad==sum(i<=0 for i in lo))
    return lost,bad


def allowed(n,b,mode):
    if mode==0:
        return 100*(M-n)**2>=99*M*M
    if mode==1:
        return 200*n<=M
    d = D[mode]
    return 200*(3*(d-1)*n+b*M)<=3*d*M


def exercise(gate,mid):
    tests = invalid = 0
    for mode in range(5):
        for b in range(4):
            lo,hi = -1,M
            while lo<hi:
                m = (lo+hi+1)//2
                if allowed(m,b,mode):
                    lo = m
                else:
                    hi = m-1
            for n in sorted({0,1,lo-1,lo,lo+1,M-1,M}):
                if 0<=n<=M:
                    check(gate(n,b,mode)==int(allowed(n,b,mode)))
                    tests += 1
    for x in (0,M,M+1,BAD):
        for y in (0,3,4,BAD):
            for z in (0,4,5,BAD):
                if x>M or y>3 or z>4:
                    check(gate(x,y,z)==BAD)
                    invalid += 1
    points = (0,1,2,L,2*L-1,2*L,2*L+1,BAD)
    for x in points:
        for y in points:
            if x<=y<=2*L:
                check(mid(x,y)==(x+y+1)//2)
                tests += 1
            else:
                check(mid(x,y)==BAD)
                invalid += 1
    return tests,invalid


def table(spec):
    r,den,gamma = spec["r"],spec["den"],spec["gamma"]
    def raw(x):
        p = x*W
        check(p.denominator==1)
        return int(p)
    coeffs = [tuple(map(raw,parameters(r,den,j))) for j in (-1,0,1)]
    b = raw(BETA)*W
    g = raw(F.from_float(gamma))
    @lru_cache(None)
    def values(x):
        check(-L<=x<=L)
        out = []
        for rm,rp,tm,tp in coeffs:
            c,t = divmod((S-x)*rm+(S+x)*rp,2*S)
            f,u = divmod((2*S-x)*tm+(2*S+x)*tp,4*S)
            check(t==u==0)
            p = q = f
            for _ in range(10):
                check(-W<=p<=q<=W)
                p = c+((p*(b+g*p))>>432)
                q = c-((-q*(b+g*q))>>432)
            out.append((p,q))
        return tuple(out)
    def best(w):
        def score(x):
            vals = values(x)
            return tuple(sum(m*v[i] for m,v in zip(w,vals,strict=True)) for i in (0,1))
        l,h = -L,L
        while l<h:
            m = (l+h)//2
            here,nxt = score(m),score(m+1)
            if here[1]<nxt[0]:
                l = m+1
            else:
                check(nxt[1]<here[0])
                h = m
        check(-L<l<L and all(score(l+j)[1]<score(l)[0] for j in (-1,1)))
        return l
    return values,best


def joint(n,b,k):
    if k==0:
        return M*M-(M-n)**2,M*M
    if k==1:
        return min(2*n,M),M
    d = D[k]
    return min(2*((d-1)*n+b*(M//3)),d*M),d*M


def study(spec,gate,mid):
    value,best = table(spec)
    target = best((1,1,1))
    designs = [dict(changed=0,above=0,calls=0,divides=0,worst=0,total=0,
                    denomin=joint(0,0,k)[1],low=0,high=0,
                    old_unsafe=0,transcript=[]) for k in range(5)]
    total = wins = 0
    for i in range(13):
        for j in range(13-i):
            w = (i,j,12-i-j)
            reps = comb(12,i)*comb(12-i,j)
            total += reps
            old = best(w)
            v0 = value(old)
            span = abs(target-old)
            direction = 1 if old<target else -1
            @lru_cache(None)
            def sample(t):
                if t==0:
                    return (0,0,0),(0,0,0),0,0
                v = value(old+t*direction)
                lo = tuple(y[0]-x[1] for y,x in zip(v,v0,strict=True))
                hi = tuple(y[1]-x[0] for y,x in zip(v,v0,strict=True))
                n,b = measure(lo,hi)
                check(b>=1 and sum(lo)>0)
                return lo,hi,n,b
            def approve(t,k):
                _,_,n,b = sample(t)
                ans = gate(n,b,k)
                check(ans==int(allowed(n,b,k)))
                designs[k]["calls"] += 1
                return ans
            for mode,row in enumerate(designs):
                l,h = 0,span
                while l<h:
                    m = mid(l,h)
                    check(m==(l+h+1)//2)
                    row["divides"] += 1
                    if approve(m,mode):
                        l = m
                    else:
                        h = m-1
                check(approve(l,mode) and (l==span or not approve(l+1,mode)))
                if mode==0:
                    original = l
                else:
                    row["old_unsafe"] += reps*(not approve(original,mode))
                    check(l<=original)
                x = old+l*direction
                row["transcript"].append([*w,old,target,x])
                if l==0:
                    continue
                lo,hi,n,b = sample(l)
                risk,d = joint(n,b,mode)
                check(risk*100<=d==row["denomin"])
                row["worst"] = max(row["worst"],risk)
                row["total"] += reps*risk
                row["changed"] += reps
                row["low"] += reps*sum(lo)
                row["high"] += reps*sum(hi)
                high = sum(lo)*EPS>3*W
                check(high or sum(hi)*EPS<3*W)
                row["above"] += reps*high
                if mode==0:
                    p = M-below(tuple(v*EPS for v in lo),32*W)
                    check(p==M-below(tuple(v*EPS for v in hi),32*W-1))
                    wins += reps*p*p
            sample.cache_clear()
    check(total==N)
    for row in designs:
        row["moves"] = sha256(json.dumps(row.pop("transcript"),separators=(",",":")).encode()).hexdigest()
        row["gain"] = [row.pop("low")*10**24//(3*W*N),-((-row.pop("high")*10**24)//(3*W*N))]
    before = spec["out"]["optimal_risk"]
    cur = designs[0]
    check(cur["moves"]==spec["moves"] and wins==int(before["bothAbove"]))
    for k,prior in dict(changed="changed",above="above",total="anyLoss",worst="maxConditionalLoss").items():
        check(cur[k]==int(before[prior]))
    check(cur["gain"]==list(map(int,before["gain"])))
    check(designs[4]["changed"]==0)
    value.cache_clear()
    return dict(r=spec["r"],den=spec["den"],gamma=spec["gamma"],modes=designs)


def run(directory):
    raw = (HERE/"catalog_risk.json").read_bytes()
    check(sha256(raw).hexdigest()==RISK)
    cases = json.loads(raw)["families"]
    check(len(cases)==24)
    handles = []
    try:
        lib = mapped(directory,PIN,"pairrisk",handles)
        args = lib["pair_gate"],lib["risk_mid"]
        tests,invalid = exercise(*args)
        out = [study(s,*args) for s in cases]
        return dict(N=N,M=M,modes=D,valid_edges=tests,invalid_edges=invalid,families=out)
    finally:
        for fd in handles:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
