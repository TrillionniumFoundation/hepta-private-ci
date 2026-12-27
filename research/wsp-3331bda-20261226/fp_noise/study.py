"""Policies chosen on public histories only. Score after freezing all complete trees."""
from ranges import (np, json, HERE, digest, sha256, PINS, S, LEVELS, COUNTS, COUNT_SEED, WORLD_SEED,
                    CUT, Profile, direct_observe, quantized, frequency_cells, contains, box,
                    gradient, physical_witness)
from check import compiled, Bound
from bench import BASE, DRAFT, g, meta as ancestor, rebuild, quotient, tables, peak
import sys

N=128
SOURCE=('ranges.py','check.py','bounds.cpp','PROTOCOL.md','study.py')


def meta(*more):
    m=ancestor()
    return dict(e6=m['e6'],pinned=PINS,original=m['pinned'],versions=m['versions'],
                source={k:digest(HERE/k) for k in (*SOURCE,*more)})


def population(n):
    worlds=g.worlds.sample(WORLD_SEED,n,'fp-reference-cert')
    ids={g.context.canonical({k:p[k] for k in g.worlds.DOMAIN}) for p in worlds}
    assert len(ids)==n
    return worlds


def actor(t):
    m=rebuild(BASE,t)
    loaded=g.codec.decode(gzip_bytes(m))
    assert 'nominal_raw' not in loaded
    assert loaded['network']==BASE['network']
    return g.CTX.deploy['NumpyPolicy'](loaded)


def gzip_bytes(m):
    import gzip
    return gzip.compress(g.codec.canonical(m),mtime=0)


def action(p,s,model):
    scores=model.predict(p,s)['q']
    legal=g.CTX.legal(p,s)
    assert np.isfinite(scores).all()
    return int(np.argmax(np.where(legal,scores,-np.inf)))


def plan(p,a):
    actions={}
    def descend(s):
        key=g.context.canonical(s)
        if key in actions:
            return
        choice=action(p,s,a)
        actions[key]=choice
        if choice not in g.TERMINAL:
            for nxt in g.children(p,s,choice):
                descend(nxt)
    descend(g.CTX.initial(p))
    return actions


def certify(policy,p,tree):
    # Check every branch, including zero probability failures. Stop at first unresolved node.
    good_root=0
    for idx,(key,value) in enumerate(tree.items()):
        s=json.loads(key)
        if idx==0:
            assert s==g.CTX.initial(p)
        selected=policy.choose(p,s)
        if selected!=value:
            return good_root,0
        good_root=1
    return 1,1


def hash_plans(worlds,trees):
    h=sha256()
    for p,t in zip(worlds,trees,strict=True):
        h.update(g.codec.canonical([p,t]))
    return h.hexdigest()


def cells(y):
    for b in LEVELS:
        yield 'b'+str(b),quantized(y,b),None
    for exponent,counts,cell in frequency_cells(y):
        yield 'n'+str(exponent),cell,counts


def solve(mid):
    path=Profile(mid[:6])
    return path.landing(CUT,mid[6])


