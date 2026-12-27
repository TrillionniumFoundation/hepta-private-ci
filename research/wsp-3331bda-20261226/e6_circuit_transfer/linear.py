"""Exact rank lower bounds for stored binary64 rows and a real ambiguity witness."""
from native import *
from functools import lru_cache
from math import comb
from scipy.linalg import qr

PRIME=1000000007
@lru_cache(None)
def invert(den):return pow(den,-1,PRIME)


def words(a):
    flat=[(n%PRIME)*invert(d)%PRIME for n,d in map(float.as_integer_ratio,map(float,a.flat))]
    return np.array(flat,dtype=np.int64).reshape(a.shape)


def reduce(A):
    # Rows are measurements. Eliminate on the transpose to retain row IDs.
    M=A.T.copy()
    piv=[];r=0
    for col in range(M.shape[1]):
        pick=np.flatnonzero(M[r:,col])
        if not len(pick):continue
        j=r+int(pick[0])
        M[[j,r]]=M[[r,j]]
        v=(M[r]*invert(int(M[r,col])))%PRIME
        M=(M-M[:,col,None]*v[None,:])%PRIME
        M[r]=v
        piv.append(col)
        r+=1
        if r==len(M):break
    assert np.array_equal(M[:r,piv],np.eye(r,dtype=np.int64))
    return piv,M


def proof(Z):
    n,d=Z.shape
    assert n==d+3
    piv,M=reduce(Z)
    if len(piv)!=d:return False
    other=sorted(set(range(n))-set(piv))
    C=np.zeros((n,3),dtype=np.int64)
    C[piv]=(-M[:,other])%PRIME
    C[other]=np.eye(3,dtype=np.int64)
    count=0
    for i in range(n-2):
        P=np.cross(C[i],C[i+1:-1])%PRIME
        dots=(P@C[i+2:].T)%PRIME
        valid=np.triu(np.ones_like(dots,dtype=bool))
        if not np.all(dots[valid]):return False
        count+=int(valid.sum())
    assert count==comb(n,3)
    return True


def exact_rank(A):return len(reduce(words(A))[0])


def cover(A,allowed,required=()):
    m,d=A.shape
    v=np.array(allowed,dtype=int)
    r=len(required)
    if len(v)<d+3:return dict(available=len(v),missing=d+3-len(v))
    assert list(required)==list(v[:r])
    old=A[v[:r]]
    pool=A[v[r:]]
    if r:
        Q=np.linalg.qr(old.T,mode='reduced')[0]
        trial=pool-pool@Q@Q.T
    else:trial=pool
    proposed=qr(trial.T,mode='economic',pivoting=True)[2]
    rng=np.random.default_rng(89214447+d)
    modular=words(A)
    for attempt in range(24):
        if attempt==0:slots=proposed[:d+3-r]
        else:slots=rng.choice(len(pool),size=d+3-r,replace=False)
        keep=np.r_[v[:r],v[r:][slots]]
        if proof(modular[keep]):
            s=np.linalg.svd(A[keep],compute_uv=False)
            return dict(available=len(v),retained=r,selected=d+3,verified=True,
                        triples=comb(d+3,3),attempt=attempt+1,
                        condition=float(s[0]/s[-1]),sigma=float(s[-1]),
                        selection=digest(pack(keep.tolist())))
    return dict(available=len(v),verified=False)


def views(f,X):
    world=names(f)
    cal=world<64
    Z=np.column_stack((X,np.ones(len(X))))
    assert np.array_equal(Z[:,5],2*Z[:,6])
    assert np.flatnonzero(np.ptp(Z,axis=0)==0).tolist()==[9,10,11,85]
    A=np.delete(Z,[6,9,10,11],axis=1)
    B=np.delete(Z,[6,9,10,11,75],axis=1)
    assert A.shape[1]==82 and B.shape[1]==81
    rows={}
    for label,a in [('all_input_words',Z),('input_quotient',B),('signed_linear',A)]:
        rows[label]=dict(rank_floor=[exact_rank(a[idx])for idx in (cal,~cal,np.ones(len(Z),bool))])
        if label!='all_input_words':
            rows[label]['cover']=cover(a,np.flatnonzero(cal))
    for tag,mask in [('B',np.ones(len(cal),bool)),('W',f.L[:,1]&~f.L[:,2]&~f.L[:,3]),
                     ('R',f.L[:,2]),('P',f.L[:,3])]:
        ids=np.flatnonzero(mask&cal)
        more=np.flatnonzero(mask&~cal)
        r=[exact_rank(f.H[z])for z in (ids,more,np.r_[ids,more])]
        rows[tag]=dict(rank_floor=r,first=len(ids),later=len(more),cover=cover(f.H,ids))
        if tag=='P':rows[tag]['combined']=cover(f.H,np.r_[ids,more],ids)
    return rows


