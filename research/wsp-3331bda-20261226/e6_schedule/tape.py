"""Remove a request only when every potential reply tape is protected."""
from task import (F,BASE,HERE,DEV,np,Counter,digest,tag,serial,singleton,deterministic,
                  check,baseline,retime,alternatives,worlds,context,codec,MODEL,orbit,
                  sys,json,itertools,FAIL,NONE,E6,PINS)
from native import compile_one
from hard import hard
from schedule_scoring import worldscores,aggregate

N=1024
SEED=7492016331
SCALE=10**12
FILES=('TAPE.md','tape.py','hard.py','audit.py','task.py','native.py','schedule_scoring.py')


def exposures(p,tree):
    out=[]
    for row in tree:
        events={i:e for i,(_,e) in enumerate(row.path,1) if e!=NONE}
        if not p['failure_probability'] and FAIL in events.values():
            continue
        reads=sum(a==2 for a,e in row.path)
        assert row.q in (0,1)
        out.append((row,events,reads))
    assert out
    return out


def inequality(a,b):
    old,_,n=a
    new,_,m=b
    if old.q!=new.q or old.n<new.n or old.fee<new.fee or n<m:
        return None
    return old.fee-new.fee+F(old.n-new.n,100)


def pairwise(previous,trial):
    least=None
    for i in previous:
        for j in trial:
            if any(i[1][k]!=j[1][k] for k in i[1].keys()&j[1].keys()):
                continue
            z=inequality(i,j)
            if z is None:
                return None
            least=z if least is None else min(least,z)
    assert least is not None
    return least


def one(rows,events):
    y,=[r for r in rows if all(events[i]==v for i,v in r[1].items())]
    return y


def enumerate_tapes(p,original,replacement):
    pairs=[exposures(p,t) for t in (original,replacement)]
    times=sorted(set(k for batch in pairs for row in batch for k in row[1]))
    keys=(FAIL,0,1) if p['failure_probability'] else (0,1)
    values=[]
    for seq in itertools.product(keys,repeat=len(times)):
        events=dict(zip(times,seq,strict=True))
        a,b=[one(batch,events) for batch in pairs]
        assert a[0].q==b[0].q and b[0].fee<=a[0].fee
        assert b[0].n<=a[0].n and b[2]<=a[2]
        values.append(a[0].fee-b[0].fee+F(a[0].n-b[0].n,100))
    return min(values),len(values)


def candidate(p,old):
    if all(not r.path for r in old):
        return old,F(0),0
    before=exposures(p,old)
    best=F(0)
    target=old
    tried=0
    for item in alternatives(p):
        v=pairwise(before,exposures(p,item))
        tried+=1
        if v is not None and v>=F(1,1<<32) and v>best:
            best=v
            target=item
    return target,best,tried


