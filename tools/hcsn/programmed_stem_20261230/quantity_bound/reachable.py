"""Exact tests for minimum *positive* binary operation count up to three."""
from fractions import Fraction as F
from itertools import combinations,combinations_with_replacement
from functools import lru_cache
from math import isqrt
from collections import defaultdict

FAIL=4

@lru_cache(32768)
def combine(x,y):
    out={x+y,x-y,y-x,x*y}
    if y:out.add(x/y)
    if x:out.add(y/x)
    return frozenset(out)

@lru_cache(65536)
def inverse(t,x):
    # The other child y such that x op y OR y op x equals t. None means every y.
    if not x and not t:return None
    out={t-x,x-t,t+x}
    if x:
        out.update((t/x,t*x))
        if t:out.add(x/t)
    return frozenset(out)

def hit(values,targets):
    return bool(values) and (targets is None or not values.isdisjoint(targets))

class Solver:
    def __init__(self,inventory):
        self.quantities=tuple(map(F,inventory))
        self.x=frozenset(self.quantities)
        self.pairs=defaultdict(int)
        touch=[0]*len(self.quantities)
        masks=[]
        for k,(i,j) in enumerate(combinations(range(len(self.quantities)),2)):
            bit=1<<k
            touch[i]|=bit;touch[j]|=bit
            masks.append((i,j))
            for v in combine(self.quantities[i],self.quantities[j]):
                self.pairs[v]|=bit
        allbits=(1<<len(masks))-1
        self.allowed=[allbits^v for v in touch]
        self.neighbors=[self.allowed[i]&self.allowed[j] for i,j in masks]
        self.first=set(self.pairs)
        for v in self.x:self.first.update(combine(v,v))
        self.doubled=set()
        for v in self.first:self.doubled.update(combine(v,v))

    def mask(self,possible):
        if possible is None:return (1<<len(self.neighbors))-1
        bits=0
        for y in possible:bits|=self.pairs.get(y,0)
        return bits

    def once(self,t):
        v=self.quantities
        if t in self.pairs:return 1
        if len(v)<3:return FAIL
        for i,x in enumerate(v):
            if self.mask(inverse(t,x))&self.allowed[i]:return 2
        if len(v)<4:return FAIL
        # Balanced tree, two disjoint pairs. Possible repeated equal values are distinct mentions.
        for y,left in self.pairs.items():
            right=self.mask(inverse(t,y))
            while right and left:
                bit=left&-left
                if self.neighbors[bit.bit_length()-1]&right:return 3
                left-=bit
        # Chain, outer two leaves i,j then a disjoint inner pair.
        for i,x in enumerate(v):
            possible=inverse(t,x)
            if possible is None:return 3
            for j,y in enumerate(v):
                if i==j:continue
                bits=self.allowed[i]&self.allowed[j]
                for result in possible:
                    if self.mask(inverse(result,y))&bits:return 3
        return FAIL

    def tree2(self,t):
        return any(hit(self.first,inverse(t,x)) for x in self.x)

    def tree(self,t):
        if t in self.first:return 1
        if self.tree2(t):return 2
        if any(hit(self.first,inverse(t,y)) for y in self.first):return 3
        for x in self.x:
            candidates=inverse(t,x)
            if candidates is None or any(self.tree2(v) for v in candidates):return 3
        return FAIL

    def dag(self,t,tree):
        if tree==1 or not self.x or self.x=={F(0)}:return tree
        if tree==2 or t in self.doubled:return 2
        if tree==3:return 3
        # From here t is neither zero nor one because both are in first.
        assert t!=0 and t!=1
        # Outer operation shares a second-step value with itself. Its result is 2v or v*v.
        square=[]
        if t>0:
            a,b=isqrt(t.numerator),isqrt(t.denominator)
            if a*a==t.numerator and b*b==t.denominator:square=[F(a,b),F(-a,b)]
        if any(v in self.doubled or self.tree2(v) for v in [t/2]+square):return 3
        # A leaf x combined with an intermediate y op y.
        if any(hit(self.doubled,inverse(t,x)) for x in self.x):return 3
        # Intermediate u combined with v, where v itself used u and either a leaf or u.
        for u in self.first:
            for v in inverse(t,u):
                ys=inverse(v,u)
                if ys is None or u in ys or hit(self.x,ys):return 3
        return FAIL

    def minimum(self,t):
        t=F(t)
        tree=self.tree(t)
        dag=self.dag(t,tree)
        once=self.once(t)
        assert 1<=dag<=tree<=once<=FAIL
        return dict(once=once,tree=tree,dag=dag,leaf=int(t in self.x))
