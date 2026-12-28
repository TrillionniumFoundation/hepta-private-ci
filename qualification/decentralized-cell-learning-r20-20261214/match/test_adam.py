"""Cross-entropy derivatives, restricted parameters and Adam iteration counts."""
from adam import *
from scalar import newton,sweep,order32,value32
from scipy.special import logsumexp

def run():
    rng=np.random.default_rng(325)
    X=rng.normal(size=(1200,129))
    X[:,-1]=1.
    y=rng.integers(7,size=len(X))
    W=rng.normal(size=(7,129))*.1
    Z=X@W.T
    expected=float((logsumexp(Z,axis=1)-Z[np.arange(len(y)),y]).mean())
    for name,rows in SETS.items():
        f,g=backprop(X,y,W,rows)
        assert abs(f-expected)<1.e-12
        for i in range(20):
            step=np.zeros_like(W)
            step[rows]=rng.normal(size=g.shape)*1.e-6
            actual=backprop(X,y,W+step,rows)[0]-backprop(X,y,W-step,rows)[0]
            predicted=float(2*np.sum(g*step[rows]))
            assert np.isclose(actual,predicted,atol=1.e-11,rtol=1.e-7)
        U,diag=adam(X,y,W,rows,.002,2)
        fixed=np.setdiff1d(np.arange(7),rows)
        assert np.array_equal(U[fixed],W[fixed]) and diag['updates']==4
        assert backprop(X,y,U,rows)[0]<f
    rival=np.delete(Z,3,axis=1)
    bias=W[3,-1]
    m=Z[:,3]-bias-logsumexp(rival,axis=1)
    for balance in (True,False):
        value,diag=newton(m,y,500,bias,balance)
        assert abs(diag['post_gradient'])<1.e-7
    # Brute interval scores over 24 adjacent float32 values.
    for j in range(200):
        offset=int(order32(1.))
        lo=rng.integers(0,16,size=20)+offset
        hi=rng.integers(0,24,size=20)+offset
        lo[:3]=offset+8
        hi[:3]=offset+15
        probes=np.arange(offset,offset+24)
        winners=(lo[None,:]<=probes[:,None])&(probes[:,None]<hi[None,:])
        for strict in (True,False):
            expected=winners[winners[:,:3].all(1) if strict else np.ones(len(winners),bool)].sum(1).max()
            v,d=sweep(lo,hi,3,strict)
            assert d['hits']==int(expected)
    print('verified reverse-mode cross entropy, Adam, Newton residual and exact scalar intervals')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
