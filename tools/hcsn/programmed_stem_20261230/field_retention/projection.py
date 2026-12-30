"""Closed-form residual editor and bounded integer readout. No sampled decoder, gradient or stochastic fit."""
from signals import *
MIN_FREE=.125
CAP=64
TRAIN_MARGIN=.01
UNIT=SCALE**2
def q(x):return np.rint(SCALE*x).astype(np.int64)
def guard(n):
    # Weight rounding against the proposal and HIA input rounding against the exact spectral readout.
    return 64*(.5/SCALE+32/(1<<24)+1e-12)+2.5*n*.5/SCALE
def score(x,sign,weights):
    w=np.asarray(weights)
    if x.ndim!=2 or x.shape[1]>96 or w.shape!=(x.shape[1],) or w.dtype.kind!='i':raise ValueError('dimension')
    if not np.isfinite(x).all() or np.max(abs(x))>2.5 or sum(abs(int(n)) for n in w)>SCALE*CAP or sign not in (-1,1):
        raise ValueError('domain')
    return sign*UNIT+q(x)@w.astype(np.int64)
def freeze(x):
    lines=np.unique(x,axis=0)
    if len(lines)==0:return np.zeros((0,x.shape[1]))
    _,s,v=np.linalg.svd(lines,full_matrices=False)
    return v[s>1e-10*max(1,s[0])]
def correct(x,y,sign):
    # The finite iteration adds a single closed-form projection per transaction.
    n=x.shape[1]
    w=np.zeros(n,float)
    before=sign+x@w
    locked=(sign==y)
    initial=locked.copy()
    journal=[]
    while True:
        targets=np.where(~locked)[0]
        if not len(targets):break
        basis=freeze(x[locked])
        raw=x[targets]
        free=raw-(raw@basis.T)@basis
        dist=np.linalg.norm(free,axis=1)
        offers=[]
        unique=set()
        for r,i in enumerate(targets):
            if dist[r]<MIN_FREE:continue
            key=x[i].tobytes()
            if key in unique:continue
            unique.add(key)
            # Minimum norm in one old-score nullspace. Ties depend on numerical features, not row IDs.
            offers.append((abs(y[i]-before[i])/dist[r],key,r,i))
        for _,key,r,i in sorted(offers):
            v=free[r]
            target=w+v*((y[i]-before[i])/(v@v))
            if abs(target).sum()>CAP or sum(abs(int(z)) for z in q(target))>CAP*SCALE:continue
            after=sign+x@target
            keep=float(np.max(abs(after[locked]-before[locked]),initial=0.))
            if keep>1e-8 or abs(after[i]-y[i])>1e-8 or abs(after).min()<TRAIN_MARGIN:continue
            fresh=(after*y>0)
            if not (fresh[i] and fresh[locked].all()):continue
            if abs(after[initial]-sign).max(initial=0)>1e-7:continue
            committed=score(x,sign,q(target))/UNIT
            assert np.array_equal(committed>0,after>0)
            assert abs(committed-after).max()<=guard(n)
            journal.append(dict(rank=len(basis),freedom=round(float(dist[r]),9),
                  gained=int(fresh.sum()-locked.sum()),cost=round(float(abs(target).sum()),8),
                  old_drift=keep,delta=(q(target)-q(w)).tolist()))
            w,before,locked=target,after,fresh
            break
        else:break
        assert len(journal)<=n
    committed=score(x,sign,q(w))/UNIT
    drift=float(abs(committed[initial]-sign).max(initial=0))
    assert (committed[initial]*sign>0).all() and drift<=guard(n)+1e-7
    return q(w).tolist(),journal,drift
def index_rows(z):
    out=defaultdict(list)
    for i,(a,w,h) in enumerate(z):out[a].append(i)
    return {k:np.array(v,int) for k,v in sorted(out.items())}
def fit(z,signs,signals,outcome):
    idx=index_rows(z)
    bank,receipt,summary={},{},{}
    for mode,x in signals.items():
        cols=x.shape[1]
        updates={}
        log={}
        peak=0.
        bits=0
        if mode!='parent':
            for a,rows in idx.items():
                w,ledger,d=correct(x[rows],outcome[rows],int(signs[a]))
                if ledger:
                    updates[str(a)]=w
                    log[str(a)]=ledger
                    peak=max(peak,d)
                    bits+=sum(j['gained'] for j in ledger)
        bank[mode]=dict(cols=cols,rows=updates)
        receipt[mode]=log
        summary[mode]=dict(addresses=len(updates),gained=bits,steps=sum(map(len,log.values())),
            payload_bytes=(4*cols+2)*len(updates),score_guard=guard(cols),locked_max_drift=peak,
            max_l1=max([sum(abs(i) for i in w)/SCALE for w in updates.values()]+[0.]))
    return bank,receipt,summary
def apply(z,signs,signals,weights):
    """Accept only stored known modes and physical features. Return integer Q40 logits."""
    idx=index_rows(z)
    out={}
    for mode,X in signals.items():
        m=weights[mode]
        if X.shape!=(len(z),m['cols']):raise ValueError('model dimension')
        arr=np.empty(len(z),np.int64)
        for a,rows in idx.items():
            key=str(a)
            if key not in m['rows']:arr[rows]=signs[a]*UNIT
            else:arr[rows]=score(X[rows],int(signs[a]),m['rows'][key])
        out[mode]=arr
    return out
def replay(bank,journal,z,y,signs,pulse):
    idx=index_rows(z)
    receipts={}
    for name,part in bank.items():
        dim=part['cols']
        forward=back=0
        peak=0.
        for addr,sequence in journal[name].items():
            a=int(addr)
            x=pulse[name][idx[a]]
            good=y[idx[a]]
            old=int(signs[a])
            raw=np.zeros(dim,np.int64)
            values=score(x,old,raw)
            base=values*good>0
            memory=values.copy()
            for step in sequence:
                raw+=step['delta']
                nxt=score(x,old,raw)
                success=nxt*good>0
                assert success[base].all() and int(sum(success)-sum(base))==step['gained']
                peak=max(peak,float(abs(nxt[base]-memory[base]).max(initial=0)/UNIT))
                memory[~base]=nxt[~base]
                base=success
                forward+=1
            assert raw.tolist()==part['rows'][addr]
            for step in sequence[::-1]:
                raw-=step['delta']
                back+=1
            assert not raw.any() and np.array_equal(score(x,old,raw),values)
        receipts[name]=dict(forward=forward,undo=back,locked_cumulative_drift=peak)
        assert peak<=2*guard(dim)+1e-6
    return receipts
def evaluate(z,signs,pulse,direct,bank):
    logits=apply(z,signs,pulse,bank)
    check={}
    for name,y in logits.items():
        out=np.where(y==0,logits['parent'],y)>0
        # Direct F64 algebraic table, zero-order integrals and decoded weights.
        alt=np.empty(len(y),float)
        for a,t in index_rows(z).items():
            w=bank[name]['rows'].get(str(a))
            alt[t]=signs[a] if not w else signs[a]+direct[name][t]@(np.array(w,float)/SCALE)
        err=float(abs(alt-y/UNIT).max())
        limit=guard(bank[name]['cols'])
        assert err<=limit
        check[name]=dict(guarded=int(sum(abs(y/UNIT)>limit)),min_abs=float(abs(y).min()/UNIT),
                max_direct_gap=err,direct_disagreement=int(sum((alt>0)!=out)),
                output=sha(out.astype('u1').tobytes()),raw=sha(y.astype('<i8').tobytes()))
    return logits,check
