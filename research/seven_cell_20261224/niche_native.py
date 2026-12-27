"""Q20 mixture and Bayesian update with separate packed sufficient statistics."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
import sys

from room_data import check,digest,encode
from site_data import read,HERE

P = 1<<20
BAD = (1<<64)-1


def rounded(num,den):
    return (num+den//2)//den


def clip(q):
    return min(P-1,max(1,q))


def gate(a,b,c,m):
    if not(0<a<P and 0<b<P and 0<c<P and 0<=m<=2):
        return BAD
    total = (P-a)*b+a*c
    if m==0:
        return rounded(total,P)
    if m==1:
        return clip(rounded(a*(P-c)*P,P*P-total))
    return clip(rounded(a*c*P,total))


def parts(word):
    return word&0xffffffff,word>>32


def kt(word):
    n,s = parts(word)
    return rounded((2*s+1)*P,2*n+2) if s<=n<=65535 else BAD


class Engine:
    def __init__(self,niche,leaf):
        def load(group,path,name,n):
            so = Path(path).resolve()/(name+".so")
            k = read(HERE/(group+"_build.json"))["modules"][name]
            check(digest(so.read_bytes())==k["shared_sha256"],"kernel image")
            fn = getattr(ct.CDLL(str(so)),name)
            fn.argtypes = [ct.c_uint64]*n
            fn.restype = ct.c_uint64
            return fn
        self.mix = load("niche",niche,"niche_gate",4)
        self.bet = load("niche",niche,"niche_kt",1)
        self.advance = load("leaf",leaf,"leaf_update",5)
        self.calls = Counter()
        self.trace = sha256()

    def call(self,name,fn,args,want):
        answer = fn(*args)
        check(answer==want!=BAD,"numerical "+name)
        self.calls[name] += 1
        self.trace.update(encode([name,args,answer]))
        return answer

    def probability(self,word):
        return self.call("kt",self.bet,[word],kt(word))

    def combine(self,*args):
        return self.call("vote" if args[-1]==0 else "update",self.mix,args,gate(*args))

    def increment(self,word,k,y):
        n,s = parts(word)
        check(s<=n<65535 and y in (0,1) and 0<=k<168,"count domain")
        return self.call("count",self.advance,[word,k,k,1,y],word+1+(y<<32))

    def audit(self):
        return dict(calls=dict(self.calls),trace=self.trace.hexdigest())


def edges(niche,leaf):
    h = Engine(niche,leaf)
    num = invalid = saturated = 0
    points = [0,1,2,P//2,P-2,P-1,P,P+1,BAD]
    for v in product(points,points,points,[0,1,2,3,BAD]):
        z = gate(*v)
        check(h.mix(*v)==z,"gate edge")
        num += 1
        invalid += int(z==BAD)
        saturated += int(z in (1,P-1))
    for n,s in product([0,1,2,65534,65535,65536,2**32-1],repeat=2):
        word = n+(s<<32)
        z = kt(word)
        check(h.bet(word)==z,"count edge")
        num += 1
        invalid += int(z==BAD)
    rng = random.Random(275)
    for _ in range(8192):
        n = rng.randrange(65535)
        word = n+(rng.randrange(n+1)<<32)
        h.probability(word)
        h.increment(word,rng.randrange(168),rng.randrange(2))
        h.combine(*[rng.randrange(1,P) for _ in range(3)],rng.randrange(3))
    return dict(boundaries=num,invalid=invalid,endpoints=saturated,random=h.audit())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(*sys.argv[1:])))
