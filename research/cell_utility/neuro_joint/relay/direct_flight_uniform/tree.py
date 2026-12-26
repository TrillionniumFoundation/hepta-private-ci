"""A uniform deployment order, with explicit observation alphabets."""
from fractions import Fraction as F
from functools import lru_cache
from math import comb,lcm
from ..direct_flight.simulator import check
from ..direct_flight_obscured.tree import alternatives


def symbols(paid):
    # Eligible decision: zero for decline, one failure, two success.
    # In paid-count mode only, digit three is a double with no opportunity.
    return 4 if paid else 3


def setup(profile,paid):
    n,m,k,total = profile
    check(n>=m>=k>=0 and m<=7 and k<=6 and 12*k<=total<=15*k,"scope")
    p = m if paid else k
    return p,comb(p,k)*4**k*max(1,k)


@lru_cache(None)
def position(n,p):
    """Integer probability numerator to induce a trigger-index law."""
    laws = alternatives(p)
    mark = {row:j for j,row in enumerate(laws)}
    matrix = []
    for deployment in alternatives(n):
        # Choose p trigger positions in n. The before-change count
        # is hypergeometric even when no gate ever opens.
        first = deployment[0]
        t = deployment.count(first)
        row = [0]*len(laws)
        for j in range(p+1):
            sample = (first,)*j+(not first,)*(p-j)
            row[mark[sample]] += comb(t,j)*comb(n-t,p-j)
        check(sum(row)==comb(n,p),"order mass")
        matrix.append(tuple(row))
    return tuple(matrix)


def project(values,n,p):
    return tuple(sum(x*z for x,z in zip(values,row,strict=True))/F(comb(n,p))
                 for row in position(n,p))


def make(profile,paid):
    p,unit = setup(profile,paid)
    _,_,k,total = profile
    laws = alternatives(p)
    dimension = len(laws)
    base = symbols(paid)
    table = {}
    for mask in range(1<<p):
        gates = mask.bit_count()
        if gates>k:
            continue
        # Each eligible mask is compatible with exactly this many
        # placements of all k candidates among p double triggers.
        multiplicity = comb(p-gates,k-gates)
        def grow(j,node,mass):
            if j==p:
                return
            if node not in table:
                table[node] = [0]*dimension,[0]*dimension
            if not mask>>j&1:
                grow(j+1,node*base+4 if paid else node,mass)
                return
            stop,ask = table[node]
            fail,accepted = [],[]
            for h,w in enumerate(mass):
                z = laws[h][j]
                if z:
                    stop[h] += (total-11*k)*w
                else:
                    ask[h] += (22*k-total)*w//2
                fail.append(w*(not z)//2)
                accepted.append(w*(1+z)//2)
            for d,w in enumerate((mass,fail,accepted),1):
                grow(j+1,node*base+d,w)
        grow(0,0,[multiplicity*(1<<k)]*dimension)
    return table


def response(profile,paid,table,prior):
    n = profile[0]
    p,unit = setup(profile,paid)
    normal = lcm(*(v.denominator for v in prior))
    q = [int(x*normal) for x in prior]
    price = tuple(sum(a*b for a,b in zip(q,col,strict=True))
                  for col in zip(*position(n,p),strict=True))
    empty = (0,)*len(price),0
    base = symbols(paid)
    def dp(j):
        if j not in table:
            return empty
        stay,take = table[j]
        (a,u),(b,v),(c,w) = [dp(base*j+k) for k in (1,2,3)]
        other,flags = dp(4*j+4) if paid else empty
        drop = tuple(x+y for x,y in zip(stay,a,strict=True))
        buy = tuple(x+y+z for x,y,z in zip(take,b,c,strict=True))
        if sum((x-y)*t for x,y,t in zip(buy,drop,price,strict=True))<0:
            chosen,mask = buy,(1<<j)|v|w
        else:
            chosen,mask = drop,u
        return tuple(x+y for x,y in zip(chosen,other,strict=True)),mask|flags
    vector,bits = dp(0)
    return tuple(v/unit for v in project(vector,n,p)),bits
