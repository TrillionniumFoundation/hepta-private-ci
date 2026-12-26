"""Exact multinomial rejection mass. Log likelihood is only a locator for integer comparisons."""
from dataclasses import dataclass
from fractions import Fraction as F
from math import comb,log,prod

import numpy as np

from . import project as x

p,check = x.a.p,x.check


@dataclass(frozen=True)
class Result:
    critical:tuple
    randomized:F
    strict:F
    risk:F
    tied_risk:F
    share:F

    def report(self):
        return dict(critical=self.critical,power=p.decimal(self.randomized),strict=p.decimal(self.strict),
                    strict_risk=p.decimal(self.risk),boundary_risk=p.decimal(self.tied_risk),
                    critical_probability=p.decimal(self.share))


def complete(counts,a,b,d,e):
    check(0<=a<p.RISK<=a+b)
    phi = (p.RISK-a)/b
    check(0<phi<=1 and a+phi*b==p.RISK)
    return Result(counts,d+phi*e,d,a,b,phi)


def binary(n):
    r0 = x.probabilities(x.a.Q0,x.FIRST)[0]
    r1 = x.probabilities(x.a.Q1,x.FIRST)[0]
    a = b = F(0)
    for k in range(n,-1,-1):
        u = comb(n,k)*r0**k*(1-r0)**(n-k)
        v = comb(n,k)*r1**k*(1-r1)**(n-k)
        if a+u>=p.RISK:
            return complete((k,n-k),a,u,b,v)
        a += u
        b += v
    raise ArithmeticError("empty binary region")


def groups(n,extra,head=(),coefficient=1):
    if extra==0:
        yield head,n,coefficient
    else:
        for v in range(n+1):
            yield from groups(n-v,extra-1,(*head,v),coefficient*comb(n,v))


def powers(values,n):
    return tuple(tuple(w**j for j in range(n+1)) for w in values)


def partial(pow_table,head,c):
    return pow_table[-1][c]*prod(pow_table[j][v] for j,v in enumerate(head))


def cutoff_bound(n,weights,null,den):
    # The combined probability of c <= m is already >= alpha at a minimal m.
    # Hence the true critical rank is no smaller than that slice's minimum score.
    total = 0
    for c in range(n+1):
        total += comb(n,c)*null[-1]**c*(den-null[-1])**(n-c)
        if total*p.RISK.denominator>=p.RISK.numerator*den**n:
            limit = weights[-2]**(n-c)*weights[-1]**c
            return max(j for j in range(n+1) if weights[0]**(n-j)*weights[-1]**j>=limit)
    raise ArithmeticError("invalid count bound")


def tails(n,a,b):
    # For fixed remaining t slots, sum exact weights over at least k first symbols.
    result = []
    for t in range(n+1):
        tail = [0]*(t+2)
        for k in range(t,-1,-1):
            tail[k] = tail[k+1]+comb(t,k)*a**k*b**(t-k)
        check(tail[0]==(a+b)**t)
        result.append(tail)
    return result


class Frontier:
    def __init__(self,n,mode):
        self.n = n
        null = x.probabilities(x.a.Q0,mode)
        alt = x.probabilities(x.a.Q1,mode)
        check(len(null) in (4,5))
        (u,d0),(v,d1) = p.integers(null),p.integers(alt)
        ratios = [b/a for a,b in zip(null,alt,strict=True)]
        w,_ = p.integers(ratios)
        check(all(a>b>0 for a,b in zip(w,w[1:])))
        self.d0,self.d1 = d0**n,d1**n
        self.limit = cutoff_bound(n,w,u,d0)
        self.up,self.vp,self.wp = (powers(z,n) for z in (u,v,w))
        self.ut,self.vt = (tails(n,*z[-3:-1]) for z in (u,v))
        self.extra = len(w)-3
        self.log_weights = tuple(log(v) for v in ratios)
        self.probabilities = null
        self.conditional = float(null[-3]/(null[-3]+null[-2]))

    def rows(self):
        for c in range(self.limit+1):
            for head,t,m in groups(self.n-c,self.extra):
                yield c,head,t,m*comb(self.n,c)

    def suggest(self):
        # A double precision proposal cannot certify acceptance. verify() always recounts.
        n = self.n
        conditional = np.zeros((n+1,n+2))
        q = self.conditional
        for t in range(n+1):
            for k in range(t,-1,-1):
                conditional[t,k] = conditional[t,k+1]+comb(t,k)*q**k*(1-q)**(t-k)
        ratios = self.log_weights
        null = list(map(float,self.probabilities))
        step = ratios[-3]-ratios[-2]
        entries,logs,weights = [],[],[]
        for c,h,t,m in self.rows():
            entries.append((c,h,t))
            logs.append(c*ratios[-1]+sum(k*ratios[j] for j,k in enumerate(h))+t*ratios[-2])
            weights.append(m*null[-1]**c*(null[-3]+null[-2])**t*prod(null[j]**v for j,v in enumerate(h)))
        t = np.array([r[2] for r in entries])
        a = np.array(logs)
        mix = np.array(weights)
        low,high = min(logs)-1,n*ratios[0]+1
        for _ in range(61):
            mid = (low+high)/2
            k = np.clip(np.ceil((mid-a)/step).astype(np.int64),0,t+1)
            if (conditional[t,k]*mix).sum()>=float(p.RISK):
                low = mid
            else:
                high = mid
        cut = np.clip(np.rint((low-a)/step).astype(np.int64),0,t)
        i = int(np.argmin(abs(a+cut*step-low)))
        c,head,total = entries[i]
        k = int(cut[i])
        return (*head,k,total-k,c)

    def verify(self,guess):
        score = prod(w[k] for w,k in zip(self.wp,guess,strict=True))
        normal0 = normal1 = ties0 = ties1 = 0
        count = 0
        for c,head,t,m in self.rows():
            count += 1
            root = partial(self.wp,head,c)
            def rank(k):
                return root*self.wp[-3][k]*self.wp[-2][t-k]
            if rank(t)<score:
                continue
            # First k in the suffix whose integer rank is at least the critical rank.
            lo,hi = -1,t
            while lo+1<hi:
                j = (lo+hi)//2
                if rank(j)<score:
                    lo = j
                else:
                    hi = j
            tie = int(rank(hi)==score)
            i = hi+tie
            f0,f1 = m*partial(self.up,head,c),m*partial(self.vp,head,c)
            normal0 += f0*self.ut[t][i]
            normal1 += f1*self.vt[t][i]
            if tie:
                ties0 += f0*(self.ut[t][hi]-self.ut[t][i])
                ties1 += f1*(self.vt[t][hi]-self.vt[t][i])
        # The omitted c slices must be entirely below the returned threshold.
        after = self.limit+1
        if after<=self.n:
            check(self.wp[-1][after]*self.wp[0][self.n-after]<score)
        check(count>0)
        return complete(guess,F(normal0,self.d0),F(ties0,self.d0),F(normal1,self.d1),F(ties1,self.d1))


def solve(n,mode):
    if mode==x.FIRST:
        return binary(n)
    selector = Frontier(n,mode)
    return selector.verify(selector.suggest())
