"""Post-primary dense study. A fixed front end, four arbitrary real readout rows."""
from fixtures import *
from dense_solver import *
from evaluation import evaluate,distribution
from witness import crossing
from run_trial import save

BITS=[16,24,36,40]
SEEDS=[511972701,194371355,30019373,11438801]
FILES=['dense.py','DENSE.md','dense_solver.py','full_rank.py','seal.json',
       'evaluation.py','base.py','fixtures.py','witness.py','run_trial.py']


def manifest():return dict(files={p:digest(p)for p in FILES},seeds=SEEDS,bits=BITS)


def plan_margin(cfg,panel,uncertainty):
    a=actor(cfg)
    u,w,r,p=uncertainty
    width=np.array([0.,w,r+w+1.e-13,p+w+1.e-13,.5*u,.5*u])
    checked=[];margins=[]
    def iterate(world,s):
        legal=CTX.legal(world,s)
        pred=a.predict(world,s)
        x=np.r_[CTX.public_features(world,s),pred['mass'],pred['bank']]
        net=a.network
        h=np.tanh(net['w1']@x+net['b1'])
        err=width*float(1+sum(abs(h)))*(1+1.e-12)+2.e-12
        scores=np.where(legal,pred['q'],-np.inf)
        i=int(np.argmax(scores))
        m=scores[i]-err[i]-max(t+err[j]for j,t in enumerate(scores)if i!=j)
        margins.append(float(m))
        if i in (0,4,5):return
        due=CTX.due_request(world,s,i)
        options=[None] if due is None else [
            dict(observation_tick=due,failure=True),
            dict(observation_tick=due,observation=0),
            dict(observation_tick=due,observation=1)]
        for c in options:iterate(world,CTX.successor(world,s,i,c))
    for world in panel:
        start=len(margins)
        iterate(world,CTX.initial(world))
        checked.append(min(margins[start:])>1.e-12)
    return dict(states=len(margins),guard=all(checked),worlds=sum(checked),
              min_slack=min(margins),uncertain=sum(m<=1.e-12 for m in margins))


def audited_truth(net,H,obs):
    # Evaluation only. Verify the exact dyadic linear observation contract
    # on actual input and parameter words, including sums in the two masks.
    _,_,v,d=arrays(net)
    a=dyadic(np.column_stack((v,d)))
    rows=[a[3],a[0],a[0]+a[1],a[0]+a[2]]
    assert max(max(abs(t))for t in rows)<4*D
    for k,h in enumerate(H):
        y,r=data(obs.y[k],obs.bits,k)
        misses=abs(dyadic(h)@rows[k]-D*dyadic(y))>D*dyadic(r)
        assert np.count_nonzero(misses)<=1


def aliases(cfg,plans,x,panel):
    # The same damaged archive can be explained by two synthetic references,
    # one with the original input order, one with two drive lines swapped.
    other=crossing(cfg)
    A,B=[design(c['network'],x)for c in (cfg,other)]
    choices=[]
    for row,X,Y in zip(effective(cfg['network']),A,B,strict=True):
        M=np.column_stack([X,-Y])
        t=np.r_[row,row]
        t-=np.linalg.pinv(M)@(M@t)
        assert np.max(abs(M@t))<1.e-10
        choices.append(t)
    params=np.asarray(choices)
    models={}
    for k,(old,coef) in enumerate(zip((cfg,other),np.split(params,2,axis=1),strict=True)):
        assert np.max(abs(coef))<4
        models[str(k)]=reload_cfg(dict(old,network=project(old['network'],coef)))
    first,second=(measure(c,plans)for c in models.values())
    assert np.array_equal(np.rint(first*65536),np.rint(second*65536))
    scores=evaluate(dict(healthy=models['0'],twin=models['1']),panel)
    return dict(signal=float(np.max(abs(first-second))),equal16=True,
        candidates=[sha256(canonical(m['network'])).hexdigest()for m in models.values()],
        metrics=scores)


def add_draws(healthy,index):
    net=healthy['network']
    w,b,v,d=arrays(net)
    change=np.random.default_rng(SEEDS[2]+index).normal(0.,.04,(4,49))
    assert np.count_nonzero(change)==196
    changed=mapping(w,b,v+change[:,:48],d+change[:,48])
    return reload_cfg(dict(healthy,network=changed))


