"""Unrestricted integer dot products and a separate stable-sort apportionment."""
import ctypes as ct
from struct import Struct
from age_fields import Q,check


def dot(u,v):
    return sum(a*b for a,b in zip(u,v,strict=True))


def exact_step(x,p,r,cumulative):
    mass = [dot(x,column) for column in zip(*p)]
    check(sum(mass)==Q*Q)
    base,rem = zip(*(divmod(z,Q) for z in mass))
    spare = Q-sum(base)
    order = sorted(range(len(x)),key=rem.__getitem__,reverse=True)
    rank = [0]*len(x)
    new = list(base)
    for k,i in enumerate(order):
        rank[i]=k
        if k<spare:
            new[i]+=1
    check(sum(new)==Q and 0<=spare<len(x))
    reward = dot(x,r)
    trace = (*new,*base,*rem,*rank,spare,*divmod(reward,Q),*divmod(cumulative+reward,Q))
    # Local TV has denominator Q^2. Sum of the positive rounding errors.
    moved = sum(max(0,Q*z-y) for z,y in zip(new,mass))
    check(4*moved<=len(x)*Q,"Hamilton error")
    tied = 0<spare<len(x) and rem[order[spare-1]]==rem[order[spare]]
    return trace,moved,tied,max(max(mass),reward).bit_length()


class Bridge:
    def __init__(self,fn,field,m,split):
        self.fn = fn
        self.field = field
        self.split = split
        self.m = m
        self.inputs = Struct("<%dQ"%(m+3))
        self.outputs = Struct("<%dQ"%(4*m+5))
        self.dst = ct.create_string_buffer(self.outputs.size)

    def activate(self,x,q,r):
        check(len(x)==self.m)
        buf = self.inputs.pack(*x,self.split,q,r)
        check(self.fn(self.field,len(self.field),buf,len(buf),self.dst,self.outputs.size)==0,
              "native rejection")
        return self.outputs.unpack_from(self.dst)
