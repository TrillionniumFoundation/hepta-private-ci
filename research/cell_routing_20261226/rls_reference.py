"""Sequential binary64 reference with contiguous input-major inverse and output-major head."""
from dataclasses import dataclass
import math
import struct


def pack(values):
    return struct.pack("<"+"d"*len(values),*values)


def unpack(data):
    return tuple(x[0] for x in struct.iter_unpack("<d",data))


def dot(a,b):
    total=0.
    for x,y in zip(a,b,strict=True):
        total+=x*y
    return total


def admissible(values):
    return all(math.isfinite(x) and abs(x)<=4 for x in values)


def vector(m,x):
    return tuple(dot(m[i:i+len(x)],x) for i in range(0,len(m),len(x)))


@dataclass(frozen=True)
class Frame:
    d:int
    c:int
    op:int
    label:int
    inverse:tuple
    weights:tuple
    x:tuple

    def input(self):
        return struct.pack("<QQQQ",self.d,self.c,self.op,self.label)+pack(self.inverse+self.weights+self.x)

    def capacities(self):
        n=8*((self.d+self.c)*self.d+self.c)
        return n,n+16*self.d

    def result(self):
        d,c=self.d,self.c
        if not (1<=d<=64 and 1<=c<=64 and 0<=self.label<c and self.op in (0,1,2)
                and (self.op or self.label==0)):
            return 2,None
        if len(self.inverse)!=d*d or len(self.weights)!=d*c or len(self.x)!=d:
            return 1,None
        if not admissible(self.inverse+self.weights+self.x):
            return 2,None
        p,w=self.inverse,self.weights
        scores=vector(w,self.x)
        if self.op:
            u=vector(p,self.x)
            sigma=1. if self.op==1 else -1.
            den=1.+sigma*dot(self.x,u)
            if den<2.**-20:
                return 3,None
            p=tuple(p[i*d+j]+((-sigma*u[i])*uj)/den
                    for i in range(d) for j,uj in enumerate(u))
            residual=tuple(float(i==self.label)-v for i,v in enumerate(scores))
            w=tuple(w[i*d+j]+((sigma*residual[i])*uj)/den
                    for i in range(c) for j,uj in enumerate(u))
            if not admissible(p+w):
                return 3,None
        return 0,pack(p+w+scores)

    def parse(self,data):
        if len(data)!=self.capacities()[0]:
            raise ValueError("response length")
        x=unpack(data)
        n=self.d**2
        return x[:n],x[n:-self.c],x[-self.c:]
