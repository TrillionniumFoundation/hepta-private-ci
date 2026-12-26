"""Hierarchical mixture of complete prunings. Only one pending credit is unknown."""
from functools import lru_cache
import os

from overlap import LOCK as PRODUCT,WORD
from quarter_bare import mapped
from sense_prepare import check

LOCK = "4246e868625fe624f70d28b5a6983023ff14a7b785b956bc5799c6b3f7d9d185"
SCALE = 1<<24
ONE = (WORD,0)
BAD = (1<<64)-1
SHAPE = (4,4,3)


class Mixer:
    def __init__(self,folder,existing):
        self.keep = []
        try:
            self.product = mapped(existing,PRODUCT,"overlap",self.keep)["overlap_product"]
            ops = mapped(folder,LOCK,"prune",self.keep)
            self.blend,self.robust = ops["prune_merge"],ops["prune_robust"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.keep:
            os.close(self.keep.pop())

    def update(self,w,q,d):
        if not d:
            return w
        m,e = w
        word,shift = divmod(self.product(m,q,d+1088),4)
        check(WORD<=word<2*WORD,"relative product")
        return word,e+shift-2


def normalized(m,e):
    delta = m.bit_length()-41
    return (m>>delta if delta>=0 else m<<(-delta)),e+delta


def multiply(x,y):
    return normalized(x[0]*y[0],x[1]+y[1]-40)


def node(skip,buy,children):
    # Prior for skip, buy and keep is 1:1:2 at a stop.
    # A nonterminal node splits with probability 1/2 before seeing any data.
    parts = (skip,buy,(WORD,1))
    if children is not None:
        m,e = children
        parts += ((m,e+2),)
    exponent = max(p[1] for p in parts)
    scaled = tuple(m>>(exponent-e) for m,e in parts)
    total = normalized(sum(scaled),exponent-(2 if children is None else 3))
    weights = tuple(m>>13 for m in scaled)
    if children is None:
        weights += (0,)
    return total,weights


def error(n,nodes=69,depth=3):
    return (depth+1)*((5*n+6*nodes)/WORD+4/(1<<27)+1/SCALE)


@lru_cache(maxsize=256)
def path(keys,shape):
    return [(keys[:j],tuple(keys[:j]+(i,) for i in range(shape[j])) if j<len(shape) else ())
            for j in range(len(shape),-1,-1)]


class Forest:
    def __init__(self,gate,q,shape=SHAPE):
        check(q in (2048,4096,8192,16384,32768,65536) and shape in (SHAPE,(2,2),()),"parameters")
        self.gate = gate
        self.q = q
        self.shape = shape
        self.n = 0
        self.states = {}
        self.defaults = {False:(ONE,ONE,*node(ONE,ONE,None)),True:(ONE,ONE,*node(ONE,ONE,ONE))}

    def _alter(self,keys,b,g):
        check(b in (0,1) and -1088<=g<=960 and len(keys)==len(self.shape)
              and all(0<=j<w for j,w in zip(keys,self.shape,strict=True)),"event")
        previous = []
        for k,kids in path(keys,self.shape):
            current = self.states.get(k)
            previous.append((k,current))
            u,v,_,_ = current or self.defaults[bool(kids)]
            u = self.gate.update(u,self.q,-b*g)
            v = self.gate.update(v,self.q,(1-b)*g)
            agg = None
            if kids:
                agg = ONE
                for child in kids:
                    h = self.states.get(child)
                    if h:
                        agg = multiply(agg,h[2])
            self.states[k] = u,v,*node(u,v,agg)
        return previous

    def add(self,event,g):
        self._alter(*event,g)
        self.n += 1

    def predict(self,event):
        keys,b = event
        value = 0
        for k,kids in path(keys,self.shape):
            weights = self.states.get(k,self.defaults[bool(kids)])[3]
            value = self.gate.blend(*weights,b,value)
            check(value<=SCALE,"valid blend")
        return value

    def hypothetical(self,event,prior,g):
        changed = self._alter(*prior,g)
        try:
            return self.predict(event)
        finally:
            for k,before in changed:
                if before is None:
                    del self.states[k]
                else:
                    self.states[k] = before

    def propose(self,event,prior,span):
        check(0<=span<=1024,"width")
        if prior is None:
            value = self.predict(event)
            return value,value,value
        a = self.hypothetical(event,prior,-64-span)
        b = self.hypothetical(event,prior,-64+span)
        p = self.gate.robust(a,b)
        check(min(a,b)<=p<=max(a,b),"weighted interval")
        return p,a,b

    def wealth(self):
        return self.states.get((),self.defaults[bool(self.shape)])[2]
