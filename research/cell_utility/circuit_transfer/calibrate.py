"""Simultaneous lower confidence sequences and deterministic, revocable count reduction."""
from functools import lru_cache

GRID = 4096
ALTS = tuple(range(85,91))
NAMES = {str(k):tuple(range(k)) for k in (1,2,4,8,16)}
NAMES["minus0"] = tuple(range(1,16))
LIMIT = 20*len(NAMES)*2*len(ALTS)
UNIT = 1<<80
K = 28
WIDTH = 1024
ROUNDS = 64
ZERO = (0,0,0,0)


def check(ok,why):
    if not ok:
        raise ValueError(why)


def _near(a,b):
    """Enclose UNIT*ln(a/b) by positive atanh series for b<=a<=2b."""
    check(0<b<=a<=2*b,"mantissa")
    m,n = a-b,a+b
    p,q = m,n
    s = 0
    for j in range(K):
        s += (2*UNIT*p)//((2*j+1)*q)
        p *= m*m
        q *= n*n
    # Each retained term loses <1 unit. Tail <=2 z^(2K+1)/((2K+1)(1-z^2)).
    rem = (2*UNIT*p*n*n)//((2*K+1)*q*(n*n-m*m))+1
    return s,s+K+rem


LN2 = _near(2,1)


@lru_cache(None)
def log_bounds(n):
    check(type(n)==int and n>0,"log domain")
    k = n.bit_length()-1
    a,b = _near(n,1<<k)
    return a+k*LN2[0],b+k*LN2[1]


def _ratio(a,b):
    x,y = log_bounds(a)
    r,s = log_bounds(b)
    return x-s,y-r


@lru_cache(None)
def coefficients(b,q):
    return _ratio(q*GRID,100*b),_ratio((100-q)*GRID,100*(GRID-b))


def wins(k,n,b,q,limit=LIMIT):
    """One q, exact rational likelihood ratio >= limit. Input counts already validated."""
    if not 0<b<GRID or q*GRID<=b*100 or k*GRID<b*n:
        return False
    (lo,hi),(lo2,hi2) = coefficients(b,q)
    left,right = log_bounds(limit)
    if k*lo+(n-k)*lo2 >= right:
        return True
    if k*hi+(n-k)*hi2 < left:
        return False
    return (pow(q*GRID,k)*pow((100-q)*GRID,n-k) >=
            limit*pow(100*b,k)*pow(100*(GRID-b),n-k))


def lower(k,n):
    check(type(k)==type(n)==int and 0<=k<=n<=WIDTH*ROUNDS*16,"counts")
    # Until the empirical rate the denominator increases with b.
    lo,hi = 0,GRID
    while hi-lo>1:
        mid = (lo+hi)//2
        if any(wins(k,n,mid,q) for q in ALTS):
            lo = mid
        else:
            hi = mid
    return lo


def score(t):
    a,n,b,m = t
    pair = lower(a,n),lower(b,m)
    observed = min(a*GRID//n,b*GRID//m) if n and m else 0
    return min(pair),observed,pair


def combine(rows):
    out = [0]*4
    for row in rows:
        for i,x in enumerate(row):
            out[i] += x
    return tuple(out)


class Receiver:
    """Logical ordered log. The transport must already authenticate origin and ordinal."""
    def __init__(self):
        self.data = {}
        self.revoked = set()

    def push(self,clock,i,j,row):
        check(type(i)==type(j)==type(clock)==int and 0<=i<16 and 0<=j<ROUNDS,"ordinal")
        check(i not in self.revoked and clock>=j+1+(i+j)%3,"early or revoked")
        check(type(row) in (list,tuple) and len(row)==4 and all(type(x)==int for x in row),"shape")
        a,n,b,m = row
        check(0<=a<=n and 0<=b<=m and n+m==WIDTH,"row range")
        key = i,j
        if key in self.data:
            check(tuple(row)==self.data[key],"conflicting replay")
            return False
        self.data[key] = tuple(row)
        return True

    def revoke(self,i):
        check(type(i)==int and 0<=i<16,"origin")
        self.revoked.add(i)
        self.data = {k:v for k,v in self.data.items() if k[0]!=i}

    def total(self,clock,name,blocks):
        check(type(blocks)==type(clock)==int and 1<=blocks<=ROUNDS and clock>=blocks+2,
              "no complete prefix")
        check(name in NAMES and not set(NAMES[name])&self.revoked,"invalid membership")
        keys = [(i,j) for j in range(blocks) for i in NAMES[name]]
        check(all(k in self.data for k in keys),"gap")
        return combine(self.data[k] for k in keys)
