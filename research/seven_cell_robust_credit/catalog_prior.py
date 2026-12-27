"""Distributional Q32 optima for the T7 design. No samples or random seeds."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import product
from math import comb
import json
import sys

BETA = F.from_float(0.6)
H = 10
A = sum(BETA**j for j in range(H))
S = 1<<32
L = 3865470566
Z = (1,1,1)
TOTAL = 3**12


def check(v):
    if not v:
        raise ArithmeticError("design certificate")


def parameters(r,den,j):
    center = F(r,128)+F(j,1024)
    q = F(1,den)
    a,v = -BETA**H*q,A*q
    def binary(y):
        return F.from_float(float(y))
    rewards = tuple(binary(a*(action-center)) for action in (-1,1))
    minus,plus = (binary(v*(2*state-center)) for state in (-1,1))
    # Identify the constructor from one pair of rounded terminal values.
    estimated_center = -2*(plus+minus)/(plus-minus)
    estimated_q = (plus-minus)/(4*A)
    check(round(estimated_center*128)==r and round(1/estimated_q)==den)
    check(max(map(abs,rewards))<F(1,1024) and max(abs(minus),abs(plus))<F(1,4))
    check(plus>minus)
    return (*rewards,minus,plus)


def bounds(bits,r,den,gamma):
    W = 1<<bits
    def integer(y):
        z = y*W
        check(z.denominator==1)
        return z.numerator
    atoms = [tuple(map(integer,parameters(r,den,j))) for j in (-1,0,1)]
    b,g = int(BETA*2**55),int(F.from_float(gamma)*2**55)
    check(F(b,2**55)==BETA and F(g,2**55)==F.from_float(gamma))
    shift = bits+55
    bw = b*W

    @lru_cache(None)
    def table(x):
        check(-L<=x<=L)
        values = []
        for r0,r1,t0,t1 in atoms:
            y,rem = divmod((2*S-x)*t0+(2*S+x)*t1,4*S)
            c,left = divmod((S-x)*r0+(S+x)*r1,2*S)
            check(rem==left==0)
            lo = hi = y
            for _ in range(H):
                check(-W<=lo<=hi<=W)
                lo = c+((lo*(bw+g*lo))>>shift)
                hi = c-((-hi*(bw+g*hi))>>shift)
            check(-W<=lo<=hi<=W)
            values.append((lo,hi))
        return tuple(values)

    def evaluate(x,weights):
        parts = table(x)
        a,b,c = weights
        return tuple(a*parts[0][i]+b*parts[1][i]+c*parts[2][i] for i in (0,1))

    def optimum(weights):
        low,high = -L,L
        while low<high:
            mid = (low+high)//2
            here,nxt = evaluate(mid,weights),evaluate(mid+1,weights)
            if here[1]<nxt[0]:
                low = mid+1
            else:
                check(nxt[1]<here[0])
                high = mid
        check(-L<low<L)
        best = evaluate(low,weights)
        check(all(evaluate(low+k,weights)[1]<best[0] for k in (-1,1)))
        return low,best

    def gap(best,other,same):
        if same:
            check(best==other)
            return 0,0
        value = best[0]-other[1],best[1]-other[0]
        check(0<value[0]<=value[1])
        return value

    def classify(delta,n):
        if delta[0]*10**12>n*W:
            return 1
        check(delta[1]*10**12<n*W)
        return 0

    def scaled(delta,n):
        # Integers are bounds in units of 10^-24.
        return [delta[0]*10**24//(n*W),-((-delta[1]*10**24)//(n*W))]

    x,best = optimum(Z)
    nominal = r*(S//128)
    center_gap = gap(best,evaluate(nominal,Z),x==nominal)
    record = []
    tally = same = significant = 0
    lo = hi = trainlo = trainhi = 0
    for a in range(13):
        for b0 in range(13-a):
            w = a,b0,12-a-b0
            mult = comb(12,a)*comb(12-a,b0)
            y,training = optimum(w)
            diff = gap(best,evaluate(y,Z),x==y)
            paid = gap(training,evaluate(x,w),x==y)
            label = classify(diff,3)
            record.append([*w,mult,y,label,*scaled(diff,3),*scaled(paid,12)])
            tally += mult
            same += int(x==y)*mult
            significant += label*mult
            lo += mult*diff[0]
            hi += mult*diff[1]
            trainlo += mult*paid[0]
            trainhi += mult*paid[1]
    check(tally==TOTAL and len(record)==91)
    result = dict(r=r,q_denominator=den,gamma=gamma,optimum=x,offset=x-nominal,
                  nominal_gap=scaled(center_gap,3),equal=same,above_floor=significant,
                  expected_test_gain=scaled((lo,hi),3*TOTAL),
                  above_expected_floor=classify((lo,hi),3*TOTAL),
                  expected_train_cost=scaled((trainlo,trainhi),12*TOTAL),
                  optimal_range=[min(p[4] for p in record),max(p[4] for p in record)],
                  distinct=len({p[4] for p in record}),
                  proof=sha256(json.dumps(record,separators=(",",":")).encode()).hexdigest())
    table.cache_clear()
    return result


def run(bits):
    check(bits in (160,224))
    rows = [bounds(bits,*point) for point in product((-9,9,-27,27,-53,53),(64,32),(-0.125,-0.15))]
    return dict(probability_denominator=TOTAL,units="10^-24",families=rows,
                population_nearest_count=sum(r["equal"] for r in rows),
                over_floor=sum(r["above_floor"] for r in rows),
                mean_over_floor=sum(r["above_expected_floor"] for r in rows))


if __name__=="__main__":
    print(json.dumps(run(int(sys.argv[1])),sort_keys=True))
