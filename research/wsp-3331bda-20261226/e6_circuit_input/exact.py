"""Exact dyadic centers and exhaustive projected separation."""
from design import *
from identify import *
from full_rank import D,dyadic
from itertools import combinations,product


def cells(integer,bits,den):
    return np.asarray((integer*(1<<bits)+den//2)//den,dtype=np.int64)


def signed_matrix(net,X):
    w=dyadic(joined(net))
    x=dyadic(X)
    a,b=CROSS.T
    base=w@x.T
    # Keep each temporary increment bounded in size.
    for start in range(0,len(a),256):
        i,j=a[start:start+256],b[start:start+256]
        yield base[None]+(w[:,i]-w[:,j]).T[:,:,None]*(x[:,j]-x[:,i]).T[:,None,:]


def absolute_codes(net,X,bits):
    return np.concatenate([cells(abs(z),bits,D**2).reshape(-1,len(X))
                             for z in signed_matrix(net,X)])


def energy_codes(net,X,bits):
    x=dyadic(X)
    pre=dyadic(joined(net))@x.T
    original=np.sum(pre**2,axis=0)
    change=x[:,KEY].T*MUL[:,None]*(D//32)
    affected=original+change*(2*pre[:,None,:]+change)
    energy=np.vstack((original,affected.reshape(-1,len(X))))
    return cells(energy,bits,D**4)


def groups(n):
    # If four of seven positions could agree, two are together in one
    # of the three disjoint groups. The same cover suffices for five of eight.
    if n==7:return [(0,1,2),(3,4),(5,6)]


def energy_groups(X):
    # For five of eight possibly agreeing positions, one side holds
    # three. Split the rows to minimize repeated zero cells.
    opts=[]
    for a in combinations(range(8),4):
        if 0 not in a:continue
        b=tuple(sorted(set(range(8))-set(a)))
        repeated=sum(int(np.sum((X[list(s)]==0).sum(0)>=3))for s in (a,b))
        opts.append((repeated,a,b))
    _,a,b=min(opts)
    return [a,b]


def blocks(z):
    index=np.lexsort(z.T)
    data=z[index]
    edges=np.flatnonzero(np.any(data[1:]!=data[:-1],axis=1))+1
    cuts=np.r_[0,edges,len(z)]
    lengths=np.diff(cuts)
    for j in range(1,int(lengths.max())):
        active=lengths>j
        if not active.any():break
        counts=lengths[active]-j
        left=cuts[:-1][active]
        locations=np.repeat(left-np.cumsum(counts)+counts,counts)+np.arange(counts.sum())
        yield index[locations],index[locations+j]


def separation(table,X,tolerance=4):
    n=table.shape[1]
    sets=groups(n)if n==7 else energy_groups(X)
    count=0
    # All entries in a bucket have coordinate diameter <=2*tolerance+1.
    step=tolerance+1
    for s in sets:
        for subset in combinations(s,2 if n==7 else 3):
            for offsets in product((0,step),repeat=len(subset)):
                bins=(table[:,subset]+offsets)//(2*step)
                for i,j in blocks(bins):
                    bad=np.flatnonzero((abs(table[i]-table[j])>tolerance).sum(1)<4)
                    if len(bad):
                        a,b=int(i[bad[0]]),int(j[bad[0]])
                        return dict(separated=False,collide=[a,b],
                             gap=abs(table[a]-table[b]).tolist())
                    count+=len(i)
    return dict(separated=True,comparisons=count,partition=sets)


def static_check(net,bits):
    x=cells(abs(dyadic(joined(net)[:,:85])),bits,D)
    assert np.max(x)<2**52
    intra=int(np.min(np.diff(np.sort(x,axis=1),axis=1)))
    # A sufficient inter-row test even after arbitrary column reordering.
    across=np.sort(x,axis=1)
    i,j=np.triu_indices(len(x),1)
    disjoint=[]
    for a,b in zip(i,j,strict=True):
        overlap=(abs(across[a,:,None]-across[b,None,:])<=4).any(1).sum()
        disjoint.append(85-int(overlap))
    return dict(within_gap=intra,unmatched=min(disjoint))


if __name__=='__main__':
    cfg,_=make_parent(0)
    net=cfg['network']
    print(static_check(net,36))
    for n in (7,8):
        p,X,info=choose(cfg,n)
        z=absolute_codes(net,X,36)if n==7 else energy_codes(net,X,36)
        print(n,z.shape,separation(z,X),flush=True)