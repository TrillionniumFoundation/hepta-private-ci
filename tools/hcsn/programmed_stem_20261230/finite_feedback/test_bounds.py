from weights import *
from bounds import *
from itertools import combinations,product
from math import sqrt
from collections import Counter

def test():
    calls=Counter()
    for M in range(12):
        for K in range(M+1):
            for n in range(M+1):
                sample=Counter(sum(i<K for i in s) for s in combinations(range(M),n))
                for x in range(n+1):
                    demand(tail(M,K,n,x)==sum(v for k,v in sample.items() if k>=x))
                    calls['tails']+=1
                for den in (2,3,5,20,DEN):
                    bad=sum(v for k,v in sample.items() if lower(M,n,k,den)>K)
                    demand(den*bad<=comb(M,n))
                    calls['coverage']+=1
    for M in range(8):
        for population in product((-1,0,1),repeat=M):
            for n in range(M+1):
                d=population[:n]
                r=bound(M,n,d.count(1),d.count(-1))
                demand(r['minimum']<=sum(population))
                if n==M:
                    demand(r['confidence']==sum(population))
                calls['completions']+=1
    native=Native()
    for t in product(range(-2,3),range(-2,3),range(2)):
        a,b,c=t
        demand(native.accept(a,b,c)==(min(a,b)>0 and c==0))
    calls['native']=native.calls['accept']
    def value(p,beta,dt):
        return p-1-beta*dt*(sqrt(1+p*(1-p)/dt)-1)
    for dt in (1/1024,1/16,1,16):
        for beta in (0,1,1.5,2):
            v=[value(p/1000,beta,dt) for p in range(1001)]
            demand(all(y>x for x,y in zip(v,v[1:])))
            calls['monotonic_steps']+=len(v)-1
    demand(value(.1,3,1)<value(0,3,1))
    for v in ((-1,0,0,0),(2,3,0,0),(1,1,1,1),(3,2,True,0),(2,2,1,-1)):
        try:
            bound(*v)
        except ValueError:
            calls['typed_rejection']+=1
        else:
            raise AssertionError()
    return dict(counts=calls,alpha_denominator=DEN,authority='DENY_ALL',executed=False)
if __name__=='__main__':
    print(json.dumps(test(),sort_keys=True,indent=1))
