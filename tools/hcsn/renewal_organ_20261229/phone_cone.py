"""Exact lexicographic movement toward manually proposed rows with protected choices."""
from functools import lru_cache
from itertools import product
from hashlib import sha256
import json,random

def check(ok,why):
    if not ok:raise ValueError(why)

class Bins:
    """For each threshold t=1..R, Boolean x(c,t) means movement[c]>=t."""
    def __init__(self,m,R):
        self.m=m
        self.R=R
        self.top=m*R+1
        self.adj=[set() for _ in range(2*self.top)]
        self.clause(self.top,self.top)
        for i in range(m):
            for t in range(1,R):self.clause(-self.lit(i,t+1),self.lit(i,t))

    def lit(self,i,t):
        if t<=0:return self.top
        if t>self.R:return -self.top
        return i*self.R+t

    def index(self,v):
        return v-1 if v>0 else self.top-v-1

    def clause(self,u,v):
        self.adj[self.index(-u)].add(self.index(v))
        self.adj[self.index(-v)].add(self.index(u))

    def build(self,rows):
        # rows = (integer parent scores, integer proposed scores, desired winner)
        strongest={}
        self.constraints=0
        self.binding=0
        R=self.R
        for p,s,j in rows:
            p=tuple(map(int,p))
            s=tuple(map(int,s))
            j=int(j)
            check(len(p)==len(s)==self.m and 0<=j<self.m,'shape')
            for h in range(self.m):
                if h==j:continue
                self.constraints+=1
                c=R*(p[j]-p[h])-int(h<j)
                a=s[j]-p[j]
                b=p[h]-s[h]
                if c+R*min(a,0)+R*min(b,0)>=0:continue
                self.binding+=1
                for k in range(R+1) if a else (0,):
                    # At this end of a prefix/suffix the requirement on h is weakest.
                    if a>0:trigger=-self.lit(j,k+1)
                    elif a<0:trigger=self.lit(j,k)
                    else:trigger=self.top
                    d=c+a*k
                    if b>0:
                        bound=-(d//b)
                        if bound>0:
                            z=trigger,h,1
                            strongest[z]=max(strongest.get(z,0),bound)
                    elif b<0:
                        bound=d//(-b)
                        if bound<R:
                            z=trigger,h,-1
                            strongest[z]=min(strongest.get(z,R),bound)
                    elif d<0:self.clause(-trigger,-self.top)
        for (trigger,h,sign),v in strongest.items():
            end=self.lit(h,v) if sign>0 else -self.lit(h,v+1)
            self.clause(-trigger,end)
        self.close()

    def close(self):
        n=len(self.adj)
        rev=[[] for _ in range(n)]
        for u,edges in enumerate(self.adj):
            for v in edges:rev[v].append(u)
        order=[]
        seen=set()
        for root in range(n):
            if root in seen:continue
            stack=[root]
            while stack:
                u=stack.pop()
                if u<0:order.append(~u);continue
                if u in seen:continue
                seen.add(u)
                stack.append(~u)
                stack.extend(v for v in self.adj[u] if v not in seen)
        comp=[-1]*n
        covers=[]
        for u in reversed(order):
            if comp[u]!=-1:continue
            i=len(covers)
            todo=[u]
            group=0
            while todo:
                v=todo.pop()
                if comp[v]!=-1:continue
                comp[v]=i
                group|=1<<v
                todo.extend(rev[v])
            covers.append(group)
        deps=[set() for _ in covers]
        for u,edges in enumerate(self.adj):
            for v in edges:
                check(comp[u]<=comp[v],'component order')
                if comp[u]!=comp[v]:deps[comp[u]].add(comp[v])
        for i in reversed(range(len(covers))):
            for z in deps[i]:covers[i]|=covers[z]
        self.uf=any(comp[i]==comp[i+self.top] for i in range(self.top))
        self.bits=[covers[k] for k in comp]
        self.components=len(covers)
        self.edges=sum(map(len,self.adj))
        self.calls=0

    def feasible(self,pins):
        self.calls+=1
        if self.uf:return False
        mask=self.bits[self.index(self.top)]
        for p in pins:mask|=self.bits[self.index(p)]
        return not (mask&(mask>>self.top))

    def best(self):
        if not self.feasible([]):return None
        def last(lo,test):
            hi=self.R+1
            while hi-lo>1:
                t=(lo+hi)//2
                if test(t):lo=t
                else:hi=t
            return lo
        floor=last(0,lambda k:self.feasible([self.lit(i,k) for i in range(self.m)]))
        pins=[self.lit(i,floor) for i in range(self.m)]
        result=[]
        for i in range(self.m):
            j=last(floor,lambda k:self.feasible(pins+[self.lit(i,k)]))
            pins.extend([self.lit(i,j),-self.lit(i,j+1)])
            result.append(j)
        check(min(result)==floor and self.feasible(pins),'solution')
        return tuple(result)

def winner(p,s,r,R):
    return max(range(len(r)),key=lambda i:(R-r[i])*int(p[i])+r[i]*int(s[i]))

def valid(rows,r,R):
    return all(winner(p,s,r,R)==j for p,s,j in rows)

def oracle(m,R,rows):
    model=Bins(m,R)
    model.build(rows)
    got=model.best()
    sol=[]
    for r in product(range(R+1),repeat=m):
        exact=valid(rows,r,R)
        fixed=[p for i,j in enumerate(r) for p in (model.lit(i,j),-model.lit(i,j+1))]
        check(model.feasible(fixed)==exact,'feasibility')
        if exact:sol.append(r)
    want=max(sol,key=lambda r:(min(r),r),default=None)
    check(got==want,'lexicographic')
    return got,(R+1)**m

def verify():
    cases=total=empty=variable=0
    def one(m,R,rows):
        nonlocal cases,total,empty,variable
        got,n=oracle(m,R,rows)
        cases+=1
        total+=n
        empty+=got is None
        if got is not None:variable+=min(got)!=max(got)
    for a,b,c,d,j in product(range(-1,2),range(-1,2),range(-1,2),range(-1,2),(0,1)):
        one(2,4,[((a,b),(c,d),j)])
    gen=random.Random(7931)
    for m,R in ((2,6),(3,5),(4,3)):
        for i in range(270):
            rows=[]
            fixed=[gen.randrange(R+1) for j in range(m)]
            for k in range(gen.randint(0,8)):
                p=tuple(gen.randint(-7,7) for _ in range(m))
                s=tuple(gen.randint(-7,7) for _ in range(m))
                j=gen.randrange(m) if i%2 else winner(p,s,fixed,R)
                rows.append((p,s,j))
            one(m,R,rows)
    return dict(cases=cases,all_integer_vectors=total,infeasible=empty,nonuniform=variable,
                mismatching_feasibility=0,mismatching_best=0)
if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True,indent=2))
