"""Exact read-only condensation, including the integer causal score."""
import ctypes as ct
from itertools import product
from pathlib import Path
import random
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import Q,QUERY,KEY

LIMIT = 1<<46
CENTER = 174762
ERROR = (1<<59)+1


def reduce12(coef):
    return [2*coef[i]+coef[i+6]-coef[6+(i-1)%6] for i in range(6)]


def nearest(a,b):
    d,r = divmod(a,b)
    return d+int(2*r>b or (2*r==b and d&1))


class Fold:
    def __init__(self,libs):
        self.calls = self.macs = 0
        pins = read(HERE/"fold_build.json")["modules"]
        def load(k):
            p = Path(libs).resolve()/(k+".so")
            check(digest(p.read_bytes())==pins[k]["shared_sha256"],"fold binary")
            f = getattr(ct.CDLL(str(p)),k)
            f.argtypes = [ct.c_uint64]*3
            f.restype = ct.c_uint64
            return f
        self.fold = load("site_fold")
        self.mac = load("site_mac")

    def coefficients(self,c):
        check(len(c)==12 and max(map(abs,c))<=Q,"input coefficients")
        y = [self.fold(Q+c[i],Q+c[6+i],Q+c[6+(i-1)%6])-4*Q for i in range(6)]
        self.calls += 6
        check(y==reduce12(c),"exact projection of coefficients")
        return y

    def dot(self,w,row):
        word = LIMIT
        for coef,x in zip(w,row,strict=True):
            check(x%2==0 and abs(x)<=2*CENTER,"even raw value")
            word = self.mac(word,4*Q+coef,CENTER+x//2)
            check(word!=ERROR,"native accumulation range")
        self.macs += 6
        check(word-LIMIT==sum(a*(x//2) for a,x in zip(w,row,strict=True)),"dot")
        return nearest(word-LIMIT,Q)

    def pack(self,m):
        t = m["theta"]
        return [self.coefficients(v) for v in (QUERY,KEY,t[:12],t[12:24])],t[24]

    def score(self,rows,packed):
        arrays,bias = packed
        q,k,v,a = [[self.dot(w,r) for r in rows] for w in arrays]
        total = 0
        for i in range(16):
            weights = [(Q+max(-Q,min(Q,nearest(q[i]*k[j],Q))))//(1+8*(i-j)//5)
                       for j in range(i+1)]
            n = sum(weights)
            term = 0 if n==0 else nearest(sum(u*v[j] for j,u in enumerate(weights)),n)
            s = term+a[i]
            total += bias+(s//2 if s>=0 else -((-s)//2))
        return nearest(total,16)


def verify(libs):
    f = Fold(libs)
    max64 = (1<<64)-1
    edges = (0,1,Q-1,Q,Q+1,2*Q,2*Q+1,max64)
    count = invalid = 0
    for a,b,c in product(edges,repeat=3):
        valid = max(a,b,c)<=2*Q
        v = 2*a+b+2*Q-c if valid else ERROR
        check(f.fold(a,b,c)==v,"coefficient boundary")
        count += 1
        invalid += int(not valid)
    for acc,w,y in product((0,1,LIMIT,2*LIMIT-1,2*LIMIT,2*LIMIT+1,max64),
                            (0,1,4*Q,8*Q,8*Q+1,max64),(0,1,CENTER,2*CENTER,2*CENTER+1,max64)):
        v = acc+(w-4*Q)*(y-CENTER)
        valid = acc<=2*LIMIT and w<=8*Q and y<=2*CENTER and 0<=v<=2*LIMIT
        check(f.mac(acc,w,y)==(v if valid else ERROR),"MAC boundary")
        count += 1
        invalid += int(not valid)
    rng = random.Random(357864)
    for i in range(4096):
        c = [rng.randint(-Q,Q) for _ in range(12)]
        x = [2*rng.randint(-CENTER,CENTER) for _ in range(6)]
        both = x+[(x[j]-x[(j+1)%6])//2 for j in range(6)]
        check(f.dot(f.coefficients(c),x)==nearest(sum(w*t for w,t in zip(c,both,strict=True)),Q),
              "equal uncompressed dot")
    return dict(boundaries=count,invalid=invalid,samples=4096,fold=f.calls,mac=f.macs)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(verify(sys.argv[1])))
