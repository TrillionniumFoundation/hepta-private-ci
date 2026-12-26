"""Reference combinatorial state for five event counts and first-passage time."""
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
import json
from math import comb

from . import lower as proof

i,p,check,N = proof.i,proof.p,proof.check,proof.N
MODES = tuple(p.r.SYMBOLS)
TYPES = len(MODES)
WIDTH = N+5
HIST = comb(WIDTH,5)
CHOOSE = tuple(tuple(comb(x,k) for x in range(WIDTH)) for k in range(1,6))
ARCHIVE_BYTES = 6


@dataclass(frozen=True)
class Model:
    id:int
    alphabet:tuple
    bits:int
    first:int
    slots:int
    layer:p.s.Fixed
    weights:tuple
    minimum:int
    maximum:int
    bytes:int

    def decision(self,h):
        score = sum(w*n for w,n in zip(self.weights,h,strict=True))
        check(score>self.layer.threshold or score+sum(h)<=self.layer.threshold)
        return score>self.layer.threshold

    def valid(self,h,t):
        check(i.feasible(h,self.weights,self.layer.threshold,t))

    def time(self,first):
        check(first==0 or self.first<=first<=N)
        return first-self.first+1 if first else 0

    def when(self,x):
        check(0<=x<self.slots)
        return x+self.first-1 if x else 0


@lru_cache
def models():
    data = json.loads((p.HERE/"lower.json").read_bytes())
    check(data["files"]==p.identity() and data["mixed"]["upper_bits"]<=8*ARCHIVE_BYTES)
    result = []
    for index,name in enumerate(MODES):
        alphabet = p.r.SYMBOLS[name]
        meta = data["modes"][name]
        resolution = meta["gate"]["minimum"]
        layer = p.s.create(resolution)
        weights = tuple(layer.down[k] for k in alphabet)
        first = layer.threshold//max(weights)+1
        slots = N-first+2
        check((first,slots)==(meta["possible_first"],meta["slots"]))
        check(data["modes"][name]["gate"]["history"][str(resolution)]==0)
        lo,hi = min(layer.bias),max(layer.bias)
        states = TYPES*slots*(N+1)*(hi*N+1)
        result.append(Model(index,alphabet,resolution,first,slots,layer,weights,lo,hi,
                            ((states-1).bit_length()+7)//8))
    check(TYPES==2 and result[0].slots==result[1].slots)
    return tuple(result)


def rank(h):
    check(len(h)==5 and all(type(n)==int and 0<=n<=N for n in h) and sum(h)<=N)
    prefix = out = 0
    for n,table in zip(h,CHOOSE,strict=True):
        prefix += n
        out += table[prefix]
        prefix += 1
    check(out<HIST)
    return out


def unrank(number):
    check(type(number)==int and 0<=number<HIST)
    cut = [0]*5
    high = WIDTH
    for j in range(4,-1,-1):
        high = bisect_right(CHOOSE[j],number,0,high)-1
        check(high>=j)
        number -= CHOOSE[j][high]
        cut[j] = high
    check(number==0)
    return (cut[0],)+(tuple(cut[j]-cut[j-1]-1 for j in range(1,5)))


def pack(model,h,first):
    z = rank(h)
    model.valid(h,first)
    return ((z*model.slots+model.time(first))*TYPES+model.id).to_bytes(ARCHIVE_BYTES,"little")


def unpack(model,raw):
    check(len(raw)==ARCHIVE_BYTES)
    z,k = divmod(int.from_bytes(raw,"little"),TYPES)
    check(k==model.id)
    idx,t = divmod(z,model.slots)
    h = unrank(idx)
    first = model.when(t)
    model.valid(h,first)
    return h,first


def save_score(model,score,used,first):
    check(0<=used<=N and 0<=first<=used)
    check(model.minimum*used<=score<=model.maximum*used)
    z = ((score*(N+1)+used)*model.slots+model.time(first))*TYPES+model.id
    return z.to_bytes(model.bytes,"little")


def read_score(model,raw):
    check(len(raw)==model.bytes)
    z,k = divmod(int.from_bytes(raw,"little"),TYPES)
    check(k==model.id)
    z,t = divmod(z,model.slots)
    score,n = divmod(z,N+1)
    first = model.when(t)
    check(save_score(model,score,n,first)==raw)
    return score,n,first
