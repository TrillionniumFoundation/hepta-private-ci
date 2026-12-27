"""Integer verifier for simultaneous improvement in a fixed support."""
from itertools import combinations
from ..direct_repeated.study import check


UNIT = 10**15
WEIGHT = 10**12
ARMS = (0,1,2,3)
SUPPORTS = tuple(s for k in range(1,5) for s in combinations(ARMS,k))
SETS = dict(four=ARMS,local=(0,1))
PRICES = (0,UNIT//100000)


def ceil(n,d):
    return -((-n)//d)


def bill(row,support):
    check(bool(support) and set(support)<=set(ARMS),"support")
    initial = {j%2 for j in support}
    price = 828 if len(initial)>1 else (368 if 0 in initial else 644)
    return price*row["panels"]+(row["increment"] if max(support)>=2 else 0)


def enclose(row,support,baseline,price):
    check(price in PRICES,"price")
    g = row["floor"]
    fixed = {j:g[j][j]+price*bill(row,(j,)) for j in baseline}
    best = min(fixed.values())
    proven = [j for j in fixed if all(j==k or fixed[j]+1<=v for k,v in fixed.items())]
    fee = price*bill(row,support)
    lo,hi = [],[]
    for i in support:
        lower,upper = [],[]
        for j in support:
            if i==j and i in proven:
                low = high = fee-price*bill(row,(i,))
            else:
                value = g[i][j]+fee-best
                low,high = value-1,value+1
            lower.append(low)
            upper.append(high)
        lo.append(lower)
        hi.append(upper)
    return lo,hi


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def matvec(a,x):
    return [dot(row,x) for row in a]


def simplex(x,n):
    check(len(x)==n and all(type(k) is int and k>=0 for k in x)
          and sum(x)==WEIGHT,"weights")


def verify(frames,weights,mixture):
    check(bool(frames),"no scenario")
    simplex(weights,len(frames[0][0]))
    simplex(mixture,len(frames))
    lower = []
    upper = [0]*len(weights)
    for (low,high),mass in zip(frames,mixture,strict=True):
        h = dot(weights,matvec(high,weights))
        lower.append((-h)//(WEIGHT**2))
        for j,v in enumerate(matvec(low,weights)):
            upper[j] += mass*(h-2*WEIGHT*v)
    top = ceil(max(upper),WEIGHT**3)
    check(min(lower)<=top,"certificate")
    return dict(lower=min(lower),upper=top,per_row=lower)


def situations(rows):
    for scope in ("all","combined"):
        names = sorted(k for k in rows if scope=="all" or not "side" in k)
        for key,endpoints in SETS.items():
            for price in PRICES:
                label = f"{scope}/{key}/{int(price!=0)}"
                yield label,names,endpoints,price
