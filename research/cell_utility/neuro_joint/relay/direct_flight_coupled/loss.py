"""Every input bit is a hypothetical copy availability, never a live label."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from math import comb
from ..direct_flight.simulator import check

LAWS = ("write","copy","window","session")
POLICIES = ("single","joint","split","retry")
FIELDS = ("net","saved","spent","asks","fails","denied","repeated")
POINTS = tuple(F(i,4) for i in range(5))
PREPAY = dict(single=11,joint=13,split=21,retry=30)
N = len(FIELDS)


def reduce_rows(rows):
    last = -1
    active = []
    for t,width,size,gross in rows:
        check(t>last and width in (3,6) and size==2 and 0<=gross<=6*width,"row")
        last = t
        if width==6 or active:
            active.append((width,gross))
    check([w for w,_ in active] in ([],[6],[6,3]),"archive shape")
    return tuple(active)


def transact(tape,pairs,mode,follow):
    credit = 30
    reserve = PREPAY[mode]
    active = False
    saved = spent = attempts = failures = denied = repeats = 0
    for (width,gross),(first,second) in zip(tape,pairs,strict=True):
        if width!=6 and not (follow and active):
            continue
        if credit<reserve:
            denied += 1
            continue
        attempts += 1
        credit -= reserve
        repeat = mode in ("joint","split") or (mode=="retry" and not first)
        repeats += repeat
        success = bool(first or (repeat and second))
        actual = 20 if mode=="retry" and first else reserve
        spent += actual
        credit += reserve-actual
        failures += not success
        active = success
        if success:
            credit += gross
            saved += gross
        check(credit==30+saved-spent and credit>=0,"balance")
    return saved-spent-2,saved,spent,attempts,failures,denied,repeats


def pairs(bits,law,mode,n):
    if law=="session":
        return [(bits[0],bits[0])]*n
    if law=="window" or (law=="write" and mode=="joint"):
        return [(bits[2*i],bits[2*i]) for i in range(n)]
    return list(zip(bits[::2],bits[1::2],strict=True))


def counterfactual(tapes,law,mode,follow,reverse):
    # All comparisons have four latent bits per deployment. Marginalize
    # unused ones exactly, including skipped, ineligible and idle cases.
    total = [[0]*5 for _ in FIELDS]
    for tape in tapes:
        n = len(tape)
        check(n<=2,"short tape")
        for bits in product((1,0) if reverse else (0,1),repeat=4):
            sample = pairs(bits[:2*n],law,mode,n) if n else []
            results = transact(tape,sample,mode,follow)
            for line,count in zip(total,results,strict=True):
                line[sum(bits)] += count
    return total


def value(raw,p):
    d = len(raw)-1
    return sum(c*p**k*(1-p)**(d-k) for k,c in enumerate(raw))


def subtract(x,y):
    return [i-j for i,j in zip(x,y,strict=True)]


def portfolio(tapes,mode,follow):
    # Distribution of the entire bill when each deployment either
    # always succeeds or always fails. The two columns have the same
    # mean but different dependencies.
    low = [transact(t,[(0,0)]*len(t),mode,follow)[0] for t in tapes]
    high = [transact(t,[(1,1)]*len(t),mode,follow)[0] for t in tapes]
    dist = Counter({(0,0):1})
    for a,b in zip(low,high,strict=True):
        after = Counter()
        for (money,k),weight in dist.items():
            after[money+a,k] += weight
            after[money+b,k+1] += weight
        dist = after
    n = len(tapes)
    count = [[0]*(n+1) for _ in range(3)]
    independent = [0]*(n+1)
    for (amount,k),mult in dist.items():
        count[1+(amount>0)-(amount<0)][k] += mult
        independent[k] += mult*amount
    common = [sum(low),sum(high)]
    check(all(sum(q[i] for q in count)==comb(n,i) for i in range(n+1)),"normalizer")
    check(all(independent[k]*n==comb(n,k)*((n-k)*common[0]+k*common[1])
              for k in range(n+1)),"same mean")
    loss = [[str(value(count[0],p)),str(value([int(a<0) for a in common],p))] for p in POINTS]
    return dict(common=common,counts=count,loss=loss)


def shapes(raw):
    # Return strict sign intervals and isolated roots on [0,1].
    if not any(raw):
        return {"zero":True}
    degree = len(raw)-1
    coeff = [F(y,comb(degree,k)) for k,y in enumerate(raw)]
    roots = set()
    pieces = []
    def sign(z):
        return int(z>0)-int(z<0)
    def recurse(a,b,values,depth):
        if not values[0]:
            roots.add((a,a))
        if not values[-1]:
            roots.add((b,b))
        signs = [sign(v) for v in values if v]
        changes = sum(s!=t for s,t in zip(signs,signs[1:]))
        if not changes:
            pieces.append((a,b,signs[0]))
            return
        if changes==1 and depth>=40 and values[0] and values[-1]:
            roots.add((a,b))
            return
        check(depth<80,"non-simple root needs additional resolution")
        levels = [values]
        while len(levels[-1])>1:
            prev = levels[-1]
            levels.append([(l+r)/2 for l,r in zip(prev,prev[1:])])
        middle = (a+b)/2
        recurse(a,middle,[v[0] for v in levels],depth+1)
        recurse(middle,b,[v[-1] for v in levels[::-1]],depth+1)
    recurse(F(0),F(1),coeff,0)
    out = []
    for a,b,s in pieces:
        if out and out[-1][1]==a and out[-1][-1]==s and (a,a) not in roots:
            out[-1][1] = b
        else:
            out.append([a,b,s])
    return dict(roots=[[str(a),str(b)] for a,b in sorted(roots)],
                intervals=[[str(a),str(b),s] for a,b,s in out])
