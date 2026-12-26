"""Cost-aware exact codes for four masked cues and the posterior used in one local group."""
from functools import lru_cache

PROOF=13
SYMBOLS=(0,-1,1,-PROOF,PROOF)
POWERS=tuple((3**max(0,s),3**max(0,-s)) for s in range(-9,10))


def check(v):
    if not v:
        raise ArithmeticError("invalid calibration state")


def message(cue,value):
    check(0<=cue<4 and value in SYMBOLS)
    return bytes([cue*5+SYMBOLS.index(value)])


def receive(raw):
    check(len(raw)==1 and raw[0]<20)
    return raw[0]//5,SYMBOLS[raw[0]%5]


def step(s,x):
    check(x in SYMBOLS and abs(s)<=PROOF)
    if abs(x)==PROOF and abs(s)==PROOF:
        check(s==x)
    if abs(x)==PROOF:
        return x
    if abs(s)==PROOF:
        return s
    check(abs(s+x)<PROOF)
    return s+x


def cost(z):
    return 1 if abs(z)==PROOF else abs(z)


@lru_cache(None)
def levels(k):
    return tuple(i for i in range(-PROOF,PROOF+1) if cost(i)<=k)


@lru_cache(None)
def ways(width,k):
    # Every trit sign is allowed. A public decoder does not know the true grouping.
    if width==0:
        return 1
    return sum(ways(width-1,k-cost(i)) for i in levels(k))


def universe(k,one):
    check(0<=k<=12)
    return 1 if k==0 else 1+4*(len(levels(k))-1) if one else ways(4,k)


def encode(z,k,one):
    check(len(z)==4 and max(map(abs,z))<=PROOF and sum(map(cost,z))<=k)
    size=universe(k,one)
    rank=0
    if one:
        check(sum(int(i!=0) for i in z)<=1)
        values=tuple(i for i in levels(k) if i)
        if any(z):
            j=next(t for t in range(4) if z[t])
            rank=1+j*len(values)+values.index(z[j])
    else:
        for j,x in enumerate(z):
            rank+=sum(ways(3-j,k-cost(y)) for y in levels(k) if y<x)
            k-=cost(x)
    check(0<=rank<size)
    return rank.to_bytes(((size-1).bit_length()+7)//8,"big")


def decode(raw,k,one):
    size=universe(k,one)
    rank=int.from_bytes(raw,"big")
    check(len(raw)==((size-1).bit_length()+7)//8 and rank<size)
    out=[0]*4
    if one:
        if rank:
            values=tuple(i for i in levels(k) if i)
            idx,v=divmod(rank-1,len(values))
            out[idx]=values[v]
    else:
        for j in range(4):
            for y in levels(k):
                width=ways(3-j,k-cost(y))
                if rank<width:
                    out[j]=y
                    k-=cost(y)
                    break
                rank-=width
    return tuple(out)


def bucket(a,b):
    # 20 open intervals and 19 equality points against all possible three-round priors.
    check(a>=0 and b>=0 and a+b>0)
    for i,(u,v) in enumerate(POWERS):
        if a*v<=b*u:
            return 2*i+int(a*v==b*u)
    return 38


def decide(code,observation):
    if abs(observation)==PROOF:
        return 1 if observation>0 else -1
    check(0<=code<=38 and -9<=observation<=9)
    index=2*(9-observation)+1
    return int(code>index)-int(code<index)
