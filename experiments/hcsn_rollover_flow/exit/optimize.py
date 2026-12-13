"""Optional search. Final acceptance is by exact rational sign checks, not LP status."""
from verify_poly import basis,arc,barrier
from fit import drift,normal,add,prod,grad,scale
import numpy as np
from scipy.optimize import linprog
from functools import lru_cache
import json

def digits(V):
    return [[i,j,round(float(c)*10**12)] for (i,j),c in sorted(V.items())]

@lru_cache(None)
def cut(n,s):
    if not s:return np.eye(n+1)
    A=np.eye(n+1);left=[];right=[]
    for _ in range(n+1):
        left.append(A[0]);right.append(A[-1])
        A=(A[:-1]+A[1:])/2
    return np.vstack([cut(n,s-1)@np.array(q) for q in [left,right[::-1]]])

class Map:
    def __init__(self,n,nr,nt,edge=False):
        self.n=n;self.nr=0 if edge else nr;self.nt=nt;self.edge=edge
        self.ang=cut(2*n,nt)@np.array(arc(n,0,0),float)
        self.rad=cut(n,self.nr)@np.array(basis(n,0),float)
        self.cache={}
    def coeff(self,i,j):
        if (i,j) not in self.cache:
            u=cut(2*self.n,self.nt)@np.array(arc(self.n,i,j),float)/self.ang
            v=np.array([1.]) if self.edge else cut(self.n,self.nr)@np.array(basis(self.n,i+j),float)/self.rad
            z=np.outer(u,v).ravel()
            self.cache[i,j]=np.hstack([z*(a**i)*(b**j) for a in [1,-1] for b in [1,-1]])
        return self.cache[i,j]
    def project(self,f):
        return sum(c*self.coeff(i,j) for (i,j),c in f.items())

def solve(n,nr,nt,s,rate,c,mode):
    v=Map(n,nr,nt);gen=Map(n+9,nr,nt);edge=Map(n,nr,nt,True)
    A,B=drift()
    keys=[(i,l-i) for l in range(1,n+1) for i in range(l+1)]
    h=(float(s)/.014)**2/2
    L=[]
    for key in keys:
        m={key:1.}
        x=grad(m,0);y=grad(m,1)
        g=add(scale(float(rate),m),prod(x,A),prod(y,B),scale(h,grad(x,0)))
        L.append(gen.project(g))
    L=np.array(L).T
    W=np.stack([v.coeff(*key) for key in keys],axis=1)
    sign=1 if mode=='lower' else -1
    ar=np.vstack([np.c_[sign*L,np.ones(len(L))],np.c_[-sign*W,np.ones(len(W))]])
    br=np.r_[np.full(len(L),-sign*float(rate)),np.full(len(W),sign*(1-float(c)))]
    if mode=='upper':
        e=np.stack([edge.coeff(*key) for key in keys],axis=1)
        ar=np.vstack([ar,np.c_[e,np.ones(len(e))]])
        br=np.r_[br,-np.ones(len(e))]
    v=linprog(np.r_[np.zeros(len(keys)),-1],ar,br,bounds=(-1.e3,1.e3),
              options={'primal_feasibility_tolerance':1.e-9,'dual_feasibility_tolerance':1.e-9})
    if not v.success or v.x[-1]<=0:return None
    y=dict(zip(keys,v.x[:-1]));y[0,0]=1.
    case=dict(terms=digits(y),sigma=s,c=c,rate=rate,mode=mode)
    checks=barrier(case)
    print('accepted',n,nr,nt,s,rate,c,mode,checks,flush=True)
    return case

if __name__=='__main__':
    from pathlib import Path
    rows=[]
    for config in [
        (12,1,1,'.0002','.000001','1.0001','upper'),
        (10,1,1,'.0003','.00004','1.002','upper'),
        (10,1,1,'.0004','.00025','1.01','upper'),
        (10,2,1,'.001','.0015','.5','lower'),
        (8,1,1,'.0015','.006','.20','lower'),
        (8,1,1,'.002','.02','.10','lower'),
        (6,1,1,'.004','.080','.1','lower')]:
        result=solve(*config)
        assert result is not None
        rows.append(result)
    data=dict(normal=digits(normal(5)[0]),barriers=rows)
    Path('candidate.json').write_text(json.dumps(data,separators=(',',':')))
