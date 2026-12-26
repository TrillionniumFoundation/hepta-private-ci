"""Post-hoc identifiability bound for the finite intervention pool only."""
from active import *
from collections import Counter

def count(pair):
    i,kind=pair
    seed=730130108+3251*(len(CLASSES)*i+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,loc=inject(rng,p,kind)
    tr,roots,later,_=data(seed+81)
    x=tr[0]
    pool=np.vstack((roots[0][:96],later[0][:32]))
    allrows=np.vstack((x,pool))
    y=net(p,allrows).astype(np.float16)
    _,boxes,n=quantized.candidates(q,allrows,y)
    k,ix=loc[0]
    delta=int(np.rint((p[k][ix]-q[k][ix])*quantized.S))
    assert any(name==k and idx==ix and lo<=delta<=hi for name,idx,lo,hi in boxes)
    order=rng.permutation(len(pool)).tolist()
    cand,_,history=fit(q,x,lambda obs:net(p,obs).astype(np.float16),pool,'active',order)
    exact=int(cand is not None)
    if n==1:
        return kind,'active_success' if exact else 'pool_unique_unused'
    assert not exact
    # Exhibit a second fault hypothesis that exactly reproduces all available teacher rows.
    for name,idx,lo,hi in boxes:
        for alt in (lo,hi,(lo+hi)//2):
            if name==k and idx==ix and alt==delta:
                continue
            other,_=apply(q,(name,idx,float(q[name][idx]+alt/quantized.S)))
            if np.array_equal(net(other,allrows).astype(np.float16),y):
                return kind,'ambiguous_witness'
    return kind,'uncertified'
if __name__=='__main__':
    import multiprocessing as mp
    total=Counter()
    values={k:Counter() for k in KEYS}
    with mp.get_context('fork').Pool(3) as pool:
        for k,flag in pool.imap(count,[(i,k) for i in range(16) for k in KEYS]):
            values[k][flag]+=1
            total[flag]+=1
    print(json.dumps(dict(seed=730130108,total=total,rows=160,by_kind=values),indent=2))
