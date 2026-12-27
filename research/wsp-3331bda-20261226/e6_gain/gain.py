"""Adaptive rational exclusion in two continuous gain variables.
Float arithmetic only suggests the pair of witnesses. A witness is
independently tested using rational bounds before an interval can close.
"""
from paths import *
from functools import lru_cache
from math import factorial
@lru_cache(None)
def enclosure(x):
    # Return bounds on tanh(x/2)=(exp(x)-1)/(exp(x)+1).
    if x<0:
        a,b=enclosure(-x)
        return -b,-a
    assert x<=4
    n=24
    y=t=F(1)
    for k in range(1,n+1):
        t=t*x/k
        y+=t
    hi=y+t*x/(n+1)/(1-x/(n+2))
    return (y-1)/(y+1),(hi-1)/(hi+1)
def split(seq):
    # 0 and the two terminal actions have no Q component.
    return [0]+list(seq[:3])+[0,0]
SIGN=(0,0,0,0,-1,1)
def upp(f,i,c,l,r,eps):
    t=f.targets[f.keys[i]]
    assert t!=c and f.L[i,c]
    x,d=f.terms[i]
    y,h=split(x),split(d)
    g=SIGN[t]-SIGN[c]
    q=x[3]+d[3]*(r if g*d[3]>0 else l)
    z=enclosure(q)[int(g>0)] if g else F(0)
    # score_t - score_c + eps is at most constant + slope * a
    return y[t]-y[c]+g*z+eps,h[t]-h[c]
def exclude(f,pair,l,r,eps,amin,amax,kept):
    lo,hi=amin,amax
    for i,c in pair:
        assert kept[i]
        y,h=upp(f,i,c,l,r,eps)
        if h>0:lo=max(lo,-y/h)
        if h<0:hi=min(hi,-y/h)
        if not h and y<0:return True
    return lo>hi
class Engine:
    def __init__(self,f,kept):
        self.f=f
        self.kept=kept
        I,C=np.where(f.L&(np.arange(6)!=f.A[:,None])&kept[:,None])
        T=f.A[I]
        self.pairs=list(zip(I.tolist(),C.tolist()))
        def base(w):return np.c_[np.zeros(len(w)),w[:,:3],np.zeros((len(w),2))]
        def diff(z):return z[I,T]-z[I,C]
        self.y,self.h=diff(base(f.Y)),diff(base(f.V))
        self.u,self.d=f.Y[I,3],f.V[I,3]
        self.g=np.asarray(SIGN)[T]-np.asarray(SIGN)[C]
    def offer(self,l,r,eps,amin,amax):
        b=np.where(self.g*self.d>0,float(r),float(l))
        y=self.y+self.g*np.tanh(.5*(self.u+b*self.d))+float(eps)
        h=self.h
        v=np.argmin(np.where(h==0,y,np.inf))
        if h[v]==0 and y[v]<0:return [self.pairs[v]]
        t=-y/np.where(h!=0,h,1)
        i=int(np.argmax(np.where(h>0,t,-np.inf)))
        j=int(np.argmin(np.where(h<0,t,np.inf)))
        if t[i]>float(amax):return [self.pairs[i]]
        if t[j]<float(amin):return [self.pairs[j]]
        if t[i]>t[j]:return [self.pairs[i],self.pairs[j]]
        return []
    def solve(self,domain,eps,depth=28,budget=1024):
        amin,amax,bmin,bmax=domain
        todo=[(bmin,bmax,0)]
        proved=[]
        while todo and len(proved)<budget:
            l,r,n=todo.pop()
            pair=self.offer(l,r,eps,amin,amax)
            if pair and exclude(self.f,pair,l,r,eps,amin,amax,self.kept):
                proved.append((l,r,tuple(pair)))
                continue
            if n==depth:
                todo.append((l,r,n))
                break
            m=(l+r)/2
            todo.extend([(m,r,n+1),(l,m,n+1)])
        if not todo:
            assert proved and proved[0][0]==bmin and proved[-1][1]==bmax
            assert all(y==u for (x,y,_),(u,v,_) in zip(proved,proved[1:]))
        assert sum((r-l for l,r,_ in proved+todo),F())==bmax-bmin
        witnesses=set(p for x,y,w in proved for p in w)
        # Keep all state identifiers local. Reconstruct from pinned support.
        return dict(excluded=not todo,pairwise_slack=str(eps),cells=len(proved),
          distinct_inequalities=len(witnesses),changed=sum(int(self.f.keys[i] in self.f.edits) for i,c in witnesses),
          certificate=sha(pack([[str(l),str(r),w] for l,r,w in proved])),
          unchecked=float(sum((r-l for l,r,_ in todo),F())/(bmax-bmin)))
def run(f):
    w=WorldBank(f)
    # The second rectangle covers every signed gain in the L2 budget.
    assert f.squares[0]*F(9,8)**2>1 and f.squares[1]*F(5,2)**2>1
    res={'support':w.info,'ideal_units':{},'source':{p:sha(Path(p+'.py').read_bytes()) for p in ('gain','frozen','paths')}}
    for cond,kept in [('full',np.ones(len(f.keys),bool)),('reachable',w.kept)]:
        solver=Engine(f,kept)
        for k,d in [('unit',[0,1,0,1]),('signed_box',[-F(9,8),F(9,8),-F(5,2),F(5,2)])]:
            for p in [12,16,20,24,28,32,40,None]:
                out=solver.solve(list(map(F,d)),F(1,2**p) if p else F())
                if out['excluded']:break
            print(cond,k,out,flush=True)
            res['ideal_units'][cond+'_'+k]=out
    return res
if __name__=='__main__':
    d=run(Frozen(Path(sys.argv[1])))
    print(dump(Path('gain.json'),d))
