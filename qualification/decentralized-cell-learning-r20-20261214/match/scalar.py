"""One trained bias under a shared original or transferred primitive slope."""
from fit import *
from finite import cutpoints,intervals,order32,value32
from scipy.special import expit,logsumexp

def sweep(lo,hi,nold,guard):
    a,b=int(order32(-256)),int(order32(256))+1
    if guard:
        a=max(a,int(lo[:nold].max()))
        b=min(b,int(hi[:nold].min()))
    assert a<b
    good=lo<hi
    left=np.sort(lo[good].astype('i8'))
    right=np.sort(hi[good].astype('i8'))
    q=np.unique(np.clip(np.concatenate([left,right,[a,b]]),a,b))
    n=np.searchsorted(left,q[:-1],'right')-np.searchsorted(right,q[:-1],'right')
    winners=np.flatnonzero(n==n.max())
    low=value32(q[winners]).astype('f8')
    high=value32(q[winners+1]-1).astype('f8')
    j=int(np.argmax(high-low))
    bias=float(np.float32(.5*(low[j]+high[j])))
    pos=order32(bias)
    assert int(((lo<=pos)&(pos<hi)).sum())==int(n.max())
    if guard:assert np.all((lo[:nold]<=pos)&(pos<hi[:nold]))
    return bias,dict(hits=int(n.max()),low=float(low[j]),high=float(high[j]),old_lock=guard)

def newton(m,y,nold,b0,balanced):
    wt=np.ones(len(m))
    if balanced:
        wt[:nold]=len(m)/(2.*nold)
        wt[nold:]=len(m)/(2.*(len(m)-nold))
    wt/=wt.sum()
    lo,hi=-256.,256.
    value=float(b0)
    y=(y==3).astype('f8')
    for k in range(80):
        p=expit(m+value)
        g=float(wt@(p-y))
        if abs(g)<1.e-13:break
        if g>0:hi=value
        else:lo=value
        h=float(wt@(p*(1-p)))
        trial=value-g/max(h,1.e-14)
        value=trial if lo<trial<hi else .5*(lo+hi)
    assert abs(g)<1.e-11
    actual=float(np.float32(value))
    return actual,dict(steps=k+1,gradient=g,post_gradient=float(wt@(expit(m+actual)-y)),
                       balanced=balanced)

def slopes(origin):
    return ['same'] if origin=='edited' else ['same','mean']

def scalar_case(data,X,y,origin,m,p,prior,baseline):
    tick=clock()
    W=head(m)
    if prior=='mean':W[3,:128]=W[:3,:128].mean(0).astype('f4')
    # Score the seven slopes in float64, adding the jump offset only in the solver.
    offset=W[3,128]
    W[3,128]=0.
    scores=score(X[:,:128],W)
    s=scores[:,3].copy()
    scores[:,3]=-np.inf
    fixed=elapsed(tick)
    nold=len(data.arrays['trainold']['ids'])
    methods={}
    for alg in ('interval','newton'):
        stamp=clock()
        if alg=='interval':
            rival=scores.astype('f4')
            best=rival.max(1)
            other=rival.argmax(1)
            keys=cutpoints(s,best,other)
            low,high,impossible=intervals(keys.reshape(-1,48),other.reshape(-1,48),y.reshape(-1,48))
            assert not impossible[:nold].any()
            aux=dict(impossible_commands=int(impossible.sum()))
        else:
            margin=s-logsumexp(scores,axis=1)
            aux={}
        elapsed_prepare=elapsed(stamp)
        candidates=[]
        timing=[]
        for j in (0,1):
            stamp=clock()
            if alg=='interval':bias,d=sweep(low,high,nold,bool(j))
            else:bias,d=newton(margin,y,nold*48,offset,bool(j))
            fit=elapsed(stamp)
            stamp=clock()
            W[3,128]=bias
            child=assign(m,W)
            digest=canonical(child)
            write=elapsed(stamp)
            stamp=clock()
            performance=dev(data,origin,head(child))
            verify=elapsed(stamp)
            candidates.append(dict(id=j,model=digest,bias=bias,changed=support(child,m),total=support(child,p),
                        dev=performance,change=float(np.linalg.norm(W-head(m))),diagnosis=d))
            timing.append(dict(fit=fit,write=write,dev=verify))
        selected=choose(candidates,baseline)
        methods[alg]=dict(selected=selected,candidates=candidates,aux=aux,
                          timing=dict(prepare=elapsed_prepare,candidates=timing))
    return methods,fixed

def main_scalar(args):
    stamp=clock()
    md=models(args)
    data=Material(args.work,['trainold','trainnew','devold','devnew'])
    timing=dict(load=elapsed(stamp))
    results={}
    for origin,m in md.items():
        b=clock()
        X,y=data.train(origin)
        baseline=dev(data,origin,head(m))
        results[origin]=dict(baseline=baseline)
        timing[origin]=dict(shared=elapsed(b))
        for prior in slopes(origin):
            out,cost=scalar_case(data,X,y,origin,m,md['raw'],prior,baseline)
            timing[origin][prior]=dict(shared=cost)
            for k,result in out.items():
                timing[origin][prior][k]=result.pop('timing')
                pick=result['selected']['guard']
                print(origin,prior,k,result['candidates'][pick]['dev'],file=sys.stderr,flush=True)
            results[origin][prior]=out
        del X
    timing.update(total=elapsed(stamp),peak_rss_kib=rss())
    return dict(results=results,timing=timing)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=CLI().parse_args()
    emit('scalar',main_scalar(args),args.verify,['timing'])
