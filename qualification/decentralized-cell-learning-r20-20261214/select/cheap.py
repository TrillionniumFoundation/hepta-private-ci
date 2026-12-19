"""Replay the three-vote selector without any local candidate search after the pilot."""
from choose import D,R,Corpus,endpoints,partition,FOLDS,ORDER,METHODS,fit,metrics,intervals,word_keys
from choose import np,d,stats,apply,factor,plus,solve_gate,service,csr_matrix,struct,sys,Path,sha,json,N

def calibrate(x,ids,holdout,locked):
    support=ids[~np.isin(d.owner[ids],holdout)]
    valid=ids[np.isin(d.owner[ids],holdout)]
    a=x[support];y=d.Y[support];q=x[valid]
    g,c=stats(a,y)
    h=factor(plus(g,2));w=apply(h,c)
    pred=[(q@w).argmax(1)]
    assert locked!=47
    for k in (locked,47):
        j=k+int(k>=61)
        b=a[:,j].toarray().ravel()>0
        u,v,*_=solve_gate(a,y,b,g,c,h,w)
        pred.append(service(q,q[:,j].toarray().ravel()>0,u,v).argmax(1))
    counts=[]
    for z in pred:
        counts.extend([int(sum(z==d.y[valid])),int(sum((z!=0)&(d.y[valid]==0)))])
    return struct.pack('>6I',*counts)

def replay(corpus,starts,f):
    tr,te,shards=partition(f)
    pilot=shards['A']
    lang=corpus.lexical(pilot)
    x=csr_matrix(np.column_stack((d.X,np.ones(N),lang[:,:512])))
    pool=np.unique(d.owner[shards['a']])
    holdout=np.random.default_rng((20261215,f)).permutation(pool)[:len(pool)//2]
    locked=None
    records=[]
    for ix,state in enumerate(ORDER):
        votes=[]
        if state!=state.upper():
            for src in sorted(set(state.upper())):
                ids=np.sort(np.r_[shards[src],shards[src.lower()]])
                packet=calibrate(x,ids,holdout,locked)
                votes.append(list(struct.unpack('>6I',packet)))
        if votes:
            totals=np.array(votes).sum(0)
            mode=METHODS[(totals[::2]-totals[1::2]).argmax()]
        else:
            mode='locked' if ix else 'adaptive'
        train=np.sort(np.concatenate([shards[a] for a in state]))
        pred,k,receipt=fit(x,train,te,locked,mode)
        assert bool(receipt)==(ix==0)
        if ix==0:locked=k
        records.append((state,mode,pred,votes))
    out=[]
    strata=intervals(tr,te,corpus,starts,word_keys(corpus,pilot))
    for state,mode,pred,votes in records:
        v=np.full(N,-1);v[te]=pred
        out.append(dict(active=state,mode=mode,totals={k:metrics(v,r)for k,r in strata.items()},votes=votes))
    print(f,file=sys.stderr,flush=True)
    return out

def run(tau):
    corpus=Corpus(tau);starts=endpoints(tau)
    all_records=[replay(corpus,starts,f) for f in FOLDS]
    prior=json.loads((D/'decisions.json').read_bytes())
    base=json.loads((R/'drift/results.json').read_bytes())
    calls=0;traces=[]
    for k,log in enumerate(all_records):
        for ix,row in enumerate(log):
            old=prior['logs'][k]['episodes'][ix]
            assert row['mode']==old['cheap'] and row['votes']==[a['votes'][:6] for a in old['local']]
            assert row['active']==old['active']
            reference=base['folds'][k]['events'][ix]
            for kind,score in row['totals'].items():
                assert score==reference['metrics'][kind][row['mode']]
            calls+=len(row['votes'])
        traces.append(sha(json.dumps(log,sort_keys=True).encode()))
    return dict(folds=len(FOLDS),versions=len(ORDER)*len(FOLDS),sites=calls,calibration_packet_bytes=24*calls,
                pilot_searches=len(FOLDS),subsequent_searches=0,digests=traces,
                pins={f:sha((D/f).read_bytes())for f in ('cheap.py','choose.py','decisions.json')})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
