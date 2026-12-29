"""Generate primal and dual certificates from user-supplied aggregate readout panels."""
import sys,itertools
import numpy as np
from scipy.optimize import linprog
import json
from fractions import Fraction as F
from pathlib import Path
R=Path(sys.argv[1])
def j(k):return json.loads((R/k).read_bytes())
def need(c,k):
    if not c:raise ValueError(k)
paths='LNVW'
M=j('transfer.json')
M['harth']=j('trial.json')['diagnostic']['metrics']
for arm in M['harth'].values():arm['people']=arm['persons']
def constraints(cap):
    A=[];b=[];names=[]
    def put(name,values,bound):
        names.append(name)
        A.append(list(map(F,values)));b.append(F(bound))
    put('shares',[1,1,1,1,0],1)
    for ix,k in enumerate(paths):put('zero-'+k,[-int(i==ix)for i in range(5)],0)
    for dataset,r in M.items():
        for g in ['people','classes']:
            base=list(map(F,r['S'][g]))
            delta=[]
            for i,v in enumerate(base):
                inc=[F(r[k][g][i])-v for k in paths]
                delta.append(inc)
                put(dataset+'-'+g+'-'+str(i),[-x for x in inc]+[0],min(v-min(base),F(1,20)))
            if g=='people':
                put(dataset+'-mean',[-sum(v)/len(base) for v in zip(*delta)]+[1],0)
        if cap is not None:
            t={k:round(r[k].get('time',r[k].get('score_sec'))*10**6)for k in 'SLNVW'}
            put(dataset+'-time',[F(t[k]-t['S'],t['S'])for k in paths]+[0],F(cap,100))
    return names,A,b
def dot(x,y):return sum(a*b for a,b in zip(x,y,strict=True))
def solve(mat,v):
    rows=[list(r)+[b] for r,b in zip(mat,v,strict=True)]
    for k in range(5):
        ix=next(i for i in range(k,5)if rows[i][k])
        rows[k],rows[ix]=rows[ix],rows[k]
        rows[k]=[j/rows[k][k]for j in rows[k]]
        for i in range(5):
            if i!=k:rows[i]=[v-rows[i][k]*w for v,w in zip(rows[i],rows[k])]
    return [q[-1]for q in rows]
def certify(cap,n):
    names,a,b=constraints(cap)
    ids=[names.index(k)for k in n]
    need(len(set(ids))==5,'basis')
    mat=[a[i]for i in ids]
    rhs=[b[i]for i in ids]
    c=list(map(F,[0,0,0,0,1]))
    x=solve(mat,rhs)
    dual=solve(list(zip(*mat)),c)
    need(all(dot(k,x)<=v for k,v in zip(a,b,strict=True)),'feasible')
    need(min(dual)>=0 and dot(dual,rhs)==x[-1],'dual optimum')
    need(all(dot(k,dual)==v for k,v in zip(zip(*mat),c,strict=True)),'dual normal')
    return dict(cap=cap,basis=n,dual=list(map(str,dual)),mix={k:str(v)for k,v in zip('S'+paths,[1-sum(x[:4])]+x[:4])},
       gain=str(x[-1]),gain_pp=float(x[-1]*100),constraints=len(a))

for cap in [0,5,10,20,50,None]:
    names,A,b=constraints(cap)
    sol=linprog([0,0,0,0,-1],np.array(A,float),np.array(b,float),bounds=[(None,None)]*5)
    need(sol.success,'search')
    active=np.flatnonzero(sol.ineqlin.residual<1e-7)
    support=list(np.flatnonzero(sol.ineqlin.marginals<-1e-9))
    need(len(support)<=5,'basis required')
    for ext in itertools.combinations([k for k in active if k not in support],5-len(support)):
        try:
            entry=certify(cap,[names[i]for i in support+list(ext)])
        except (StopIteration,ValueError):continue
        print(json.dumps(entry,sort_keys=True))
        break
    else:
        raise ValueError('no verified certificate')
