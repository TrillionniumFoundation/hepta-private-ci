"""Portable, prefix-only ORIGIN inference. The observation balance and output book are separate."""
from ctypes import CDLL,c_uint32
from hashlib import sha256
from pathlib import Path
from math import exp,isfinite,fsum
from struct import Struct
import json
import lzma

from sense import sense,MUTE,SEND,PENDING,ABSENT,DEN

FEES=(0,1,4,16,64,256)
UNIT=1<<24
PRICES=(4,8,8,16)
CAP=tuple(x*(UNIT//16) for x in PRICES)
FLOAT=Struct("<f")
FIRST=Struct("<B3f")
ENTRY=Struct("<BIB4I46f")


def check(ok,name):
    if not ok:
        raise ValueError(name)


def native(lib,expected):
    p=Path(lib).resolve()
    check(sha256(p.read_bytes()).hexdigest()==expected,"library")
    f=CDLL(str(p)).sense
    f.restype=c_uint32
    f.argtypes=[c_uint32]*4
    return f


def numbers(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def f32(a):
    return FLOAT.unpack(FLOAT.pack(a))[0]


def soft(values,mask=None):
    allowed=[m for j,m in enumerate(values) if mask is None or mask>>j&1]
    check(len(allowed)>0,"empty mask")
    vmax=max(allowed)
    x=[exp(z-vmax) if mask is None or mask>>j&1 else 0. for j,z in enumerate(values)]
    n=fsum(x)
    return [k/n for k in x]


class Book:
    def __init__(self,path):
        raw=lzma.decompress(Path(path).read_bytes())
        txt,rows=raw.split(b"\n",1)
        meta=json.loads(txt)
        check(meta["fees"]==list(FEES),"prices")
        self.table={}
        for t,u,b,*values in ENTRY.iter_unpack(rows):
            key=(t,u,b)
            check(key not in self.table and t<4 and b<=ABSENT and
                  (t>=2 or b==ABSENT) and all(map(isfinite,values)),"key")
            self.table[key]=values
        self.gate=[set(x) for x in meta["buy"]]
        self.mute=[set(x) for x in meta["suppress"]]
        check(len(self.mute)==len(self.gate)==6 and len(self.table)==1860,"deployment map")

    def order(self,fee,u):
        return int(u in self.gate[FEES.index(fee)])

    def forward(self,fee,u,b):
        return int(4*u+b not in self.mute[FEES.index(fee)])


class Output:
    def __init__(self,book,start):
        check(len(start)==3 and all(0.<=x<=1. for x in start),"initial")
        self.book=book
        self.start=list(start)
        self.u=0
        self.spent=[0]*4
        self.delta=[0.]*3
        self.logits=[]
        self.rows=[]

    def add(self,token,b=ABSENT):
        t=len(self.rows)
        check(0<=token<(128 if t==0 else 32) and t<4 and 0<=b<=4,"prefix")
        self.u=32*self.u+token
        row=self.book.table[t,self.u,b]
        units,z,offset=row[:4],row[4:47],row[47:]
        self.spent=[a+k for a,k in zip(self.spent,units)]
        check(sum(self.spent)<=15*UNIT//16 and
              all(0<=v<=c for v,c in zip(self.spent,CAP)),"output balance")
        for j,(h,d) in enumerate(zip(self.start,offset)):
            p=max(0.,min(1.,f32(h+d)))
            self.delta[j]+=units[j+1]/CAP[j+1]*f32(p-h)
        physical=[h+x for h,x in zip(self.start,self.delta)]
        check(all(-2.e-7<=v<=1.+2.e-7 for v in physical),"range")
        self.logits.append(z)
        # Prefix t may rule out a color that was plausible at the previous prefix.
        # Report the normalized mixture of product measures, including residual prior mass.
        mask=token>>1&15
        mix=[]
        for k,s in enumerate(self.logits):
            weight=(units if k==t else self.rows[k]["units"])[0]/CAP[0]*(63/64)
            mix.append([weight,soft(s[:4],mask),soft(s[4:8]),soft(s[8:33]),soft(s[33:43])])
        self.rows.append(dict(units=units,levels=physical,remaining=UNIT-sum(self.spent),
                              mask=mask,prior=1.-fsum(v[0] for v in mix),terms=mix))
