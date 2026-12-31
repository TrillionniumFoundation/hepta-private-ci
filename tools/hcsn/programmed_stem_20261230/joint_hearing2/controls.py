"""Matched controls, portfolio of predeclared gates and exhaustive small-path audit."""
from itertools import combinations,product
import numpy as np
from cochlea import Enhanced,Model,frames,projects
from paths import rank,Decision
from acoustic import field,q24,masks,frame,classes,decode,Q


def tiny_audit():
    rng=np.random.default_rng(436033)
    maxdelta=0.
    for n in (2,3,4,5):
        grid=12*np.arange(n)
        a,b=np.triu_indices(n,1)
        ix={(p,q):k for k,(p,q) in enumerate(zip(a,b))}
        for r in range(5):
            S=rng.uniform(-.25,1,(len(a),16))
            D=rng.uniform(16,47,16)
            x=rank(grid,a,b,S,D)
            base=decode(grid,a,b,S,D)
            width=grid[b]-grid[a]
            E=(S-.11*np.log(width[:,None]/D)**2)*width[:,None]-1.6
            by={}
            for k in range(1,n):
                seqs=list(product(range(10 if k==1 else 16),*[range(10)]*(k-1)))
                for mids in combinations(range(1,n-1),k-1):
                    ids=(0,*mids,n-1)
                    edges=[ix[p,q] for p,q in zip(ids,ids[1:])]
                    vals=E[np.array(edges)[None,:],np.asarray(seqs)].sum(1)
                    for words,value in zip(seqs,vals):
                        by[words]=max(by.get(words,-np.inf),value)
            top,other=sorted(by,key=by.get,reverse=True)[:2]
            assert x.words==top==base[0] and (x.local>=0)==base[1]
            maxdelta=max(maxdelta,abs((by[top]-by[other])*len(top)/grid[-1]-x.gap))
    assert maxdelta<1.e-10
    return dict(grids=20,maxError=float(maxdelta))


def scores(x,mode,weights):
    y=projects(x,mode)
    product=y.astype('i8')@weights.astype('i8').T
    return product.reshape(len(x),2,16).max(1)/(Q*Q)


def old_views(old,wave):
    grid,a,b,x=masks(frame(wave))
    y=projects(x,'full')
    product=y.astype('i8')@old.keys['full'].astype('i8').T
    both=product.reshape(len(x),2,16).max(1)/(Q*Q)
    both[:,:10]=np.maximum(both[:,:10],classes(y,old.old,old.labels))
    d=rank(grid,a,b,both,old.rates)
    t,ok,_=decode(grid,a,b,both,old.rates)
    assert d.words==t and ok==(d.local>=0)
    raw=rank(grid,a,b,scores(x,'raw',old.keys['raw']),old.rates)
    return dict(v1=d,v1Raw=raw)


def resolutions(wave,head,raw):
    out=[]
    for model,base in zip((head.near,head.wide),raw):
        g,a,b,x=masks(frames(wave,**model.cfg))
        out.append((scores(x,'full',model.keys),scores(x,'raw',base.keys)))
    near,wide=out
    return g,a,b,near,wide


class Controls:
    def __init__(self,old,E):
        self.old=old
        self.head=Enhanced(E)
        self.raw=[Model(E,'raw',threshold=t) for t in (.003,.01)]
        self.noiseOff=[Model(E,threshold=t,compensate=False) for t in (.003,.01)]

    def run(self,wave):
        try:
            out=old_views(self.old,wave)
        except ValueError:
            out=dict(v1=Decision(),v1Raw=Decision())
        try:
            grid,a,b,near,wide=resolutions(wave,self.head,self.raw)
            rates=self.head.near.durations
            full=(near[0]+wide[0])/2
            direct=(near[1]+wide[1])/2
            out.update(primary=rank(grid,a,b,full,rates),direct=rank(grid,a,b,direct,rates),
                flat=rank(grid,a,b,full,np.full(16,rates.mean())),
                near=rank(grid,a,b,near[0],rates),wide=rank(grid,a,b,wide[0],rates))
        except ValueError:
            out.update({k:Decision() for k in ('primary','direct','flat','near','wide')})
        try:
            n,w=self.noiseOff
            g,a,b,m=n.measure(wave)
            z=w.measure(wave)[-1]
            out['noiseOff']=rank(g,a,b,(m+z)/2,n.durations)
        except ValueError:
            out['noiseOff']=Decision()
        return out
