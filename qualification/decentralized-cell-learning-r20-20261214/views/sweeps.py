"""Strict utterance-level isolation and cross-view updates without A'B messages."""
from evaluate import *
from scipy.linalg import cho_factor,cho_solve
from solve import reg,invmul,selector

STEPS=(1,2,4,5,8)
assert sha((HERE/'sweeps.md').read_bytes())=='1a90b023a3f8e0799046033f757d6011786473a5d4e8a3f78511a6b7092c7c5a'

def endpoints(tau):
    end=[]
    for key,v in sorted(meta['archives'].items()):
        for sim in json.loads((tau/v['path']).read_bytes())['simulations']:
            g=expected(sim['messages'])
            assert len(g)>1 and g[-1] is None and all(q is not None for q in g[:-1])
            end.extend([True]+[False]*(len(g)-2))
    assert len(end)==N and sum(end)==2624
    return np.maximum.accumulate(np.where(end,ALL,-1))

def isolate(corpus,starts,tr,te):
    # All test user events in a scored prefix are themselves scored current turns.
    remove=np.zeros(N,bool)
    for i in (0,2):
        v=corpus.masks[i][0]
        match=np.isin(v,v[te])
        latest=np.maximum.accumulate(np.where(match,ALL,-1))
        remove|=latest>=starts
    subset=tr[~remove[tr]]
    visible=np.unique(np.concatenate([np.arange(starts[i],i+1)for i in subset]))
    for i in (0,2):
        v=corpus.masks[i][0]
        assert not np.intersect1d(v[visible],v[te]).size
    return subset

def fit(shards,x,z):
    """Only local sparse products with the other current readout, no cross Gram."""
    def collect(name):
        g=[];c=[]
        for row in shards:
            h=row[name]
            g.append((h.T@h).toarray());c.append(h.T@row[2])
        return cho_factor(reg(sum(g)),check_finite=False),sum(c)
    h,c=collect(0);g,e=collect(1)
    v=np.zeros_like(e)
    bi=invmul(reg(sum((q[1].T@q[1]).toarray()for q in shards)),e)
    assert np.max(abs(cho_solve(g,e)-bi))<1e-8
    for step in range(1,max(STEPS)+1):
        rhs=c if step==1 else c-sum(a.T@(b@v)for a,b,y in shards)
        u=cho_solve(h,rhs,check_finite=False)
        v=cho_solve(g,e-sum(b.T@(a@u)for a,b,y in shards),check_finite=False)
        if step in STEPS:
            yield step,u,v,x@u+z@v

def fold(tr,te,f,B):
    scores={k:np.zeros((len(te),27))for k in ['wsp','language','central']+['s'+str(i)for i in STEPS]}
    gaps={s:0. for s in STEPS}
    for bit in (0,1):
        train=tr[d.X[tr,47]==bit]
        ii=np.flatnonzero(d.X[te,47]==bit)
        test=te[ii]
        groups=[train[d.source[train]==j]for j in range(4)if j!=f//5]
        assert min(map(len,groups))>0
        ids=d.choose(sum(selector(j)for j in groups),256)
        shards=[(csr_matrix(d.feat(d.X[j],ids)),csr_matrix(B[j]),d.Y[j])for j in groups]
        x=d.feat(d.X[test],ids);z=B[test]
        a=d.feat(d.X[train],ids);b=B[train];y=d.Y[train]
        center=np.column_stack((a,b))
        w=invmul(reg(center.T@center),center.T@y)
        scores['central'][ii]=np.column_stack((x,z))@w
        l=np.column_stack((np.ones(len(train)),b))
        scores['language'][ii]=np.column_stack((np.ones(len(test)),z))@invmul(reg(l.T@l),l.T@y)
        for step,u,v,s in fit(shards,x,z):
            if step==1:scores['wsp'][ii]=x@u
            diff=np.vstack((u,v))-w
            gaps[step]+=float(np.square(center@diff).sum()+4*np.square(diff).sum())
            scores['s'+str(step)][ii]=s
    assert np.max(abs(d.scores(d.rebuild(tr),te)-scores['wsp']))<1e-8
    assert np.all(np.diff(list(gaps.values()))<1e-7)
    return scores,gaps

def messages():
    p,q,m=318,1024,27
    # Across three sites and two branches. Excludes costs common to both variants.
    common=2*3*8
    return dict(dense=common*p*q,steps={
            str(k):dict(uplink=common*((k-1)*p+k*q)*m,
                        downlink=common*(k*p+(k-1)*q)*m,
                        total=common*(2*k-1)*(p+q)*m)for k in STEPS})

def run_strict(tau):
    names=['sweeps.py','sweeps.md','prefix.py','design.md','evaluate.py','solve.py']
    pins={k:sha((HERE/k).read_bytes()) for k in names}
    starts=endpoints(tau)
    corpus=Corpus(tau);sizes=[];gaps=[];scores={};rows=[]
    tested=np.zeros(N,int)
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        values,gap=fold(tr,te,f,corpus.B)
        gaps.append(list(gap.values()));sizes.append(len(tr));tested[te]+=1
        for k,s in values.items():
            scores.setdefault(k,np.full((N,27),np.nan))[te]=s
            rows.append(dict(fold=f,method=k,train=len(tr),**metrics(scores[k].argmax(1),te)))
        print(f,len(tr),'prefix rows',flush=True)
    assert np.all(tested==1) and all(np.isfinite(s).all()for s in scores.values())
    pred={k:s.argmax(1)for k,s in scores.items()}
    summary={}
    for k,p in pred.items():
        region={'all':ALL,**{s:np.flatnonzero(DOMAIN==j)for j,s in enumerate(DOMAINS)}}
        summary[k]=dict(metrics={s:metrics(p,r)for s,r in region.items()},
                        vs_wsp=bootstrap(pred['wsp'],p,ALL),
                        vs_central=bootstrap(pred['central'],p,ALL),
                        changed=int((p!=pred['central']).sum()),
                        max_abs_score=round(float(np.max(abs(scores[k]-scores['central']))),8))
    record=dict(pins=pins,audit=corpus.audit,train=sizes,messages=messages(),summaries=summary,
                penalty_gap={str(step):round(float(w),6)for step,w in zip(STEPS,np.sum(gaps,axis=0))})
    assert pins=={k:sha((HERE/k).read_bytes())for k in names}
    return {'sweeps.json':(json.dumps(record,sort_keys=True,indent=2)+'\n').encode(),
            'sweeps.csv':encode(rows)}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('--tau',required=True,type=Path)
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    for name,b in run_strict(a.tau).items():
        if a.write:(HERE/name).write_bytes(b)
        assert (HERE/name).read_bytes()==b,name
        print(name,sha(b))
