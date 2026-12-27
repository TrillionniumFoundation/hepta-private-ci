"""Post-hoc diagnosis. Never changes the frozen screen or its published denominator."""
from pool import *
from ablate import remaining
from mix import Union
from rounds import solve,refine,Ordered,Constraints,M,reduced
from matrix import Kernel,lcm

class Limited(Constraints):
    def __init__(self,p,old,batch):
        self.p=p
        self.old=old
        self.batch=batch
        self.g=g=Game(p,retime(p,old))
        self.flow=flow=Union(p,batch)
        assert all(r.path in g.fees for r in flow.table)
        self.trees=list(flow.pure()) if flow.size()<=256 else [t for _,t in batch]
        assert len(self.trees)==len(set(self.trees))
        self.idx={t:j for j,t in enumerate(self.trees)}
        assert all(t in self.idx for w,t in batch)
        self.unit=100*lcm(*(r.fee.denominator for r in tuple(flow.table)+old))
        self.knots=sorted({int(self.unit*(r.fee+s)) for r in tuple(flow.table)+old for s in (-1,1)})
        g.T=len(self.knots)
        self.proc=Kernel(g,WIDE)
        self.d=self.proc.d*self.unit
        self.cache={}
        self.origin=np.stack([self.z(r) for r in old],axis=2)
        self.targets=[]
        for t in self.trees:
            check(p,t)
            stop={r.path:r for r in t}
            chosen=[]
            for x in g.base:
                a,=[stop[x.path[:k]] for k in range(len(x.path)+1) if x.path[:k] in stop]
                assert a.fee<=x.fee and a.n<=x.n
                chosen.append(a)
            self.targets.append(tuple(chosen))
        self.A=np.stack([np.stack([self.z(r) for r in u],axis=2)-self.origin
                         for u in self.targets],axis=3)
        self.n=len(self.trees)



def fit(p,t,mode):
    v=attempt(p,t,mode)
    if v[-1]['ok']:
        return True,v[-1]['level']
    z=Graph(p,t)
    try:
        d,mask=reduced(z)
        if mode=='bp':
            d,_=z.train(mask)
    except (RuntimeError,np.linalg.LinAlgError):
        return False,'numerics'
    return (d is not None and verify(p,t,d)[0]),'reduced'

def column(s,ids,goal,support):
    test=Ordered(s)
    b,x,proof=solve(s,ids)
    if sum(q>0 for q in x)>support:
        return None,proof
    passed,tested=test.fixed(s.costs(x),goal,M)
    if not passed:
        x,_=refine(test,x,ids,goal)
    if x is not None and sum(q>0 for q in x)<=support:
        assert test.fixed(s.costs(x),goal,M)[0]
        return x,proof
    return None,proof

def solve_limited(s,mode,goal):
    start=clock()
    valid=set()
    invalid=set()
    calls=[]
    def decide(j):
        ok,k=fit(s.p,s.trees[j],mode)
        calls.append([j,ok,k])
        (valid if ok else invalid).add(j)
    n=len(s.batch)
    for w,t in s.batch:
        decide(s.idx[t])
    x,proof=column(s,valid,goal,n)
    base=len(calls)
    while x is None and len(calls)-base<24:
        active=sorted(set(range(s.n))-invalid)
        if not set(active)-valid:
            break
        lo,y,aux=solve(s,active)
        possible=sorted(set(active)-valid,key=lambda j:-y[j])
        if y[possible[0]]==0:
            break
        decide(possible[0])
        if calls[-1][1]:
            x,proof=column(s,valid,goal,n)
    detail=dict(test=mode,calls=calls,ok=x is not None,dual=proof['high'])
    if x is not None:
        assert all(j in valid for j,d in enumerate(x) if d)
        assert sum(bool(d) for d in x)<=n
        detail.update(support=sum(bool(d) for d in x),common=str(s.direct(x)),
                      weights=[[j,d] for j,d in enumerate(x) if d])
    return detail,(clock()-start)/1.e9

if __name__=='__main__':
    out=[]
    for i,p,old,batch,goal,count,external in remaining():
        s=Limited(p,old,batch)
        row=dict(i=i,parts=len(batch),size=count,external=external,goal=str(goal))
        for m in ('edit','bp'):
            note,duration=solve_limited(s,m,goal)
            row[m]=note
            print(i,m,note['ok'],len(note['calls']),note.get('support'),duration,flush=True)
        out.append(row)
    print(record('revisit.json',out,sys.argv[1]))
