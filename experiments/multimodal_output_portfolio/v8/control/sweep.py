"""Price only the last constraint. Integrate the top k recourse by a threshold sweep."""
import time
if 'second_table' not in globals():
    from recourse import (TILES, np, json, Path, bits, combos, solve, second_table,
                          product_prob, conditional_choices, late_min)


def truncated(probs,k):
    # Rows indexed by a bit set; column j gives E[min(j, sum Bernoulli)].
    table=np.zeros((1<<len(probs),k+1))
    for i,p in enumerate(probs):
        n=1<<i
        v=table[:n]
        table[n:2*n,1:]=(1-p)*v[:,1:]+p*(1+v[:,:k])
    return table


def sweep(gain,p,sets,k):
    n=len(p)
    assert gain.shape==(n,2) and 1<=k<=n<=16
    prob=np.where(gain[:,1]>=gain[:,0],p,1-p)
    table=truncated(prob,k)
    counts=np.array([i.bit_count() for i in range(1<<n)],dtype=int)
    masks=(1<<sets).sum(1)
    # Integrate top-k = k*min + integral min(k, number above threshold).
    high=low=0
    last=float(gain.max())
    ans=np.full(len(masks),k*gain.min(),dtype=float)
    for idx in np.argsort(-gain.ravel(),kind='stable'):
        y=float(gain.flat[idx])
        if y<last:
            d=np.minimum(k,counts[masks&low])
            ans+=(last-y)*(d+table[masks&(high^low),k-d])
            last=y
        flag=1<<(int(idx)//2)
        if high&flag:
            low|=flag
        high|=flag
    return ans


def bounds(tab,prices=(0.,),h=8,cap=772):
    e,m,l,p,q=tab
    sets=combos(len(e),h)
    base=e.sum()+(m[:,0]+p*(m[:,1]-m[:,0])-e)[sets].sum(1)
    lower=[]
    for mu in prices:
        if not (np.isfinite(mu) and mu>=0.):
            raise ValueError('bad price')
        f=(l+mu*TILES).min(3)
        gain=m-f[:,:,0]-q*(f[:,:,1]-f[:,:,0])
        upper_gain=sweep(gain,p,sets,4)+cap*mu
        lower.append(base-upper_gain)
    return base,np.stack(lower).max(0)


def screen(tab,prices=(0.,),limit=None,h=8,cap=772):
    # A lower bound for every first subset. Pay for exact four-way recourse
    # tables only if some surviving first choice uses them.
    e,m,l,p,q=tab
    n=len(e)
    base,lo=bounds(tab,prices,h,cap)
    candidates=combos(n,h)
    order=np.argsort(lo,kind='stable')
    # First batch of one, then progressive batches with shared T values.
    loc=combos(h,4)
    obs=bits(h)
    codes=obs[:,loc]@(1<<np.arange(4))
    lookup=np.full(1<<n,-1,dtype=np.int32)
    ts=combos(n,4)
    lookup[(1<<ts).sum(1)]=np.arange(len(ts))
    buf=np.full((len(ts),16),np.nan)
    used=0
    best=float('inf')
    winner=-1
    size=1
    maxcount=len(lo) if limit is None else min(limit,len(lo))
    if maxcount<1:
        raise ValueError('empty search')
    while used<maxcount:
        nxt=order[used:min(used+size,maxcount)]
        nxt=nxt[lo[nxt]<=best+1.e-10]
        if not len(nxt):
            break
        s=candidates[nxt]
        ids=lookup[(1<<s[:,loc]).sum(-1)]
        add=np.unique(ids[~np.isfinite(buf[ids,0])])
        for j in range(0,len(add),40):
            take=add[j:j+40]
            rows=ts[take,None,:]
            b=bits(4)
            late=l[rows[:,:,None,:],b[:,None,:],b[None,:,:]]
            buf[take]=m[rows,b].sum(-1)-(late_min(late,cap)*product_prob(q[rows,b])).sum(-1)
        best_t=buf[ids[:,None,:],codes].max(2)
        val=base[nxt]-(best_t*product_prob(p[s])).sum(1)
        assert np.all(lo[nxt]<=val+1.e-9)
        for i,v in zip(nxt,val):
            if (float(v),int(i))<(best,winner):
                best,winner=float(v),int(i)
        size=min(64,4*size)
        used+=len(nxt)
    stop=used==len(lo) or lo[order[used]]>best+1.e-10
    lower=best if stop else min(best,float(lo[order[used]]))
    assert 0<=winner<len(lo)
    return dict(S=candidates[winner].tolist(),value=best,lower=lower,first_bound=float(lo.min()),
                considered=used,T_count=int(np.isfinite(buf[:,0]).sum()),finished=bool(stop),
                best_gap=best-lower)


def run_sweep():
    rng=np.random.default_rng(51279)
    worst=0.
    for j in range(24):
        n,h,k=9,6,1+j%6
        g=rng.integers(-4,5,(n,2)).astype(float)
        p=rng.random(n)
        p[:2]=[0.,1.]
        sets=combos(n,h)
        ref=(np.sort(g[sets[:,None,:],bits(h)],axis=2)[:,:,-k:].sum(-1)*product_prob(p[sets])).sum(-1)
        worst=max(worst,float(abs(ref-sweep(g,p,sets,k)).max()))
    assert worst<1.e-10
    out=[]
    for j in range(8):
        n=16
        p=rng.uniform(.1,.9,n)
        q=rng.uniform(.1,.9,(n,2))
        e=rng.uniform(1.8,3.,n)
        m=e[:,None]+rng.uniform(-.5,.3,(n,2))
        scale=[.002,.01,.05,.2][j%4]
        l=m[:,:,None,None]+rng.uniform(-.4,.2,(n,2,2,1))
        l=l+scale*(rng.normal(size=(n,2,2,8))-.5*TILES/305)
        tab=e,m,l,p,q
        begin=time.perf_counter()
        fast=screen(tab,(0.,scale/256.,scale/128.))
        next_time=time.perf_counter()
        ref=solve(*tab)
        end=time.perf_counter()
        assert fast['finished'] and np.array_equal(fast['S'],ref['S'])
        assert abs(fast['value']-ref['value'])<=1.e-9
        out.append(dict(**fast,scale=scale,fast=next_time-begin,full=end-next_time))
    return dict(check=worst,rows=out)


if __name__=='__main__':
    result=run_sweep()
    Path('result.json').write_text(json.dumps(result,allow_nan=False,separators=(',',':')))
    print(result['check'])
