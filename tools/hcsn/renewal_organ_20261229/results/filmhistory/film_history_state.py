"""Minimal finite-memory evidence windows. Pure integer, no labels queried."""
from collections import Counter
from math import isqrt

def check(ok,reason):
    if not ok:raise ValueError(reason)

def winner(bag):
    if len(bag)!=1:return 0
    a,n=next(iter(bag.items()))
    return a if n>=2 else 0

def volume(w):
    return w*(w-1)*(w+4)//6

class FIFO:
    """Each time tick carries one label in 1..alphabet or a blank (0).
    The numeric state is canonical. Observation after the tick is emitted."""
    def __init__(self,w,alphabet=49):
        check(type(w)==int and w>=2 and type(alphabet)==int and alphabet>=2,'domain')
        self.w=w;self.L=alphabet;self.states=1+alphabet*volume(w)
    def pack(self,label,a,b,d):
        if a<=1:return 0
        if d==b:slot=max(0,b-1)
        else:slot=a-1+b*(b-1)//2+d
        return 1+label-1+self.L*(volume(a-1)+slot)
    def unpack(self,state):
        if not state:return (0,0,0,0)
        check(0<state<self.states,'invalid state')
        rank,label=divmod(state-1,self.L)
        lo=2;hi=self.w
        while lo<hi:
            mid=(lo+hi)//2
            if volume(mid)<=rank:lo=mid+1
            else:hi=mid
        a=lo;r=rank-volume(a-1)
        if r<a-1:b=d=r+1 if r else 0
        else:
            z=r-a+1;b=(1+isqrt(1+8*z))//2;d=z-b*(b-1)//2
        return label+1,a,b,d
    def advance(self,state,label=0,delta=1):
        """delta-1 blank ticks, then label (or a final blank)."""
        check(type(label)==int and 0<=label<=self.L and type(delta)==int and delta>=1,'event')
        old,a,b,d=self.unpack(state)
        a=max(0,a-delta);b=max(0,b-delta);d=max(0,d-delta)
        if label:
            d=d if old==label else a
            b=a;a=self.w;old=label
        return self.pack(old,a,b,d)
    def emit(self,state):
        label,a,b,d=self.unpack(state)
        return label if b and not d else 0

class Local:
    """Window over observations of this key only. No blank ticks."""
    def __init__(self,w,alphabet=49):
        check(type(w)==int and w>=2 and type(alphabet)==int and alphabet>=2,'domain')
        self.w=w;self.L=alphabet;self.states=1+alphabet*w
    def advance(self,state,label):
        check(1<=label<=self.L and 0<=state<self.states,'event')
        if not state:return label+self.L*(self.w-2)
        left,old=divmod(state-1,self.L)
        return label+self.L*(min(left+1,self.w-1) if old+1==label else 0)
    def emit(self,state):
        return state-self.L*(self.w-1) if state>self.L*(self.w-1) else 0

class FirstRun:
    """LIFO push/pop, without revealing the removed label."""
    def __init__(self):
        self.size=0;self.label=0;self.run=0
    def push(self,label):
        check(type(label)==int and label>0,'positive symbol')
        if not self.size:self.label=label
        if self.size==self.run and label==self.label:self.run+=1
        self.size+=1
    def pop(self):
        check(self.size>0,'underflow')
        self.size-=1;self.run=min(self.run,self.size)
        if not self.size:self.label=0
    def emit(self):
        return self.label if self.size==self.run and self.size>=2 else 0
