"""Episode game payoffs, stress tests and dual certificates for finite policies."""
from circuit import *
from scipy.optimize import linprog
def omissions(x):
    deleted=[c for n in range(3) for c in combinations(x.days,n)]
    keep=np.stack([~np.isin(x.days,q)for q in deleted])
    hours=np.array([(x.h==d).sum()for d in x.days])
    return keep/(keep@hours)[:,None],deleted
def valid(a,y):
    bad=~np.isfinite(y).all((1,2))
    return ~np.any(a[:,bad]!=0,axis=1)
def values(x,y,a,fee):
    # Daily *totals*, [policy,date,delay,measure]; mark missing cash, do not impute gross.
    v=np.zeros((len(a),len(x.days),3,4))
    idx=(x.h[:,None]==x.days).astype(float)
    assert np.all((abs(a.reshape(len(a),x.hr,4)).sum(2)<=2))
    for i in range(0,len(a),512):
        h=slice(i,i+512);u=a[h]
        for l in range(3):
            g,c=y[:,l].T
            z=np.where(u==0,0.,u*g-c-fee).reshape(len(u),x.hr,4);lo=hi=0.
            for j in (3,2,1,0):
                t=z[:,:,j];lo=np.nan_to_num((t+G*lo).clip(-4,4),nan=-4.)
                hi=np.nan_to_num((t+G*hi).clip(-4,4),nan=4.)
            for j,q in enumerate((np.nansum(z,2),lo,hi,np.isnan(z).sum(2))):v[h,:,l,j]=q@idx
    return v
def matrix(x,v):
    K,deleted=omissions(x)
    U=np.einsum('ndlg,rd->nrlg',v[:,:,:,:2],K,optimize=True).reshape(len(v),-1)
    specs=[(x.key,tuple(map(int,q)),l,n)for q in deleted for l in LAGS for n in ('cash','ndu')]
    return U,specs
def drift(v,x):
    K,deleted=omissions(x)
    q=np.einsum('ndlg,rd->nrlg',v[:,:,:,:2],K,optimize=True)
    floor=q.min(1);miss=v[:,:,:,3].sum(1)>0
    return floor,(floor>1e-12).all(2)&~miss
def nonzero(a):
    a=np.maximum(a,0.);a=a/a.sum()
    return np.flatnonzero(a>0),a[a>0]
def lp(U):
    # Solve restricted row games until no outside row has a profitable deviation.
    m,n=U.shape; assert m>0 and n>0 and np.isfinite(U).all()
    rows=np.unique(np.r_[U.min(1).argmax(),U.mean(1).argmax()])
    for j in range(1000):
        r=linprog(np.r_[np.zeros(n),1.],A_ub=np.c_[U[rows],-np.ones(len(rows))],b_ub=np.zeros(len(rows)),
                  A_eq=np.r_[np.ones(n),0.][None],b_eq=[1.],bounds=[(0.,None)]*n+[(None,None)],
                  options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        assert r.success,r.message
        c,d=nonzero(r.x[:-1]);ii,f=nonzero(-r.ineqlin.marginals);ids=rows[ii]
        p=f@U[ids];q=U[:,c]@d;lo=float(p.min());hi=float(q.max())
        if hi-lo<1e-8:
            return B(ids=ids,p=f,cols=c,d=d,lo=lo,hi=hi,iterations=j+1)
        extra=np.argpartition(-q,min(12,m-1))[:12]
        rows=np.unique(np.r_[rows,extra])
    raise RuntimeError('row generation stalled')