def run_one(index,plans,panel):
    trial=cohort(index)
    healthy=trial['healthy']
    null=reload_cfg(trial['variants']['null_both'][0])
    current=add_draws(healthy,index)
    x=inputs(current,plans)
    raw=measure(healthy,plans,x)
    H=design(current['network'],x)
    certificates=[certificate(normal(group))for group in H]
    proposals={'healthy':healthy,'dense':current,'null':null}
    levels={}
    for bits in BITS:
        obs=noisy(x,raw,SEEDS[1]+index,bits)
        design_view=design(current['network'],obs.x)
        diagnosed=fit(design_view,obs)
        assert diagnosed is not None
        fitted,least,bound,survive,omit=diagnosed
        a=reload_cfg(dict(current,network=project(current['network'],fitted)))
        b=reload_cfg(dict(current,network=project(current['network'],least)))
        assert project(null['network'],fitted)==a['network']
        margin=plan_margin(a,panel,bound)
        proposals['trim'+str(bits)]=a
        proposals['ols'+str(bits)]=b
        proposals['guard'+str(bits)]=a if margin['guard']else current
        proposals['null_guard'+str(bits)]=a if margin['guard']else null
        audited_truth(healthy['network'],design_view,obs)
        errs=np.max(abs(fitted-effective(healthy['network'])),axis=1)
        assert np.all(errs<=bound)
        levels[str(bits)]=dict(certificate=margin,plausible=survive,excluded=omit,
             max_row_error=errs.tolist(),radius=bound.tolist(),
             ordinary_error=float(np.max(abs(least-effective(healthy['network'])))))
        if bits==max(BITS):
            wrong=design(crossing(current)['network'],obs.x)
            levels[str(bits)]['wrong_bridge_rejected']=fit(wrong,obs) is None
    scores=evaluate(proposals,panel)
    for bits in BITS:
        z=levels[str(bits)]
        if z['certificate']['guard']:
            assert scores['trim'+str(bits)]['plans']==0
            assert abs(scores['trim'+str(bits)]['J']-scores['healthy']['J'])<1.e-12
    witness=aliases(healthy,plans,x,panel)if index==0 else None
    return dict(source=trial['checksum'],levels=levels,scores=scores,
           ranks=[c['sha']for c in certificates]),certificates,witness


def summarize(rows):
    out={}
    for bits in BITS:
        items=[r['levels'][str(bits)]for r in rows.values()]
        out[str(bits)]=dict(passed=sum(i['certificate']['guard']for i in items),
           worlds=sum(i['certificate']['worlds']for i in items),
           states=sum(i['certificate']['states']for i in items),
           uncertain=sum(i['certificate']['uncertain']for i in items),
           actual=max(max(i['max_row_error'])for i in items),
           radius=max(max(i['radius'])for i in items),
           max_plausible=max(max(i['plausible'])for i in items))
    scores={}
    for tag in next(iter(rows.values()))['scores']:
        trials=[r['scores'][tag]for r in rows.values()]
        scores[tag]={k:float(np.mean([t[k]for t in trials]))for k in trials[0]if k!='plans'}
        scores[tag]['plans']=sum(t['plans']for t in trials)
    return dict(levels=out,scores=scores)


def main():
    if sys.argv[1:]==['seal']:
        save('dense_seal.json',manifest());return
    assert sys.argv[1:]==['run']
    assert (HERE/'dense_seal.json').read_bytes()==canonical(manifest())+b'\n'
    plans=probes(SEEDS[0],52)
    panel=worlds.sample(SEEDS[3],96,'dense-holdout')
    rows={};certs={};witness=None
    for j,name in enumerate(NAMES):
        rows[name],proof,example=run_one(j,plans,panel)
        for result in proof:certs[result['sha']]=result
        if example:witness=example
        print(name,[v['certificate']['worlds']for v in rows[name]['levels'].values()],flush=True)
    save('dense.json',dict(cases=rows,proofs=certs,witness=witness,summary=summarize(rows)))


if __name__=='__main__':main()
