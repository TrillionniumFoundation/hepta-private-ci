"""Last-MLP least squares in direction coordinates. No accesses to test/holdout."""
import numpy as np,time
ARMS=['ridge','hard','soft','full','random','bp64','bp4096']
GRID=(1.,1.5,2.,3.)
def target(r,out,ids,y,eps):
    # out[v,:] is vocab row v after multiplying its columns by final gamma.
    rows=out[ids].astype(float)
    v=rows/np.linalg.norm(rows,axis=1)[:,None]
    d=out@v.T.astype(np.float32)
    scores=r.astype(np.float32)@out.T
    t=np.zeros((len(r),len(ids)))
    impossible=0
    rho=np.sqrt(np.mean(r.astype(float)**2,axis=1)+eps)
    for j,label in enumerate(y):
        idx=ids[label]
        den=d[idx,label]-d[:,label]
        need=(scores[j]-scores[j,idx])+rho[j]
        need[idx]=0
        eligible=den>1.e-7
        amp=max(0.,float(np.max(need[eligible]/den[eligible])))
        impossible+=int(np.any((need>den*amp+1.e-5)&(~eligible)))
        t[j,label]=amp
    return v,t,dict(n=len(t),unmet=impossible,range=[float(t.max(1).min()),float(t.max())])
def kernel(x,t,p,n,mode):
    assert mode in ['ridge','hard','soft','full']
    z=x.copy()
    if mode=='hard':
        s,U=np.linalg.eigh(p@p.T)
        keep=s>(.05**2)*s[-1]
        Q=p.T@(U[:,keep]/np.sqrt(s[keep]))
        z-=z@Q@Q.T
        assert np.linalg.norm(z@Q)<1.e-8*np.linalg.norm(x)
    damp=.001*float((x*x).sum()/len(x))
    assert damp>0
    A=[z/np.sqrt(len(z))]
    if mode in ['soft','full']:A.append(p*np.sqrt(2./len(p)))
    if mode=='full':A.append(n*np.sqrt(8./len(n)))
    a=np.vstack(A)
    b=np.zeros((len(a),t.shape[1]));b[:len(t)]=t/np.sqrt(len(t))
    return a,b,damp
def loss(h,a,b,d):
    return float(np.sum((a@h-b)**2)+d*np.sum(h**2))
def direct(a,b,d):
    return a.T@np.linalg.solve(a@a.T+np.eye(len(a))*d,b)
def bp(a,b,d):
    # Exactly the same quadratic as the full method. The iterative method sees
    # a, b and d, never the direct solution or an inverse. All activation columns.
    import torch
    L=float(np.linalg.eigvalsh(a@a.T)[-1]+d)
    rate=(np.sqrt(L)-np.sqrt(d))/(np.sqrt(L)+np.sqrt(d))
    X=torch.from_numpy(a);Y=torch.from_numpy(b)
    z=torch.zeros((X.shape[1],Y.shape[1]),dtype=torch.float64)
    u=z.clone().requires_grad_(True)
    for step in range(1,4097):
        obj=.5*((X@u-Y).square().sum()+d*u.square().sum())
        obj.backward()
        with torch.no_grad():
            nxt=u-u.grad/L
            u.copy_(nxt+(nxt-z)*rate)
            z=nxt
            u.grad=None
        if step in [64,4096]:yield step,z.numpy().copy()
def solve(x,t,p,n,seed):
    x,t,p,n=[np.asarray(q,float) for q in (x,t,p,n)]
    full=kernel(x,t,p,n,'full')
    for mode in ARMS[:4]:
        clock=time.process_time_ns()
        a,b,d=kernel(x,t,p,n,mode)
        h=direct(a,b,d)
        ms=(time.process_time_ns()-clock)/1.e6
        g=a.T@(a@h-b)+d*h
        assert np.linalg.norm(g)<=1.e-8*max(1.,np.linalg.norm(a.T@b))
        if mode=='full':ref=h
        yield mode,h,dict(ms=ms,objective=loss(h,*full),norm=float(np.linalg.norm(h)))
    rng=np.random.default_rng(seed)
    k=rng.normal(size=h.shape)
    k*=np.linalg.norm(ref,axis=0)/np.linalg.norm(k,axis=0)
    yield 'random',k,dict(objective=loss(k,*full),norm=float(np.linalg.norm(k)))
    clock=time.process_time_ns()
    it=bp(*full)
    for step in (64,4096):
        tick,v=next(it);assert step==tick
        ms=time.process_time_ns()-clock
        yield 'bp'+str(step),v,dict(ms=ms/1.e6,objective=loss(v,*full),norm=float(np.linalg.norm(v)),
              relative=float(np.linalg.norm(v-ref)/max(1.e-30,np.linalg.norm(ref))))
        clock=time.process_time_ns()-ms
def quality(hit,fp,delta):
    return 100*hit*(1-fp)*max(0.,min(1.,1.-delta/.25))
