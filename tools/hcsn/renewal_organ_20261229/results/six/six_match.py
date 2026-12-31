"""Exhaustive alignments and a separate Gaussian reference. No observations from the study."""
from six_align import assign,select_emissions
from six_states import W,BASE,SIZES
from six_curve import correction,calc,project
import itertools,math,numpy as np
def oracle(y,e,l,pr):
    n,_,h=e.shape
    m=6*h+7
    best=(-np.inf,None);paths=0
    for seq in itertools.combinations_with_replacement(range(m),n-6*h):
        lengths=np.bincount(seq,minlength=m)
        tags=[];value=[]
        for j in range(7):
            span=lengths[j*(h+1)]
            hit,stop=pr[:,j]
            if not span:value.append(math.log1p(-hit))
            else:
                value.extend([math.log(hit),math.log(stop),(span-1)*math.log1p(-stop)])
                tags.extend([W*h]*span)
            if j==6:break
            k=y[j]
            for r in range(h):
                a=len(tags);b=lengths[j*(h+1)+r+1]+1
                tags.extend([k*h+r]*b)
                value.extend([math.log(l[k]),(b-1)*math.log1p(-l[k])])
                value.extend(list(e[a:a+b,j,r]))
        score=math.fsum(value)
        assert len(tags)==n
        if score>best[0]:best=(score,tags)
        paths+=1
    return paths,best
def test():
    seed=443381
    rng=np.random.default_rng(seed)
    ncheck=npaths=0
    error=0.
    for h in (1,2,4):
        lens=6*h+np.arange(4)
        e=rng.normal(size=(4,lens.max(),6,h))
        word=BASE+np.array([rng.integers(k,size=4) for k in SIZES]).T
        leave=rng.uniform(.08,.87,W)
        gap=rng.uniform(.04,.99,(2,7))
        tags,totals=assign(e,lens,word,leave,gap)
        for j,n in enumerate(lens):
            paths,(score,state)=oracle(word[j],e[j,:n],leave,gap)
            assert tags[j,:n].tolist()==state and np.all(tags[j,n:]==-1)
            error=max(error,abs(totals[j]-score));ncheck+=1;npaths+=paths
    assert error<1.e-10
    n=2*W+1;d=9;rank=7
    x=rng.normal(size=(6,13,d)).astype('<f4')
    u=rng.normal(size=(n,rank))
    z=rng.normal(size=(n,rank,rank))
    m=(z@z.transpose(0,2,1))/rank
    shrink=.15
    c=correction(u,m,np.ones(n),shrink)
    center=rng.normal(size=d).astype('<f4')
    v=rng.normal(size=(d,rank)).astype('<f4')/np.float32(3)
    emit=rng.normal(size=(n-1,d+1)).astype('<f4')
    w=dict(emit=emit,curve=c,center=center,project=v)
    predicted=calc(c,project(x,w))
    actual=[]
    residual=(x.astype(float)-center)@v.astype(float)
    for k in range(n):
        sigma=(m[k]+np.eye(rank)*shrink)/(1+shrink)
        q=(residual-u[k]).reshape(-1,rank)
        whiten=np.linalg.solve(np.linalg.cholesky(sigma),q.T).T
        actual.append(-.5*(np.sum(whiten**2-q**2,1)+np.linalg.slogdet(sigma)[1]))
    exact=np.array(actual).T.reshape(6,13,n)
    discrepancy=float(abs(predicted-(exact[:,:,:-1]-exact[:,:,[-1]])).max())
    assert discrepancy<5.e-5
    word=BASE+np.array([rng.integers(k,size=6) for k in SIZES]).T
    masked=select_emissions(w,x,word,2)
    full=(calc(emit,x)+predicted).reshape(6,13,W,2)
    subset=np.stack([full[i][:,s,:]for i,s in enumerate(word)])
    difference=float(abs(masked-subset).max())
    assert difference<1.e-10
    return dict(seed=seed,utterances=ncheck,paths=npaths,score_error=float(error),
                correction_entries=int(predicted.size),f32_vs_cholesky=discrepancy,
                selected_entries=int(masked.size),full_vs_subset=difference)
if __name__=='__main__':
    import json
    print(json.dumps(test(),sort_keys=True,indent=1))
