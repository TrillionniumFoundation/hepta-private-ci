"""Fit two views from source-local moments. No per-event data are serialized."""
from prefix import d,TEACHERS,N,np
from scipy.linalg import solve
from scipy.sparse import csr_matrix

SEEDS=(29,47,71)

def invmul(h,c):
    return solve(h,c,assume_a='pos',check_finite=False)

def reg(x):
    y=x.copy()
    y.flat[::len(y)+1]+=4
    return y

def selector(r):
    x=d.X[r].astype(float)
    u=np.empty((d.P,27))
    u[:61]=x.T@d.Y[r]
    u[61]=d.Y[r].sum(0)
    for j in range(27):
        v=x[d.y[r]==j]
        u[62:,j]=(v.T@v)[d.A,d.B]
    return u

def cross(rows,a,b):
    # Shards are split by teacher, each able to observe both views of its own rows.
    z=[]
    for mask in rows:
        aa=a[mask];bb=b[mask]
        z.append(aa.T@bb)
    return sum(z)

def schur(h,g,t,c,e):
    # h=A'A+4I, g=B'B+4I, t=A'B. Shared basis and row alignment are essential.
    uz=invmul(h,np.column_stack((c,t)))
    u,z=uz[:,:27],uz[:,27:]
    b=invmul(g-t.T@z,e-t.T@u)
    a=u-z@b
    return a,b

def part(tr,te,B,L,f,k,sel):
    shards=[np.flatnonzero(d.source[tr]==j)for j in range(4)if j!=f//5]
    assert sorted(np.concatenate(shards))==list(range(len(tr))) and min(map(len,shards))>0
    count=sum(selector(tr[m])for m in shards)
    ids=d.choose(count,256)
    assert np.array_equal(ids,sel)
    a=d.feat(d.X[tr],ids);x=d.feat(d.X[te],ids)
    b=B[tr];z=B[te];y=d.Y[tr]
    h=reg(cross(shards,a,a));g=reg(cross(shards,b,b))
    t=cross(shards,a,b);c=cross(shards,a,y);e=cross(shards,b,y)
    assert np.array_equal(c,count[ids])
    wa=invmul(h,c);out={'wsp':x@wa}
    w,v=schur(h,g,t,c,e)
    out['joint']=x@w+z@v
    out['mute']=x@w
    out['residual']=out['wsp']+z@invmul(g,e-t.T@wa)
    # A language-only intercept uses the same branch bit as the comparison.
    it=t[61:62]
    bi=invmul(np.block([[h[61:62,61:62],it],[it.T,g]]),np.vstack((c[61],e)))
    out['language']=bi[0]+z@bi[1:]
    out['average']=.5*(out['language']+out['wsp'])
    for col,name in ((slice(0,512),'now'),(slice(512,None),'past')):
        u,m=schur(h,g[col,col],t[:,col],c,e[col])
        out[name]=x@u+z[:,col]@m
    center=np.column_stack((a,b))
    wc=invmul(reg(center.T@center),center.T@y)
    out['central']=np.column_stack((x,z))@wc
    delta=float(np.max(abs(np.vstack((w,v))-wc)))
    err=float(np.max(abs(out['central']-out['joint']),initial=0.))
    assert delta<1e-8 and err<1e-8
    assert np.array_equal(out['joint'].argmax(1),out['central'].argmax(1))
    for seed in SEEDS:
        rng=np.random.default_rng((f,k,seed))
        link=np.arange(len(tr))
        for m in shards:
            link[m]=rng.permutation(m)
        assert np.array_equal(d.source[tr],d.source[tr[link]])
        # The Gram matrix is invariant to this row permutation.
        u,m=schur(h,g,a.T@b[link],c,b[link].T@y)
        out['swap'+str(seed)]=x@u+z@m
    j=d.choose(count,1280)
    large=csr_matrix(d.feat(d.X[tr],j))
    out['wsp_wide']=d.feat(d.X[te],j)@invmul(reg((large.T@large).toarray()),count[j])
    l=L[tr]
    u,m=schur(h,reg(cross(shards,l,l)),cross(shards,a,l),c,cross(shards,l,y))
    out['lexical']=x@u+L[te]@m
    return out,delta,err

def run_fold(tr,te,f,corpus):
    # The reference model is re-derived independently inside R13.
    fit=d.rebuild(tr)
    L=corpus.lexical(tr)
    predictions={};delta=err=0.
    for k in (0,1):
        r=tr[d.X[tr,47]==k]
        z=np.flatnonzero(d.X[te,47]==k)
        values,u,v=part(r,te[z],corpus.B,L,f,k,fit[k][0])
        delta=max(delta,u);err=max(err,v)
        for name,matrix in values.items():
            predictions.setdefault(name,np.full((len(te),27),np.nan))[z]=matrix
    assert all(np.isfinite(x).all()for x in predictions.values())
    assert np.max(abs(predictions['wsp']-d.scores(fit,te)))<1e-10
    return predictions,delta,err