def compile_pair(p):
    parent,_,act=baseline(p)
    strong=retime(p,act)
    reference=deterministic(strong)
    selected=[]
    c=Counter()
    quality=F(0)
    c['random_reference']=int(len(reference)>1)
    c['zero_failure']=int(p['failure_probability']==0)
    c['strong_changed']=int(parent!=strong)
    for weight,t in reference:
        z,gain,k=candidate(p,t)
        selected.append((weight,z))
        check(p,z)
        minimum,count=enumerate_tapes(p,t,z)
        assert minimum==gain
        c['tested']+=k
        c['tapes']+=count
        quality+=gain*weight
    if quality:
        c['changed']=1
        c['deterministic_gain']=int(len(reference)==1)
        c['all_replies']=int(p['failure_probability']>0)
        c['lower']=int(quality*SCALE//1)
        c['reduced_reads']=int(any(max(y[2] for y in exposures(p,q))<
                                   min(x[2] for x in exposures(p,t))
                                   for (_,q),(_,t) in zip(selected,reference,strict=True)))
    plans=dict(e6=singleton(parent),strong=reference,rule=tuple(selected))
    notes={}
    for method in ('direct','hard'):
        reports=[]
        passed=True
        for w,t in dict.fromkeys(selected):
            if t==parent:
                continue
            c[method+'_targets']+=1
            if method=='direct':
                delta,r=compile_one(p,t,method)
            else:
                delta,r=hard(p,t)
            passed&=delta is not None
            c[method+'_passed']+=int(delta is not None)
            reports.append(r)
        notes[method]=reports
        if not passed:
            c[method+'_fallback']+=1
        plans[method]=tuple(selected) if passed else singleton(parent)
    return plans,c,notes


def collect(panel):
    counts=Counter()
    items=[]
    hashes=[]
    example=None
    for i,p in enumerate(panel):
        plans,c,receipts=compile_pair(p)
        items.append(plans)
        counts.update(c)
        hashes.append(tag([p,{k:serial(v) for k,v in plans.items()},dict(c),receipts]))
        if example is None and c['changed']:
            example=dict(index=i,response_tables=c['tapes'],bound=c['lower']/SCALE,
                         reference=serial(plans['strong']),proposal=serial(plans['rule']),receipts=receipts)
    n=len(items)
    lower={k:(None if counts[k+'_fallback'] else counts['lower']/(SCALE*n))
           for k in ('rule','direct','hard')}
    return items,dict(counts=dict(counts),first=example,seal=tag(hashes),bound=lower)


def metrics(panel,law,items,bt):
    tables=[worldscores(p,law,t) for p,t in zip(panel,items,strict=True)]
    estimates={k:aggregate([row[k] for row in tables],bt) for k in items[0]}
    old,vals,base=estimates['strong']
    summary={}
    for k,(meters,data,draws) in estimates.items():
        shift={j:v-old[j] for j,v in meters.items()}
        if k=='rule':
            assert np.max(abs(data[:,2]-vals[:,2]))<1e-11
            assert np.max(data[:,1]-vals[:,1])<1e-11
            assert np.max(data[:,3:]-vals[:,3:])<1e-11
            assert shift['CVaR95']<=1e-11 and shift['J']>=-1e-11
        summary[k]=dict(metrics=meters,delta=shift,paired95=np.quantile(draws-base,[.025,.975]).tolist())
    return summary


def run():
    pins={f:digest(HERE/f) for f in FILES}
    assert pins==json.loads((HERE/'tape_frozen.json').read_bytes())
    # Remove the failure mode on a paired copy. Check previous cohorts by all
    # non-failure descriptors, not just by the unique public identifier.
    def identity(p):
        return tag({k:p[k] for k in worlds.DOMAIN if k!='failure_probability'})
    raw=worlds.sample(SEED,N,'tape-public')
    previous={identity(p) for s,n in ((64903751821,2048),(DEV,512),(86540219,24))
              for p in worlds.sample(s,n,'older')}
    assert len(set(map(identity,raw))-previous)==N
    data={'natural':raw,'no_failure':[dict(p,failure_probability=0.) for p in raw]}
    runs={}
    reports={}
    for key,panel in data.items():
        runs[key],reports[key]=collect(panel)
        print(key,reports[key]['counts'],file=sys.stderr,flush=True)
    seal=tag([pins,reports])
    print('sealed',seal,file=sys.stderr,flush=True)
    from experiment import E6 as archive,OWN
    independent=context.load_independent(codec.decode(archive)['nominal_raw'],31)
    bt=np.random.default_rng(SEED+1).multinomial(N,np.full(N,1/N),size=1024)/N
    for key,panel in data.items():
        for name,law in [('learned',OWN),('independent',independent)]:
            reports[key][name]=metrics(panel,law,runs[key],bt)
    return dict(pins=pins,e6=E6,parents=PINS,n=N,seed=SEED,seal=seal,panels=reports,
                common=sum(not p['failure_probability'] for p in raw))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
