"""Finite Bellman tables. Costs count taps, including save and undo."""
from functools import lru_cache
from itertools import permutations
from math import factorial
from fractions import Fraction
from collections import Counter

INF=10**19
OPS=('probe','next','clear','save')
FACTORIAL=tuple(factorial(n) for n in range(11))


def pattern(target):
    ids={}
    return tuple(ids.setdefault(x,len(ids)) for x in target)


def shapes():
    def all_patterns(p):
        if len(p)==4:yield p
        else:
            for j in range(max(p)+2):
                yield from all_patterns(p+(j,))
    yield from all_patterns((0,))


def placements(target):
    """Rank order of unseen glyphs. Ignore names of all non-target effects."""
    r=len(set(target))
    for positions in permutations(range(10),r):
        labels=[-1]*10
        for j,i in enumerate(positions):labels[i]=j
        yield tuple(labels)


def remove(mask,y):
    return mask&~(1<<y) if y>=0 else mask


def unseen(mask,y):
    return (mask>>y)&1


class Bellman:
    """Uniform prior. Value is sum over k! bijections, worst cost and action."""
    def __init__(self,target):
        self.target=target
        self.r=len(set(target))
        self.full=(1<<self.r)-1
        self.table={}

    def solve(self,k=None,missing=None,length=0,valid=True,limit=None):
        if k is None:k=10
        if missing is None:missing=self.full
        if k<=1:missing=0
        # With no new query, clearing after another known press wastes that press.
        base=self._continue(k,missing,length,valid,limit)
        if length and (limit is None or limit>0):
            v=self._continue(k,missing,0,True,None if limit is None else limit-1)
            if v[0]<INF:
                base=min(base,(FACTORIAL[k]+v[0],1+v[1],'clear'))
        return base

    def _continue(self,k,m,l,valid,b):
        state=(k,m,l,valid,b)
        if state in self.table:return self.table[state]
        waste=(INF,INF,'fail')
        if l==4 or (b is not None and b<6-l):
            if valid and l==4 and (b is None or b>=2):
                return (2*FACTORIAL[k],2,'save')
            return waste
        nxt=self.target[l]
        choose=waste
        decrement=None if b is None else b-1
        if valid and not unseen(m,nxt):
            cost,worst,_=self._continue(k,m,l+1,True,decrement)
            if cost<INF:choose=min(choose,(FACTORIAL[k]+cost,1+worst,'next'))
        if m:
            total=FACTORIAL[k]
            maximum=0
            outcomes=[(a,1) for a in range(self.r) if unseen(m,a)]
            others=k-len(outcomes)
            if others:outcomes.append((-1,others))
            for a,n in outcomes:
                cost,worst,_=self.solve(k-1,remove(m,a),l+1,valid and a==nxt,decrement)
                if cost>=INF:
                    total=INF
                    break
                total+=cost*n
                maximum=max(maximum,worst)
            if total<INF:choose=min(choose,(total,maximum+1,'probe'))
        self.table[state]=choose
        return choose


def independent(target,budget):
    """Separate finite-horizon DP. Include clear after known writes and known wrong taps."""
    target=tuple(target)
    alphabet=frozenset(range(10))
    @lru_cache(None)
    def solve(missing,other,length,clean,b):
        k=len(missing)+other
        cap=factorial(k)
        if not b:return INF
        if length==4 and clean:
            return 2*cap if b>=2 else INF
        if b<6-length or (not clean and b<7):return INF
        if k==1 and missing:
            return solve(frozenset(),1,length,clean,b)
        choices=[]
        if length:
            choices.append(cap+solve(missing,other,0,True,b-1))
        if length<4:
            x=target[length]
            if clean and x not in missing:
                choices.append(cap+solve(missing,other,length+1,True,b-1))
            # A known wrong effect, if any, cannot generate a new identity.
            if 10-k>int(clean and x not in missing):
                choices.append(cap+solve(missing,other,length+1,False,b-1))
            if k>=2 and missing:
                vals=sum(solve(missing-{a},other,length+1,clean and x==a,b-1)
                         for a in missing)
                if other:vals+=other*solve(missing,other-1,length+1,False,b-1)
                choices.append(cap+vals)
        return min([INF,*choices])
    return solve(frozenset(target),10-len(set(target)),0,True,budget)
