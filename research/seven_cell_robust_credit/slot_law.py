"""Direct integer law of the number of extra calls under independent uniform draws."""
from collections import Counter
from decimal import Decimal,localcontext
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from sense_prepare import HERE,check,dump,pin

S = 1048576
ORDERS = tuple(permutations(range(3)))
NAMES = ("original","cycles","shuffle")


def data(label):
    prior = json.loads((HERE/f"slot_{label}.json").read_bytes())
    weights = [S//8]*8
    last = [-1]*3
    frequency = Counter()
    pairs = Counter()
    seq = []
    dist = []
    for i in range(2226):
        phase = (i//48)%3
        key = sha256(("hepta-order-shuffle-v1|%d"%i).encode()).hexdigest()
        position = {"original":1,"cycles":(1-phase)%3,"shuffle":ORDERS[int(key,16)%6].index(1)}[label]
        row = seq[-1] if seq else -1
        memory = tuple(sorted(range(3),key=lambda k:-last[k]))
        conditional = tuple(sorted(range(3),key=lambda k:(-pairs[row,k],-frequency[k])))
        loss = [p.index(position) for p in (*ORDERS,memory,conditional)]
        mass = [sum(w for w,r in zip(weights,loss,strict=True) if r==k) for k in range(3)]
        if i>=598:
            dist.append(mass)
        # Exact largest remainder. The retained and uniform terms are combined before rounding.
        u = [w*(256,240,225)[r] for w,r in zip(weights,loss,strict=True)]
        total = sum(u)
        numer = [v*1046528+256*total for v in u]
        weights = [n//total for n in numer]
        order = sorted(range(8),key=lambda j:numer[j]%total,reverse=True)
        for j in order[:S-sum(weights)]:
            weights[j] += 1
        seq.append(position)
        frequency[position] += 1
        pairs[row,position] += 1
        last[position] = i
    report = prior["groups"]["C"]
    check(len(dist)==report["n"]==1628 and pin(bytes(seq))==prior["history"],"history")
    check(sum(b+2*c for _,b,c in dist)==report["expected_numerator"],"independent memory")
    return dict(masses=dist,limits=[min(report["experts"]),report["experts"][0],report["extra"]])


def format_rate(a,b):
    with localcontext() as ctx:
        ctx.prec = 15
        return str(Decimal(a)/Decimal(b))


def run(group):
    dist,limits = group["masses"],group["limits"]
    # Coefficients are unbounded integers. Work from high to low so predecessors are intact.
    p = [1]
    for a,b,c in dist:
        check(a+b+c==S and min(a,b,c)>0,"probabilities")
        p.extend([0,0])
        for j in range(len(p)-1,1,-1):
            p[j] = a*p[j]+b*p[j-1]+c*p[j-2]
        p[1] = a*p[1]+b*p[0]
        p[0] *= a
    n = len(dist)
    norm = S**n
    first = sum(j*x for j,x in enumerate(p))
    second = sum(j*j*x for j,x in enumerate(p))
    linear = sum(b+2*c for a,b,c in dist)
    var = sum((b+4*c)*S-(b+2*c)**2 for a,b,c in dist)
    check(sum(p)==norm and first*S==norm*linear and second*S*S==norm*(linear**2+var),"moments")
    width = (20*n+8)//8
    bands = []
    for k in limits:
        small = sum(p[:k])
        bands.append(dict(index=k,less=format_rate(small,norm),equal=format_rate(p[k],norm),
                          more=format_rate(norm-small-p[k],norm)))
    quantile = []
    for target in (5,50,500,950,995):
        running = 0
        for j,value in enumerate(p):
            running += value
            if running*1000>=target*norm:
                quantile.append(j)
                break
    return dict(n=n,bits=20*n,coefficients=len(p),width=width,raw=pin(b"".join(v.to_bytes(width,"big") for v in p)),
                mass=pin(dump(dist)),mean=format_rate(linear,S),variance=format_rate(var,S*S),
                cuts=bands,quantiles=quantile,max_index=p.index(max(p)))


if __name__=="__main__":
    env = sys.argv[1]
    check(env in NAMES,"environment")
    print(json.dumps(run(data(env)),sort_keys=True,indent=2))
