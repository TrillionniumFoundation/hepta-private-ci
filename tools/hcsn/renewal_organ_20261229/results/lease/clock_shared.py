"""Continuous, coupled-clock certificate and counterexample generator for two-bit readouts.
Only first-layer and second-layer boundary traces of the pinned model drive theta."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from memory_box import parent,copy_host,events,np,BASE,json,exponent,F,sha,bound,linprog

def history(U,idx):
    # D[i,k] = u[k-1] - u[k], packed at the right so tail lengths are common.
    D=np.zeros((len(idx),16,4))
    for i,j in enumerate(idx):
        if j>=0:D[i,:14]=D[j,2:]
        D[i,-2]=(.5 if j<0 else U[j,1])-U[i,0]
        D[i,-1]=U[i,0]-U[i,1]
    return D
class Clock:
    def __init__(self,m,trace):
        self.m=m
        x,t,idx,u=trace
        self.X=x
        self.U=u
        self.targets=t
        self.D=history(u,idx)
        self.n=np.arange(16,0,-1,dtype=float)
        self.nz=np.array([(i+2).bit_length()-1 for i in range(len(idx))])*2
        self.unit=self.count(self.n)
        self.deriv=self.count(self.n,1)
        self.base=2*u[:,1]*sum(m.memory_weights)-1
        self.offset=self.base+2*np.einsum('ijk,j->ik',self.D,self.unit)
        assert np.max(np.abs(self.offset-x[:,64:68]))<1e-12
    def count(self,t,k=0):
        return np.exp(-np.array(t)[...,None]*self.m.rates)@(self.m.memory_weights*(-self.m.rates)**k)
    def extremum(self,w,t,r):
        assert 0<=r<1
        q=w[64:68]
        signed=t[:,None]*(self.D@q)
        slope=2*np.cumsum(signed*self.deriv,axis=1)
        rem=self.count(self.n*(1-r))-self.unit+r*self.n*self.deriv
        assert min(rem)>-1e-13
        lower=t*(self.X@w)-r*np.abs(slope).sum(1)+2*np.minimum(signed,0.)@np.maximum(rem,0)
        # Floating implementation allowance applied only to the four time features.
        lower-=1e-9*sum(abs(q))+5e-14
        dt=np.where(slope>=0,1.-r,1.+r)
        return lower,dt
    def eval(self,index,dt):
        ix=np.array(index,dtype=int)
        assert dt.shape==(len(ix),16)
        x=self.X[ix].copy()
        tail=np.cumsum(dt[:,::-1],axis=1)[:,::-1]
        x[:,64:68]=self.base[ix]+2*np.einsum('ijk,ij->ik',self.D[ix],self.count(tail))
        return x

def witness(c,w,t,r):
    lo,dt=c.extremum(w,t,r)
    vals=t*(c.eval(range(len(t)),dt)@w)
    assert min(vals-lo)>-1e-14
    i=int(np.argmin(vals))
    norm=float(np.sum(np.abs(w[:-1])))
    return dict(lower=float(lo.min()/norm),actual=float(vals.min()/norm),failed=int((vals<=0).sum()),
        witness=[i,(dt[i,-c.nz[i]:]>1).astype(int).tolist()])
def fit(X,t):
    A=X[:,:68];mid=(A.max(0)+A.min(0))/2;scale=np.ptp(A,axis=0)
    zz=(A-mid)/scale
    R=np.column_stack((zz,-zz,np.ones(len(A))))
    cost=np.r_[1/scale,1/scale,0.]*max(scale)
    res=linprog(cost,A_ub=-t[:,None]*R,b_ub=-np.ones(len(A)),bounds=[(0,None)]*136+[(None,None)],method='highs')
    if not res.success:raise ValueError(res.message)
    w=np.zeros(71)
    w[:68]=(res.x[:68]-res.x[68:136])/scale
    w[70]=res.x[-1]-mid@w[:68]
    w=w/np.abs(w[:-1]).sum()
    mix=bound(-res.ineqlin.marginals,t)
    return w,mix
def coupled(c,j,r):
    t=c.targets[:,j]
    x=c.X.copy();b=t.copy()
    records=[(i,[])for i in range(len(t))]
    seen=set()
    best=None
    for trial in range(18):
        full,mix=fit(x,b)
        new=full.astype('<f4').astype(float)
        out=witness(c,new,t,r)
        if best is None or out['lower']>best['lower']:
            best=out|dict(steps=trial,weights=new.tolist(),theta_norm=float(np.abs(new[64:68]).sum()))
        low,dt=c.extremum(full,t,r)
        vals=t*(c.eval(range(len(t)),dt)@full)
        opt=float(np.min((x@full)*b))
        more=[]
        for i in np.where(vals<opt-1e-13)[0].tolist():
            key=(i,tuple((dt[i,-c.nz[i]:]>1).astype(int).tolist()))
            if key not in seen:
                more.append(i);seen.add(key)
                records.append([i,list(key[1])])
        if not more or trial==17:break
        x=np.vstack([x,c.eval(more,dt[more])]);b=np.r_[b,t[more]]
    best['dual']=[[str(v),*records[i]]for i,v in mix.items()]
    best['constraints']=len(x)
    best['rounds']=trial+1
    return best
def run(src):
    m=copy_host(parent(src));p=events(m)
    base=json.loads((BASE/'memory_weights.json').read_bytes())
    assert sha(p[0].astype('<f8').tobytes())==base['features']
    c=Clock(m,p)
    refs=np.array([x['weights']for x in base['projections']['joint']])
    examples=[]
    for r in [.001,.01,.02,.05,.1,.5]:
        old=[witness(c,w,p[1][:,j],r)for j,w in enumerate(refs)]
        edited=[coupled(c,j,r)for j in range(2)]
        print(r,[(round(s['lower']*1e9,2),round(s['actual']*1e9,2),s['failed'])for s in old],
              [(round(s['lower']*1e9,2),round(s['actual']*1e9,2),s['rounds'],s['theta_norm'])for s in edited],file=sys.stderr,flush=True)
        examples.append(dict(r=r,nominal=old,edited=edited))
    return examples
if __name__=='__main__':print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
