"""Repeat using the same two numerical starts, plus a fresh sealed-target batch."""
from hidden import np, LOW, HIGH, TOL, HOLD, SEED, SIZE, feasible, secants, select, quasi, nonlinear
from scipy.optimize import root
from scipy.special import expit,logit

NEUTRAL=np.array([80.,.5,.5,1.,0.,0.,.09])
INDEPENDENT=91523607


def hybrid(design,start,taps,y):
    # z=1 corresponds to the supplied start. MINPACK handles numerical differencing.
    span=HIGH-LOW
    offset=logit((start-LOW)/span)
    def physical(z):
        return LOW+span*expit(z-1+offset)
    def residual(z):
        return design.predict(physical(z)).ravel()[taps]-y
    fit=root(residual,np.ones(7),method='hybr',
             options={'xtol':1e-10,'maxfev':128,'eps':1e-10,'factor':1.})
    return physical(fit.x),int(fit.nfev)


def selection(design,taps,y,candidates):
    best=np.inf
    result=None
    for x in candidates:
        if not feasible(x):
            continue
        e=design.predict(x).ravel()[taps]-y
        if e@e<best:
            best=e@e
            result=x
    return result


def compare(design,draft,oracle,independent):
    M=secants(design,draft)
    taps,_=select(M)
    y=np.array([oracle(int(j)) for j in taps])
    secant,func=[],[]
    bn=fn=0
    for initial in (draft,NEUTRAL):
        if initial is draft:
            A=M
        else:
            A=secants(design,initial)
            bn+=14
        x,report=quasi(design,initial,taps,y,A[taps])
        bn+=report['calls']
        secant.append(x)
        x,n=hybrid(design,initial,taps,y)
        fn+=n
        func.append(x)
    estimates={'broyden2':(selection(design,taps,y,secant),bn),
               'hybrid2':(selection(design,taps,y,func),fn)}
    if independent:
        x,report=nonlinear(design,draft,taps,y)
        estimates['gradient2']=(x,report['calls'])
    check=oracle(HOLD)
    rows={}
    for key,(x,n) in estimates.items():
        gap=None
        if x is not None:
            pred=design.predict(x).ravel()
            gap=float(max(np.max(abs(pred[taps]-y)),abs(pred[HOLD]-check)))
        rows[key]=dict(gap=gap,calls=n,accepted=gap is not None and gap<TOL)
    return rows,estimates,taps


def run():
    from bench import (DRAFT,BASE,roots,prompts,hidden,quotient,rebuild,table_error,meta,HERE,
                       json,digest,g,sha256,stats)
    assert digest(HERE/'MATCHED.md')=='e0bb2f84204b27ea7059495760a6814f822eef4a0c2a5b2246373a9c161bfdba'
    assert digest(HERE/'hidden.json')=='7a2618537dee02db1d0df08617a0beef260b9134c69ca494110a44bc3cf3e40e'
    old=json.loads((HERE/'hidden.json').read_bytes())
    cases=prompts()
    design=roots(cases,BASE['network'])
    def generate(rng):
        b,sd,gain,drift,l,h,r,w=rng.uniform([.94,.45,-.42,-.1,-.2,-.2,.5,.075],
                                            [1.06,.7,.42,.1,.2,.2,1.75,.115])
        k=256*(sd/b)**2
        return rebuild(BASE,[k,.5+8*drift/(b*k),.5+8*(gain+drift)/(b*k),r,l,h,w],b)
    def trial(target,draft,independent):
        probes=[]
        def oracle(index):
            assert index not in probes
            probes.append(index)
            return hidden(target,cases,divmod(index,48))
        result,solutions,taps=compare(design,draft,oracle,independent)
        assert len(probes)==8 and probes[-1]==HOLD
        for key,(x,_) in solutions.items():
            err=table_error(x,target) if x is not None else None
            result[key].update(table=err,restored=err is not None and err<TOL)
        return result,taps.tolist()
    rng=np.random.default_rng(SEED)
    batch=[BASE]+[generate(rng) for _ in range(16)]
    sets={'small':[],'far':[],'fresh_far':[]}
    for target in batch:
        truth=quotient(target['core']['raw'])
        while True:
            small=truth+SIZE*rng.uniform(-.02,.02,7)
            if feasible(small):
                break
        for label,draft in [('small',small),('far',DRAFT)]:
            row,taps=trial(target,draft,False)
            if not sets[label]:
                assert taps==old['metrics'][label]['real']['taps']
            sets[label].append(row)
    fresh=np.random.default_rng(INDEPENDENT)
    for _ in range(12):
        result,_=trial(generate(fresh),DRAFT,True)
        sets['fresh_far'].append(result)
    records={}
    for name,group in sets.items():
        val=group if name=='fresh_far' else group[1:]
        result={}
        for k in val[0]:
            items=[q[k] for q in val]
            ok=[r['table'] for r in items if r['table'] is not None]
            result[k]=dict(calls=stats([r['calls'] for r in items]),n=len(items),
                           feasible=len(ok),table=stats(ok) if ok else None,
                           accepted=sum(r['accepted'] for r in items),
                           false_accept=sum(r['accepted'] and not r['restored'] for r in items),
                           false_reject=sum(r['restored'] and not r['accepted'] for r in items),
                           restored=sum(r['restored'] for r in items))
        records[name]=dict(synthetic=result,real=group[0] if name!='fresh_far' else None)
    return dict(**meta('MATCHED.md','hidden.py','hidden.json','matched.py'),fresh_seed=INDEPENDENT,
                rows_digest=sha256(g.codec.canonical(sets)).hexdigest(),metrics=records)


if __name__=='__main__':
    import json
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
