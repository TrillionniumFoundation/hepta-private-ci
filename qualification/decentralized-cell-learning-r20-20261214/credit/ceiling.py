"""Exact maximum V2 mixture capital over all permutations of nonnegative ceilings."""
from collections import Counter
from functools import lru_cache
from fractions import Fraction as F
from itertools import permutations, combinations_with_replacement
from math import prod

BETS=tuple(F(1,1<<j) for j in range(1,8))

def predict(n,total):
    if not n:
        return F(0)
    base=1<<(n+1).bit_length()
    return F(min(max(0,(total*base)//(2*n)),base//2),base)

def exact(values):
    wealth=[F(1)]*8
    total=F(0)
    for n,value in enumerate(values):
        bets=(*BETS,predict(n,total))
        wealth=[w*(1+b*value) for w,b in zip(wealth,bets,strict=True)]
        total+=value
    return sum(wealth)/8

class OrderDP:
    """Labels v encode the clean gain v / unit after normalisation."""
    def __init__(self,labels,unit,perfect,allowance):
        assert 0<perfect<=unit and labels and all(0<=z<=perfect for z in labels)
        freq=Counter(labels)
        self.keys=tuple(sorted(set(freq)|{perfect}))
        self.initial=tuple(freq[v] for v in self.keys)
        self.unit=unit
        self.size=len(labels)
        self.perfect=perfect
        self.extra=allowance
        grid=1<<(self.size+allowance).bit_length()
        self.Q=grid*unit
        self.direct=tuple(prod(1+b*F(x,unit) for x in labels) for b in BETS)
        @lru_cache(maxsize=None)
        def solve(state):
            if not any(state):
                return (1,None)
            n=sum(state)-1
            s=sum(x*h for x,h in zip(self.keys,state))
            B=1<<(n+1).bit_length()
            best=0
            arg=None
            for i,x in enumerate(self.keys):
                if not state[i]:
                    continue
                older=state[:i]+(state[i]-1,)+state[i+1:]
                p=0 if n==0 else min(B//2,(s-x)*B//(2*n*unit))
                factor=self.Q+x*p*(grid//B)
                candidate=solve(older)[0]*factor
                if candidate>best:
                    best,arg=candidate,i
            return best,arg
        self.solve=solve

    def bound(self,additional=0):
        assert 0<=additional<=self.extra
        state=self.initial[:-1]+(self.initial[-1]+additional,)
        top=self.solve(state)[0]
        adaptive=F(top,self.Q**sum(state))
        fixed=[w*(1+b*F(self.perfect,self.unit))**additional for w,b in zip(self.direct,BETS)]
        order=[]
        while any(state):
            i=self.solve(state)[1]
            order.append(self.keys[i])
            state=state[:i]+(state[i]-1,)+state[i+1:]
        order.reverse()
        value=(adaptive+sum(fixed))/8
        assert exact(F(v,self.unit) for v in order)==value
        return value,order

def search(labels,scale,replay,limit=40):
    unit=16*scale
    dp=OrderDP(labels,unit,16,limit)
    target=40
    def witness(k):
        value,path=dp.bound(k)
        assert sorted(path)==sorted(labels+[16]*k)
        check=replay([F(v,unit) for v in path])
        assert check==value
        return dict(extra=k,wealth=str(value),approx=float(value),path=path)
    zero=witness(0)
    first=next(k for k in range(limit+1) if dp.bound(k)[0]>=target)
    result=dict(unit=unit,frequencies={str(k):v for k,v in sorted(Counter(labels).items())},
        maximum=zero,first_can_reach=witness(first),before=witness(first-1) if first else None,
        states=dp.solve.cache_info().currsize)
    dp.solve.cache_clear()
    return result

def test():
    # All 0 / 1/2 / 1 sequences through length six, every prefix.
    num=0
    states=0
    for n in range(1,7):
        for labels in combinations_with_replacement((0,1,2),n):
            dp=OrderDP(labels,2,2,0)
            best,_=dp.bound()
            ctrl=[]
            for path in sorted(set(permutations(labels))):
                ctrl.append(exact(F(v,2) for v in path))
                num+=1
            assert max(ctrl)==best
            states+=1
            dp.solve.cache_clear()
    assert num==sum(3**n for n in range(1,7))
    return dict(multisets=states,permutations=num)

def savings(labels,parent_prices,replay):
    """Necessary savings. All costs here use the unit-cap contract."""
    assert len(labels)==len(parent_prices)==40 and all(0<=p<=1 for p in parent_prices)
    N=65536
    def boundary(call):
        # Strictly separate the two grid endpoints by exact arithmetic.
        lo,hi=0,N
        assert call(lo)<40<=call(hi)
        while hi-lo>1:
            m=(lo+hi)//2
            if call(m)<40:
                lo=m
            else:
                hi=m
        a,b=call(lo),call(hi)
        assert a<40<=b
        return dict(lower=str(F(lo,N)),upper=str(F(hi,N)),lower_wealth=str(a),upper_wealth=str(b),
                    low_approx=float(a),high_approx=float(b))
    extended=(*BETS,F(1,2))
    def jensen(k):
        mean=(F(sum(labels),16*len(labels))+F(k,N))/2
        return sum((1+b*mean)**len(labels) for b in extended)/8
    def uniform(k):
        values=[n*N+16*k for n in labels]
        dp=OrderDP(values,32*N,16*(N+k),0)
        value,path=dp.bound()
        dp.solve.cache_clear()
        assert sorted(values)==sorted(path)
        assert replay([F(v,32*N) for v in path])==value
        return value
    optimistic=[(F(n,16)+p)/2 for n,p in zip(labels,parent_prices,strict=True)]
    local=sum(prod(1+b*x for x in optimistic) for b in extended)/8
    return dict(mean_positive_saving_necessary_jensen=boundary(jensen),
        uniform_task_saving_limit_exact_grid=boundary(uniform),
        free_candidate_partial_prices_upper=str(local),free_candidate_upper_approx=float(local),
        mean_parent_price=str(sum(parent_prices)/len(labels)))
