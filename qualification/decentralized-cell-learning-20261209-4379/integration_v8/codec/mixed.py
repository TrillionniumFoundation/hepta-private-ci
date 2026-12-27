"""Reuse the 768D solver when adding a code-indexed encoder. Profile-level inference only."""
from compare import *
from time import perf_counter
def train(d,F):
    j=d.train()
    X,Y,w=d.batch(j)
    ids=np.array([code(d.dm,d.rows[i][4])for i in j])
    P=csr_matrix((np.ones(len(j)),(np.arange(len(j)),ids)),shape=(len(j),len(F)))
    G,H=mass(X,Y,w)
    S=(X.T@P.multiply(w[:,None])).toarray()
    C=P.T@(w[:,None]*Y)
    return G,H,S,C
def setup(G,H,S,reg):
    T=G.copy();T.flat[::len(G)+1]+=reg
    W0=la.cho_solve(la.cho_factor(T),np.hstack([H,S]))
    return W0[:,:H.shape[1]],W0[:,H.shape[1]:]
def apply(W,A,S,C,B,reg):
    T=np.diag(C.sum(1))-S.T@A
    Y=C-S.T@W
    V=B@direct(B.T@T@B,B.T@Y,reg)
    return W-A@V,V
def raw(G,H,S,C,F,reg):
    L=S@F
    y=direct(np.block([[G,L],[L.T,F.T@(C.sum(1)[:,None]*F)]]),np.vstack([H,F.T@C]),reg)
    return y[:len(G)], F@y[len(G):]
def timed(d,F,reg):
    G,H,S,C=train(d,F)
    ids,X,score=d.judge('test');keys=np.array([code(d.dm,d.rows[i][4])for i in ids])
    r=np.frombuffer((RD/'q24.bin').read_bytes(),dtype='<i4').reshape(168,1024).astype(np.int64)
    assert np.max(np.abs(r))<=2**24
    assert F.shape==(168,1024)
    dot=r@r.T
    norms=np.sqrt(np.diag(dot).astype(float))
    K=dot/norms[:,None]/norms[None,:]
    B=la.cholesky(K,lower=True)
    cache=setup(G,H,S,reg)
    def refit():return apply(*setup(G,H,S,reg),S,C,B,reg)
    def cached():return apply(*cache,S,C,B,reg)
    def full():return raw(G,H,S,C,F,reg)
    methods=dict(raw=full,schur=refit,reuse=cached)
    W0,Z0=full();Y0=X@W0+Z0[keys];base=Y0.argmax(1)
    rng=np.random.default_rng(4379)
    repetitions=[];errors={}
    for i in range(9):
        timings={}
        for name in rng.permutation(list(methods)):
            start=perf_counter()
            W,Z=methods[name]()
            Y=X@W+Z[keys];pred=Y.argmax(1)
            elapsed=perf_counter()-start
            timings[str(name)]=elapsed
            if i==0:errors[str(name)]=dict(flips=int(sum(pred!=base)),max_abs=float(abs(Y-Y0).max()))
        repetitions.append(timings)
    return dict(trials=repetitions,errors=errors,reg=reg,score=score(base)['score'],compared_input='normalized exact Q24 rows',
        median={k:float(np.median([t[k]for t in repetitions]))for k in methods},
        ratios={k:float(np.median([t['raw']/t[k] for t in repetitions]))for k in methods})
def run():
    # F is normalized from the exact Q24 dictionary. Compute K from the original integers before normalization.
    Q=np.frombuffer((RD/'q24.bin').read_bytes(),dtype='<i4').reshape(168,1024)
    assert sha(Q.tobytes())=='256b077c9a0eda49489f82d57be585d3ccdeb2f0e8f76552c13c36a023cd749a'
    F=normalize(Q.astype(float)/2**24)
    test,_=dataset('test')
    choices=json.loads((HERE/'full_dev.json').read_text())
    out={dm:timed(d,F,choices[dm]['choices']['qwen_plus_full_v8'])for dm,d in test.items()}
    (HERE/'mixed.json').write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    for dm,y in out.items():print(dm,y['errors'],y['ratios'],y['score'])
if __name__=='__main__':run()
