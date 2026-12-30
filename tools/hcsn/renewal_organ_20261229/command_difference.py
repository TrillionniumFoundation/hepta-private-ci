"""Incremental longest-path closure for top-one protection under bias-only direct edits."""
from itertools import product
from hashlib import sha256
from random import Random
import numpy as np
import json

def check(v,why):
    if not v:raise ValueError(why)

class Difference:
    def __init__(self,bias,Q=2**31,S=2**24):
        b=np.asarray(bias,dtype='<i8')
        check(0<Q<=2**31 and 0<S<=2**24 and b.ndim==1 and 1<=len(b)<=10
              and b.min()>=-Q and b.max()<=Q,'domain')
        self.limit=Q
        self.S=S
        self.initial=b.copy()
        self.m=len(b)
        # Node m is fixed zero. Arc i->j of length c requires d_j >= d_i+c.
        lo=np.r_[-Q-b,0]
        hi=np.r_[Q-b,0]
        self.F=lo[None,:]-hi[:,None]
        np.fill_diagonal(self.F,0)
        self.n=0

    def add(self,scores,j):
        m=self.m
        check(0<=j<m and len(scores)==m,'target')
        # Tie goes to smaller index. Take ceilings in unbounded integer arithmetic.
        s=list(map(int,scores))
        w=[-((s[j]-s[i]-int(i<j))//self.S) for i in range(m)]
        check(max(map(abs,w))<2**50,'score gap')
        # All new arcs end at j. A maximal walk can drop all nonpositive cycles.
        via=(self.F[:,:m]+np.array(w,dtype='<i8')[None,:]).max(axis=1)
        if via[j]>0:return False
        self.F=np.maximum(self.F,via[:,None]+self.F[j:j+1])
        self.n+=1
        return True

    def solve(self):
        m=self.m;F=self.F
        R=max(0,int(F[m,:m].max()),int(F[:m,m].max()),(int(F[:m,:m].max())+1)//2)
        x=np.maximum(F[m],F[:m].max(0)-R)
        check(int(x[m])==0 and int(abs(x[:m]).max())==R and
              (x[:,None]+F<=x[None,:]).all(),'closure')
        b=x[:m]+self.initial
        check((abs(b)<=self.limit).all(),'bias')
        return b,R

    def snapshot(self):
        return sha256(self.F.astype('<i8').tobytes()).hexdigest()

def exhaust():
    rnd=Random(6291355)
    attempts=accepted=rejected=branches=0
    ties=halves=0
    for m in (1,2,3,4):
        for Q in (1,2,3):
            all_bias=list(product(range(-Q,Q+1),repeat=m))
            for S in (1,2,5):
                for j in range(24):
                    origin=all_bias[rnd.randrange(len(all_bias))]
                    table=Difference(origin,Q,S)
                    choices=all_bias.copy()
                    for _ in range(10):
                        before=table.snapshot()
                        s=[rnd.randint(-2*Q*S,2*Q*S) for i in range(m)]
                        target=rnd.randrange(m)
                        def winner(b):
                            a=[u+S*(p-q) for u,p,q in zip(s,b,origin)]
                            return a.index(max(a))
                        attempts+=1
                        branches+=len(choices)
                        good=[b for b in choices if winner(b)==target]
                        ok=table.add(s,target)
                        check(ok==bool(good),'admission')
                        if ok:
                            accepted+=1
                            choices=good
                        else:
                            rejected+=1
                            check(table.snapshot()==before,'reject mutation')
                        solution,cost=table.solve()
                        def radius(b):return max(abs(u-v) for u,v in zip(b,origin))
                        minimum=min(map(radius,choices))
                        opt=[b for b in choices if radius(b)==minimum]
                        check(cost==minimum and tuple(solution.tolist())==min(opt) and
                              tuple(solution.tolist())==tuple(map(min,zip(*opt))),'least assignment')
                        ties+=int(len(opt)>1)
                        halves+=int(int(table.F[:m,:m].max())%2==1)
    return dict(attempts=attempts,feasible=accepted,rejected=rejected,assignments_checked=branches,
                tied_minimum=ties,odd_gap=halves,gradients=0,passes=True)

if __name__=='__main__':print(json.dumps(exhaust(),indent=2,sort_keys=True))
