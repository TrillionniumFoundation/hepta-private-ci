"""Analytical reverse-mode cross entropy and Adam on only the same 129 or 903 writable weights."""
from fit import *

BATCH=24
SEED=720138
RATES=(.002,.02)
EPOCHS=(2,16)

def backprop(X,y,W,rows):
    z=X@W.T
    z-=np.max(z,axis=1)[:,None]
    p=np.exp(z)
    denominator=p.sum(1)
    ix=np.arange(len(y))
    ce=float(np.mean(np.log(denominator)-z[ix,y]))
    p/=denominator[:,None]
    p[ix,y]-=1.
    g=p[:,rows].T@X/len(y)
    return ce,g

def adam(X,y,W,rows,rate,epochs):
    n=len(y)//48
    assert len(y)==48*n and X.shape==(n*48,129)
    rng=np.random.default_rng(SEED)
    U=W.copy()
    m=np.zeros((len(rows),129))
    v=np.zeros_like(m)
    losses=[]
    step=0
    for epoch in range(epochs):
        permutation=rng.permutation(n)
        errs=0.
        for start in range(0,n,BATCH):
            k=permutation[start:start+BATCH]
            idx=(k[:,None]*48+np.arange(48)[None,:]).ravel()
            ce,g=backprop(X[idx],y[idx],U,rows)
            step+=1
            errs+=ce*len(k)
            m=.9*m+.1*g
            v=.999*v+.001*(g*g)
            U[rows]-=rate*(m/(1.-.9**step))/(np.sqrt(v/(1.-.999**step))+1.e-8)
        losses.append(errs/n)
    assert np.isfinite(U).all()
    return U,dict(updates=step,online_loss=losses)

def session(data,start,kind,m,parent,X,y,base):
    W=head(m)
    rows=SETS[kind]
    series=[]
    times=[]
    heads={}
    for rate in RATES:
        for epochs in EPOCHS:
            j=len(series)
            st=clock()
            U,diag=adam(X,y,W,rows,rate,epochs)
            train=elapsed(st)
            st=clock()
            child=assign(m,U)
            actual=head(child)
            d=actual-W
            digest=canonical(child)
            write=elapsed(st)
            assert not np.count_nonzero(d[[k for k in range(7) if k not in rows]])
            st=clock()
            performance=dev(data,start,actual)
            test=elapsed(st)
            heads[str(j)]=packed(actual)
            series.append(dict(id=j,params=dict(rate=rate,epochs=epochs,batch=BATCH,seed=SEED),
                          diagnosis=diag,model=digest,dev=performance,changed=support(m,child),
                          total=support(parent,child),change=float(np.linalg.norm(d))))
            times.append(dict(fit=train,write=write,dev=test))
            print(start,kind,'adam',j,performance['old']['slots'],performance['new']['correct'],
                round(train[0],4),file=sys.stderr,flush=True)
    chosen=choose(series,base)
    selected={str(k):heads[str(k)] for k in sorted(set(chosen.values())) if k!=-1}
    return dict(candidates=dict(adam=series),selected=dict(adam=chosen),
                heads=dict(adam=selected)),dict(candidates=dict(adam=times))

def fit_adam(args):
    stamp=clock()
    md=models(args)
    data=Material(args.work,['trainold','trainnew','devold','devnew'])
    costs=dict(load=elapsed(stamp))
    result={}
    for origin,model in md.items():
        st=clock()
        base=dev(data,origin,head(model))
        pre=elapsed(st)
        st=clock()
        X,y=data.train(origin)
        common=elapsed(st)
        result[origin]=dict(baseline=base)
        costs[origin]=dict(baseline=pre,common=common)
        for kind in SETS:
            current,cost=session(data,origin,kind,model,md['raw'],X,y,base)
            result[origin][kind]=current
            costs[origin][kind]=cost
        del X
    costs['peak_rss_kib']=rss()
    costs['total']=elapsed(stamp)
    return dict(timing=costs,results=result)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=CLI().parse_args()
    emit('adam',fit_adam(args),args.verify,['timing'])
