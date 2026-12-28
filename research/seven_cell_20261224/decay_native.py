"""Nine Q44 states, Q52 exponential evaluation and a final Q37 vote."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
import struct
import sys

from room_data import check,digest,encode
from site_data import HERE,read

U = 1<<22
LIMIT = 1<<48
M = 1<<52
V = 1<<37
MAX = 9*V*U
BAD = (1<<64)-1
ROSTER = ("update","term","sum","vote")


def ref(which,x,y,k=0):
    valid = (
        x<=LIMIT and y<=U and k<=1,
        x<=M and y<=M and k<=8,
        x<=MAX and y<=M and k<=U,
        V<=y<=9*V and x<=y*U,
    )
    if not valid[ROSTER.index(which)]:
        return BAD
    if which=="update":
        return (15*x+8)//16+(y-U*k)**2
    if which=="term":
        v = (x*y+M//2)//M
        return v if not k else M-(v+k//2)//k
    if which=="sum":
        a = x+((y+(1<<14))>>15)*k
        return a if a<=MAX else BAD
    return (2*x+y)//(2*y)


class Native:
    def __init__(self,libs):
        pins = read(HERE/"decay_build.json")["modules"]
        self.fn = {}
        self.trace = sha256()
        self.count = Counter()
        for kind in ROSTER:
            name = "decay_"+kind
            file = Path(libs).resolve()/(name+".so")
            check(digest(file.read_bytes())==pins[name]["shared_sha256"],"HIA image")
            f = getattr(ct.CDLL(str(file)),name)
            f.argtypes = [ct.c_uint64]*(2 if kind=="vote" else 3)
            f.restype = ct.c_uint64
            self.fn[kind] = f

    def invoke(self,which,*arguments):
        check(all(type(x)==int and 0<=x<=BAD for x in arguments),"u64")
        value = self.fn[which](*arguments)
        check(value==ref(which,*arguments),"native arithmetic "+which)
        self.trace.update(struct.pack("<B"+"Q"*(1+len(arguments)),ROSTER.index(which),
                                      *arguments,value))
        self.count[which] += 1
        return value

    def weight(self,gap):
        check(0<=gap<=LIMIT,"gap")
        acc = M
        for order in range(8,0,-1):
            acc = self.invoke("term",gap,acc,order)
        for _ in range(7):
            acc = self.invoke("term",acc,acc,0)
        return acc

    def predict(self,prior,row):
        check(len(prior)==len(row)==9 and all(0<=v<=LIMIT for v in prior)
              and all(0<=v<=U for v in row),"arguments")
        num = den = 0
        for old,prediction in zip(prior,row,strict=True):
            q = self.weight(old-min(prior))
            num = self.invoke("sum",num,q,prediction)
            den = self.invoke("sum",den,q,1)
        result = self.invoke("vote",num,den)
        check(result<=U,"vote range")
        return result

    def update(self,prior,row,outcome):
        check(len(prior)==len(row)==9 and outcome in (0,1),"settlement")
        state = [self.invoke("update",old,p,outcome) for old,p in zip(prior,row,strict=True)]
        check(max(state)<=LIMIT,"state range")
        return state

    def audit(self):
        return dict(count=dict(self.count),trace=self.trace.hexdigest())


def pack(state):
    check(len(state)==9 and all(0<=x<=LIMIT for x in state),"state")
    return struct.pack("<9Q",*state)


def unpack(raw):
    state = list(struct.unpack("<9Q",raw))
    check(pack(state)==raw,"checkpoint")
    return state


def edges(path):
    h = Native(path)
    refused = Counter()
    for k,limits in zip(ROSTER,[(LIMIT,U,1),(M,M,8),(MAX,M,U),(MAX,9*V)],strict=True):
        choices = [sorted({0,1,n-1,n,n+1,BAD}) for n in limits]
        if k=="vote":
            choices[1].extend([V-1,V,V+1])
        for args in product(*choices):
            refused[k] += int(h.invoke(k,*args)==BAD)
    rng = random.Random(9984)
    for _ in range(8192):
        x = rng.randint(0,M)
        y = rng.randint(0,M)
        h.invoke("term",x,y,rng.randint(0,8))
    for state in ([LIMIT]*9,[0]*9,[0]+[LIMIT]*8):
        check(h.predict(state,[U]*9)==U and h.predict(state,[0]*9)==0,"extremes")
        check(unpack(pack(state))==state,"identity")
        h.update(state,[0]*9,1)
    return dict(rejected=dict(refused),**h.audit())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(sys.argv[1])))
