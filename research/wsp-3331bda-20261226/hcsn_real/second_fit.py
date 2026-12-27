"""Fit only. The new CE candidate uses an analytical derivative, unlike the two LDA arms."""
from fit import *

def fisher(x,y,diagonal):
    a=x[:,:8]
    n=len(a)
    means=np.stack([a[y==k].mean(0) for k in range(10)])
    delta=a-means[y]
    cov=delta.T@delta/n+R*np.eye(8)
    if diagonal:cov=np.diag(np.diag(cov))
    slope=np.linalg.solve(cov,means.T)
    bias=np.log(np.bincount(y)/n)-.5*(means.T*slope).sum(0)
    return np.vstack((slope,bias)),dict(condition=float(np.linalg.cond(cov)))

def probs(z):
    a=np.exp(z-z.max(1,keepdims=True))
    return a/a.sum(1,keepdims=True)

def cost(x,y,u):
    return loss(x@u,y)+.5*R*float((u[:-1]**2).sum())

def solve(x,y):
    n=len(x)
    u=np.zeros((9,10))
    I=np.eye(10)
    J=I[y]
    penalty=np.array([R]*80+[0.]*10)
    trace=[]
    for epoch in range(65):
        p=probs(x@u)
        g=x.T@(p-J)/n
        g[:-1]+=R*u[:-1]
        v=g.ravel()[:-1]
        norm=float(np.abs(g).max())
        now=cost(x,y,u)
        trace.append([now,norm])
        if norm<2.e-12 or epoch==64:break
        # class-major blocks for the negative outer product, then feature-major.
        A=(x[:,:,None]*p[:,None,:]).reshape(n,90)
        H=-(A.T@A)/n
        for k in range(10):
            H[k::10,k::10]+=x.T@(x*p[:,k:k+1])/n
        H.flat[::91]+=penalty
        step=np.linalg.solve(H[:-1,:-1],v)
        d=float(v@step)
        assert d>0
        delta=np.append(step,0.).reshape(9,10)
        for i in range(45):
            a=2.**(-i)
            t=u-a*delta
            if cost(x,y,t)<=now-.01*a*d+2.e-15:
                trace[-1].extend([a,d])
                u=t
                break
        else:raise ValueError('line search')
    assert u[-1,-1]==0 and np.isfinite(u).all()
    return u,dict(steps=epoch,trace=trace)

def main(root):
    assert __debug__ and sys.dont_write_bytecode
    root.mkdir(mode=0o700)
    y,F=read('fit')
    report=dict(n=len(y),protocol=sha(Path('CE_PROTOCOL.zh.md').read_bytes()),code=sha(Path(__file__).read_bytes()),
      fit=sha(Path('fit.py').read_bytes()),numpy=np.__version__,arms={},active=False,inputs=KNOWN['fit'])
    for i,f in enumerate(F):
        x,mu,sd=norm(f[:,:8])
        old=parent(i)
        for name in ('lda','diagonal','newton'):
            ts=T()
            U,extra=solve(x,y) if name=='newton' else fisher(x,y,name=='diagonal')
            ms=(T()-ts)/1.e6
            key=str(i)+'_'+name
            child=install(old,U,mu,sd)
            W=np.frombuffer(child,'<f8',offset=806).reshape(9,10)
            diff=W-np.frombuffer(old,'<f8',offset=806).reshape(9,10)
            z=f[:,:8]@W[:-1]+W[-1]
            err=float(abs(z-x@U).max())
            assert err<1.e-10 and child[:806]==old[:806]
            info=dict(algorithm=name,digest=sha(child),normalized=sha(U.astype('<f8').tobytes()),
                      objective=cost(x,y,U),fold_error=err,ce=loss(z,y),hits=int((z.argmax(1)==y).sum()),
                      l2=float(np.linalg.norm(diff)),changed=int(np.count_nonzero(diff)),cpu_ms=ms,details=extra)
            for ext,b,h in [('hcsnq',child,'digest'),('f64',U.astype('<f8').tobytes(),'normalized')]:
                path=root/(key+'.'+ext)
                with path.open('xb') as g:g.write(b)
                assert data(path,info[h])==b
            assert old==parent(i)
            report['arms'][key]=info
            print(key,info['hits'],info['objective'],ms,extra.get('steps'),flush=True)
    print(dump(root/'train.json',report))
if __name__=='__main__':main(Path(sys.argv[1]))
