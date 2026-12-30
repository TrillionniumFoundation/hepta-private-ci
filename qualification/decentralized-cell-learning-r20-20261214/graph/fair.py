"""Symmetric wait calibration with an isolated outer dispatch layer."""
import csv,hashlib,json,sys
import circuit as c
import extension as e
from circuit import X,y,np,d,SEEDS,HERE,N

CASES=('serial_shared','parallel_shared','parallel_own','serial_double','parallel_double')
BASE=('a_bias','a_double','matched_bias','wsp_bias','avg_bias')


def actions(a,z,bias,case):
    first='double' if case.endswith('double') else bias['a']
    second=bias['avg'] if case.endswith('own') else first
    return e.labels(a,first),e.labels(z,second)


def forecast(rows,groups):
    a=np.full((len(rows),27),np.nan)
    b=np.full_like(a,np.nan)
    gain={k:np.full(len(rows),np.nan) for k in CASES}
    for j in range(3):
        loc=np.flatnonzero(groups[rows]==j)
        hold=rows[loc]
        tr=c.separate(rows,hold)
        u,v=c.crossfit(tr,groups,False,[])[:2]
        bias=dict(a=e.calibrate_wait(u,tr),avg=e.calibrate_wait((u+v)/2,tr))
        m=c.fit(tr,(u,v))
        x=X[hold]
        a[loc]=c.predict(m,x,'a')
        b[loc]=c.predict(m,x,'b')
        serial=c.predict(m,x,'serial',a[loc])
        parallel=(a[loc]+b[loc])/2
        for case in CASES:
            z=serial if case.startswith('serial') else parallel
            p,q=actions(a[loc],z,bias,case)
            gain[case][loc]=e.value(q,y[hold])-e.value(p,y[hold])
    assert all(np.isfinite(x).all() for x in (a,b,*gain.values()))
    cells,_=c.state(X[rows],a)
    count=np.bincount(cells,minlength=20)
    tables={k:dict(net=(np.bincount(cells,weights=u,minlength=20)+64*u.mean())/(count+64))
            for k,u in gain.items()}
    return a,b,tables


def run():
    prior=json.loads((HERE/'extension.json').read_text())
    bias_by={(int(row['fold']),int(row['seed'])):{k:float(row[k]) for k in ('a','avg','matched','wsp')}
                for row in csv.DictReader((HERE/'bias.csv').open())}
    names=[case+'_'+route for case in CASES for route in ('gate','positive','cost05')]
    decisions={k:np.full((len(SEEDS),N),-1) for k in list(BASE)+names}
    calls={k:np.full((len(SEEDS),N),-1) for k in decisions}
    for f,parts,held in d.splits(True):
        tr=np.sort(np.concatenate(parts))
        x=X[held]
        for i,seed in enumerate(SEEDS):
            bias=bias_by[f,seed]
            ids=np.unique(d.owner[tr])
            np.random.default_rng(65537*f+seed).shuffle(ids)
            group=np.full(N,-1)
            for j,q in enumerate(np.array_split(ids,3)):group[np.isin(d.owner,q)]=j
            assert group[held].max()==-1
            u,v,tables=forecast(tr,group)
            assert bias['a']==e.calibrate_wait(u,tr) and bias['avg']==e.calibrate_wait((u+v)/2,tr)
            model=c.fit(tr,(u,v),True)
            a=c.predict(model,x,'a')
            keep=np.arange(len(x))<159*(len(x)+len(x)//3)-211*len(x)
            for key in BASE:
                k,rule=key.split('_')
                z=c.predict(model,x,k,a,keep)
                choices=e.labels(z,'double' if rule=='double' else bias[k])
                decisions[key][i,held]=choices
                calls[key][i,held]=int(k=='avg')
            for case in CASES:
                second='serial' if case.startswith('serial') else 'avg'
                for mode in ('gate','positive','cost05'):
                    key=case+'_'+mode
                    ix=c.choose(x,a,tables[case],mode,seed)
                    z=a.copy()
                    z[ix]=c.predict(model,x[ix],second,a[ix])
                    first,next_action=actions(a,z,bias,case)
                    first[ix]=next_action[ix]
                    decisions[key][i,held]=first
                    calls[key][i,held]=0
                    calls[key][i,held[ix]]=1
        print(f,flush=True,file=sys.stderr)
    assert min(x.min() for x in (*decisions.values(),*calls.values()))==0
    scores={k:e.stats(t,calls[k]) for k,t in decisions.items()}
    metrics={}
    for k,z in scores.items():
        v=z.mean(0)
        metrics[k]=dict(mean=e.measure(v),by_seed=[e.measure(q) for q in z],
                        by_source=[e.measure(v[d.source==j]) for j in range(4)])
        if k in BASE:assert prior['metrics'][k]==metrics[k]
    interactions={case:c.intervals(scores,case,BASE) for case in names}
    digest=hashlib.sha256()
    for k in decisions:
        digest.update(decisions[k].astype('u1').tobytes())
        digest.update(calls[k].astype('u1').tobytes())
    record=dict(metrics=metrics,comparisons=interactions,decision_sha256=digest.hexdigest(),
                fair_sha256=hashlib.sha256((HERE/'fair.md').read_bytes()).hexdigest())
    return json.dumps(record,indent=2,sort_keys=True)+'\n'


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    result=run()
    path=HERE/'fair.json'
    if '--write' in sys.argv:path.write_text(result)
    else:assert path.read_text()==result
    print('verified symmetric wait calibration')