def freeze(lib,worlds,trials,truth,records):
    target=direct_observe(truth)
    policy=Bound(lib,np.column_stack([truth,truth]),g.BASE,g.CTX)
    bad=actor(DRAFT)
    assert physical_witness(truth)
    for p,t in zip(worlds,trials,strict=True):
        t['base']=plan(p,g.BASE)
        assert certify(policy,p,t['base'])==(1,1)
        t['fault']=plan(p,bad)
    for label,c,counts in cells(target):
        outer=box(c)
        point=solve(c.mean(1))
        fit,info=gradient(c.mean(1),CUT,DRAFT)
        assert contains(c,direct_observe(point)) and contains(c,direct_observe(fit))
        assert physical_witness(point) and physical_witness(fit)
        a=actor(point)
        b=actor(fit)
        enclosing=Bound(lib,outer,a,g.CTX)
        lo,hi=enclosing.tables[:,:,:,0]/S,enclosing.tables[:,:,:,1]/S
        for model in (a,b):
            ref=tables(model.artifact)
            assert (lo<=ref+1e-12).all() and (hi>=ref-1e-12).all()
        success=contains(c,target)
        if success:
            assert (truth>=outer[:,0]).all() and (truth<=outer[:,1]).all()
            assert (lo<=tables(BASE)+1e-12).all() and (hi>=tables(BASE)-1e-12).all()
        row=dict(covered=success,counts=counts,table_width=float((hi-lo).max()),
                 direct_error=peak(tables(a.artifact)-tables(BASE)),
                 gradient_error=peak(tables(b.artifact)-tables(BASE)),
                 between=peak(tables(a.artifact)-tables(b.artifact)),gradient_nfev=info['nfev'])
        statuses=[]
        for p,t in zip(worlds,trials,strict=True):
            t[label+'_direct']=plan(p,a)
            t[label+'_gradient']=plan(p,b)
            root,full=certify(enclosing,p,t[label+'_direct'])
            statuses.append((root,full))
            t[label+'_gated']=t[label+'_direct'] if full else t['fault']
        status=np.array(statuses,dtype=bool)
        root_miss=[]
        full_miss=[]
        for t in trials:
            orig=t['base']
            direct=t[label+'_direct']
            root_miss.append(orig[next(iter(orig))]!=direct[next(iter(direct))])
            full_miss.append(orig!=direct)
        bad_root=int((status[:,0]&root_miss).sum())
        bad_full=int((status[:,1]&full_miss).sum())
        if success:
            assert bad_root==0 and bad_full==0
        row.update(root_accept=int(status[:,0].sum()),full_accept=int(status[:,1].sum()),
                   root_wrong=int(sum(root_miss)),full_wrong=int(sum(full_miss)),
                   bad_root=bad_root,bad_accept=bad_full,checks=enclosing.checks,
                   accepted_bits=hex(sum(1<<i for i,flag in enumerate(status[:,1]) if flag)),
                   root_bits=hex(sum(1<<i for i,flag in enumerate(status[:,0]) if flag)))
        records[label]=row
        print(label,row['root_accept'],row['full_accept'],row['full_wrong'],file=sys.stderr,flush=True)
    return policy.checks


def score(p,plans):
    representative={}
    values={}
    key={}
    for name,m in plans.items():
        rep=representative.setdefault(g.context.canonical(m),name)
        values[rep]=m
        key[name]=rep
    labels=g.LABELS
    g.LABELS=tuple(values)
    try:
        scores,_=g.score((p,values,None))
    finally:
        g.LABELS=labels
    return {(law,name):scores[law,rep] for name,rep in key.items() for law in g.ex.LAWS}


def report(trials,scores):
    # Alias identical entire policies only after checking every world.
    lookup={}
    summary={}
    alias={}
    for k in trials[0]:
        plan_id=sha256(g.codec.canonical([t[k] for t in trials])).hexdigest()
        tag=lookup.setdefault(plan_id,k)
        alias[k]=tag
        if k!=tag:
            assert all(t[k]==t[tag] for t in trials)
            continue
        row=dict(changed=sum(t[k]!=t['base'] for t in trials),plan=plan_id)
        for law in g.ex.LAWS:
            m=g.worlds.pool([s[law,k] for s in scores],g.ex.ETA)
            row[law]={key:float(m[key]) for key in ('J','mean','calls','pooled_CVaR95')}
        summary[k]=row
    return alias,summary


def run(smoke=False):
    worlds=population(3 if smoke else N)
    trees=[{} for _ in worlds]
    truth=quotient(BASE['core']['raw'])
    records={}
    with compiled() as lib:
        count=freeze(lib,worlds,trees,truth,records)
    frozen=hash_plans(worlds,trees)
    g.eval_init()
    scores=[score(p,t) for p,t in zip(worlds,trees,strict=True)]
    assert frozen==hash_plans(worlds,trees)
    alias,stats=report(trees,scores)
    return dict(**meta(),worlds=len(worlds),world_seed=WORLD_SEED,count_seed=COUNT_SEED,
                checked_clean=count,cells=records,plan_digest=frozen,aliases=alias,metrics=stats,
                smoke=smoke,adopted=False)


if __name__=='__main__':
    print(json.dumps(run('--smoke' in sys.argv),sort_keys=True,indent=2,allow_nan=False))