def first_pmfs(f,w,model):
    actor=w.Policy(model)
    pool=[]
    for i in range(64):
        graph,o,_=w.entries[f'{i:04d}']
        c=Counter()
        remote=f.e.DynamicActions('verify',actor,o['public'],o['states'],o['masks'],w.legal,w.argmax,c)
        pmf,reached=f.verify.forward(graph,remote,c)
        assert reached==set(remote.cache)
        pool.append(pmf)
    return pool


def ambiguity(f,w):
    # H contains the rounded hidden rows plus an intercept. The 44-row
    # support defines a real affine null space in the 49-parameter P head.
    split=names(f)
    first=(split<64)&f.L[:,3]
    later=(split>=64)&f.L[:,3]
    H=f.H[first]
    assert H.shape==(44,49) and exact_rank(H)==44
    N=np.linalg.svd(H,full_matrices=True)[2][44:].T
    b=f.scores(f.Y)
    a=f.predict(f.Y)
    alt=np.where(f.L,b,-np.inf)
    alt[:,3]=-np.inf
    distance=np.max(alt,axis=1)-b[:,3]
    proj=f.H@N
    size=np.linalg.norm(proj,axis=1)
    idx=np.flatnonzero(later&(size>1.e-10))
    ratio=abs(distance[idx])/size[idx]
    j=idx[int(np.argmin(ratio))]
    sign=1. if a[j]!=3 else -1.
    shift=(distance[j]+sign*1.e-6)*(N@proj[j])/(size[j]**2)
    score=f.H@shift
    assert np.max(abs(score[first]))<1.e-11
    b2=b.copy();b2[:,3]+=score
    assert np.argmax(np.where(f.L[j],b2[j],-np.inf))!=a[j]
    bench=Bench(f,w)
    out={}
    items=[('E6',f.parent),('Q46',f.q),('B17',f.b),('sum',combo(f))]
    for key,src in items:
        base=bench.run(src,key)
        t=head(src)
        t[2]+=shift
        model=merge(f.parent,front(f.parent),t)
        x=w.Policy(src)
        y=w.Policy(model)
        signal=0.
        for i in np.flatnonzero(split<64):
            name,tag,row=f.keys[i].split(':')
            cfg=w.entries[name][1]
            p=cfg['public'];s=cfg['states'][int(row)]
            lhs=np.asarray(x.predict(p,s)['q'])[f.L[i]]
            rhs=np.asarray(y.predict(p,s)['q'])[f.L[i]]
            signal=max(signal,float(np.max(abs(lhs-rhs))))
            assert np.array_equal(np.rint(lhs*2**24),np.rint(rhs*2**24))
            assert np.rint(lhs.sum()*2**24)==np.rint(rhs.sum()*2**24)
        result=bench.run(model)
        same=first_pmfs(f,w,src)==first_pmfs(f,w,model)
        if key!='sum':assert same
        out[key]=dict(first_peak=signal,first_exact=same,candidate=result,Jdifference=result['J']-base['J'])
    return dict(dimension=5,minimum_boundary=float(min(ratio)),dose=float(np.linalg.norm(shift)),
           max_coefficient=float(np.max(abs(shift))),effect=out)


if __name__=='__main__':
    f,w=open_train()
    X=matrix(f,w)
    r=views(f,X)
    print(r,flush=True)
    save('linear.json',r)
    a=ambiguity(f,w)
    print(a['dose'],a['effect']['E6']['Jdifference'],flush=True)
    save('witness.json',a)
