"""Exact finite-law NDU compiler. Fractions carry all mathematical coefficients."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction as F
from bisect import bisect_right
from itertools import combinations
from math import isfinite
import json


def rat(x):
    if isinstance(x,F):return x
    if isinstance(x,float):return F(str(x))
    return F(x)


def clip(x,lo,hi):return max(lo,min(hi,x))


def mid(lo,hi):
    if lo is None:return F(0) if hi is None else hi-1
    return lo+1 if hi is None else (lo+hi)/2


def cells(knots):
    edge=(None,)+tuple(knots)+(None,)
    return zip(edge,edge[1:])


@dataclass(frozen=True)
class PWL:
    knots:tuple[F,...]
    lines:tuple[tuple[F,F],...]

    def __post_init__(self):
        assert len(self.lines)==len(self.knots)+1
        assert tuple(sorted(set(self.knots)))==self.knots
        for i,k in enumerate(self.knots):
            p,q=self.lines[i:i+2]
            assert p[0]*k+p[1]==q[0]*k+q[1]

    def line(self,x):return self.lines[bisect_right(self.knots,x)]

    def __call__(self,x):
        x=rat(x);m,b=self.line(x)
        return m*x+b

    def hinge(self):
        return dict(slope=str(self.lines[0][0]),bias=str(self.lines[0][1]),
            knots=[str(k)for k in self.knots],weights=[str(self.lines[i+1][0]-self.lines[i][0])for i in range(len(self.knots))])

    @staticmethod
    def compress(knots,lines):
        ks=[];ls=[lines[0]]
        for k,line in zip(knots,lines[1:]):
            if line!=ls[-1]:ks.append(k);ls.append(line)
        return PWL(tuple(ks),tuple(ls))


def constant(x):return PWL((),((F(0),rat(x)),))


def shifted_clip(x,K):
    x,K=rat(x),rat(K)
    return PWL((-K-x,K-x),((F(0),-K),(F(1),x),(F(0),K)))


def weighted(items):
    items=[(rat(w),f)for w,f in items if w]
    if not items:return constant(0)
    knots=sorted({k for w,f in items for k in f.knots})
    lines=[]
    for lo,hi in cells(knots):
        x=mid(lo,hi);ls=[(w,f.line(x))for w,f in items]
        lines.append((sum(w*m for w,(m,b)in ls),sum(w*b for w,(m,b)in ls)))
    return PWL.compress(knots,lines)


def maximum(functions):
    assert functions
    knots=sorted({k for f in functions for k in f.knots})
    roots=[]
    for lo,hi in cells(knots):
        x=mid(lo,hi);ls=[f.line(x)for f in functions]
        for (m,b),(n,c)in combinations(ls,2):
            if m==n:continue
            v=(c-b)/(m-n)
            if (lo is None or lo<v)and(hi is None or v<hi):roots.append(v)
    knots=sorted(set(knots+roots));lines=[]
    for lo,hi in cells(knots):
        x=mid(lo,hi)
        winner=max(range(len(functions)),key=lambda j:functions[j](x))
        lines.append(functions[winner].line(x))
    return PWL.compress(knots,lines)


def hinge_value(row,x):
    x=rat(x)
    return rat(row['bias'])+rat(row['slope'])*x+sum(rat(w)*max(F(0),x-rat(k))for k,w in zip(row['knots'],row['weights'],strict=True))


def prefix_step(state,reward,gamma,K):
    a,b,lo,hi=map(rat,state);reward,gamma,K=map(rat,(reward,gamma,K))
    return a+b*reward,b*gamma,clip(a-b*K,lo,hi),clip(a+b*K,lo,hi)


def nested(rewards,gamma,K):
    v=F(0);gamma,K=map(rat,(gamma,K))
    for r in reversed(rewards):v=clip(rat(r)+gamma*v,-K,K)
    return v


class FiniteLaw:
    def __init__(self,raw):
        self.K,self.gamma,self.fee=map(rat,(raw['K'],raw['gamma'],raw['fee']))
        assert self.K>0 and 0<self.gamma<=1 and self.fee>=0
        self.objective=raw['objective']
        assert self.objective in ('raw_cash_before_outer_clip','preclipped_cash_instant','bounded_instant')
        self.levels=[]
        for level in raw['levels']:
            out={}
            for key,row in level.items():
                row=[dict(p=rat(z['p']),gross=rat(z['gross']),cost=rat(z['cost']),gap=z['gap'],next=int(z['next']))for z in row]
                assert row and sum(z['p']for z in row)==1
                assert all(z['p']>=0 and z['cost']>=0 and isinstance(z['gap'],bool)for z in row)
                out[int(key)]=tuple(row)
            self.levels.append(out)
        self.T=len(self.levels)
        self.unavailable=set(raw.get('unavailable',[]))
        self.initial={int(k):rat(p)for k,p in raw['initial'].items()}
        assert sum(self.initial.values())==1 and min(self.initial.values())>=0
        assert self.initial.keys()<=self.levels[0].keys()
        for t,level in enumerate(self.levels[:-1]):
            assert all(z['next']in self.levels[t+1]for row in level.values()for z in row)
        if self.objective=='bounded_instant':
            for level in self.levels:
                for row in level.values():
                    for z in row:
                        for action in (1,-1):
                            assert -self.K<=self.payment(z,action)<=self.K, 'instant outside declared bounds'

    def payment(self,atom,action):
        assert action in (1,-1)
        if atom['gap']:return -self.K
        raw=action*atom['gross']-atom['cost']-self.fee
        return clip(raw,-self.K,self.K)if self.objective=='preclipped_cash_instant'else raw


class Compiled:
    def __init__(self,model):
        self.m=model if isinstance(model,FiniteLaw)else FiniteLaw(model)
        m=self.m;K,G,T=m.K,m.gamma,m.T
        self.W={};self.Q={};self.V={};self.first_q={}
        terminal=shifted_clip(0,K)
        for s in range(T-1,-1,-1):
            for t in range(T-1,s,-1):
                for c,row in m.levels[t].items():
                    wait=weighted([(z['p'],terminal if t+1==T else self.W[s,t+1,z['next']])for z in row])
                    q=[wait]
                    for action in (1,-1):
                        q.append(weighted([(z['p'],shifted_clip(G**(t-s)*clip(m.payment(z,action),-K,K),K))for z in row]))
                    self.Q[s,t,c]=tuple(q)
                    self.W[s,t,c]=q[0]if c in m.unavailable else maximum(q)
        for t in range(T-1,-1,-1):
            for c,row in m.levels[t].items():
                q=[G*sum(z['p']*(F(0)if t+1==T else self.V[t+1,z['next']])for z in row)]
                for action in (1,-1):
                    value=F(0)
                    for z in row:
                        b=m.payment(z,action)
                        v=-K if z['gap']else(terminal if t+1==T else self.W[t,t+1,z['next']])(b)
                        value+=z['p']*v
                    q.append(value)
                self.first_q[t,c]=tuple(q)
                self.V[t,c]=q[0]if c in m.unavailable else max(q)
        self.value=sum(p*self.V[0,c]for c,p in m.initial.items())

    def action(self,t,c,first=None):
        if c in self.m.unavailable:return 0
        q=self.first_q[t,c]if first is None else [f(first[1])for f in self.Q[first[0],t,c]]
        return (0,1,-1)[max(range(3),key=lambda j:q[j])]

    def export(self):
        m=self.m
        return dict(schema='hepta.ndu.pwl.v1',objective=m.objective,K=str(m.K),gamma=str(m.gamma),fee=str(m.fee),
            terminal=shifted_clip(0,m.K).hinge(),credit_domain=str(m.K*(1+m.gamma)if m.objective=='raw_cash_before_outer_clip'else m.K),value=str(self.value),
            first=[dict(t=t,cell=c,q=[str(v)for v in q])for(t,c),q in sorted(self.first_q.items())],
            continuation=[dict(s=s,t=t,cell=c,q=[f.hinge()for f in q],v=self.W[s,t,c].hinge())for(s,t,c),q in sorted(self.Q.items())])


def compile_model(model):return Compiled(model)


if __name__=='__main__':
    import sys
    print(json.dumps(compile_model(json.load(sys.stdin)).export(),indent=2))
