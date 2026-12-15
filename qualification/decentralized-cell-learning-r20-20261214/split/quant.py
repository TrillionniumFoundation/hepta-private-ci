"""Exact expansion after bounded lossy communication. No quantized records exported."""
from learn import *
from scipy.linalg import cholesky,solve_triangular
from collections import Counter

def local(x,err,bits):
    b=csr_matrix(bits,dtype=float)
    a=np.stack([2*(b.T@x.multiply(y[:,None])).toarray() for y in err.T],axis=-1)
    a-=x.T@err
    return a

def encode(a):
    scale=np.abs(a).max(1,keepdims=True)/127
    scale[scale==0]=1
    levels=np.rint(a/scale)
    assert np.abs(levels).max()<=127
    z=levels.astype(np.int8)
    radius=np.sqrt(np.square(a-z*scale).sum((1,2)))
    return z,scale,radius

def normh(a,l):
    q,p,k=a.shape
    r=solve_triangular(l,a.transpose(1,0,2).reshape(p,-1),lower=True,check_finite=False)
    return np.linalg.norm(r.reshape(p,q,k),axis=(0,2))

def bounded(shards,g):
    l=cholesky(plus(g,32),lower=True,check_finite=False)
    approx=np.zeros_like(shards[0]);error=np.zeros(len(approx))
    sent=0
    for s in shards:
        z,scale,r=encode(s)
        sent+=z.nbytes+scale.nbytes+r.nbytes
        approx+=z*scale
        error+=r
    est=normh(approx,l)
    high=(est+error/np.sqrt(32))**2
    low=np.maximum(0.,est-error/np.sqrt(32))**2
    best=-1.;who=-1;calls=0
    for i in np.argsort(-high,kind='stable'):
        if high[i]<best-1e-8:break
        row=sum(x[i:i+1]for x in shards)
        calls+=1
        val=normh(row,l)[0]**2
        if val>best or (val==best and i<who):best=float(val);who=int(i)
    # Audit only. This full computation is excluded from the protocol.
    full=normh(sum(shards),l)**2
    assert who==full.argmax() and abs(best-full[who])<1e-7
    assert np.max(full-high)<1e-7 and np.max(low-full)<1e-7
    unit=len(shards)*shards[0][0].nbytes
    return who,dict(exact=calls,base=unit*len(high),quant=sent,
                    total=sent+calls*unit,gain=round(best,6),
                    approx_right=bool(est.argmax()==who),
                    max_interval=round(float(np.max(high-low)),6))

def selected_term(corpus,tr,gate):
    if gate<61:return ('bit',int(gate))
    u,v=corpus.by_word
    n=np.asarray(((u[tr]+v[tr])>0).sum(axis=0)).ravel()
    terms=[]
    for mask,k in ((corpus.unigram,384),(~corpus.unigram,128)):
        ids=np.flatnonzero(mask & (n>0))
        terms.extend(ids[np.argsort(-n[ids],kind='stable')[:k]])
    j=terms[gate-61]
    return ('unigram' if corpus.unigram[j] else 'bigram',int(j))

def run_quant(tau):
    pins={p.name:sha(p.read_bytes()) for p in [D/'quant.md',D/'learn.py',D/'quant.py']}
    prior=json.loads((V/'words.json').read_bytes())
    starts=endpoints(tau);corpus=Corpus(tau)
    logs=[];terms=Counter()
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        tr,sizes,L=converge(corpus,starts,tr,te)
        assert sizes==prior['sizes'][f]
        x=csr_matrix(np.column_stack((d.X[tr],np.ones(len(tr)),L[tr,:512])))
        y=d.Y[tr]
        bits,ok,sz=feasible(x,d.owner[tr])
        g,c=stats(x,y)
        w=apply(factor(plus(g,2)),c)
        err=y-x@w
        shards=[]
        for source in sorted(set(d.source[tr])):
            m=d.source[tr]==source
            shards.append(local(x[m],err[m],bits[m]))
        assert len(shards)==3
        winner,row=bounded(shards,g)
        term=selected_term(corpus,tr,ok[winner])
        terms[term]+=1
        row.update(fold=f,kind=term[0],candidates=len(ok))
        logs.append(row)
        print(f,row['kind'],row['exact'],len(terms),file=sys.stderr,flush=True)
    return dict(pins=pins,folds=logs,distinct=len(terms),
                agreements=sum(n*(n-1)//2 for n in terms.values()),
                frequencies=sorted(terms.values(),reverse=True))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run_quant(Path(sys.argv[1])),sort_keys=True,indent=2))
