"""Blind proposal, coupled fault diagnostics, and closed-loop score on frozen action trees."""
from bench import (np, g, digest, HERE, BASE, TOL, peak, roots, prompts, hidden, reference_six,
                   landing, activation, rebuild, generators, tables, meta, WORLD_SEED,
                   flux, deepcopy, sha256, gzip, json, DRAFT)
from inverse import quotient, lift, Profile, guarded, gradient
from scipy.linalg import expm
assert digest(HERE/'CHALLENGE.md')=='ac8b40fcd18c0b67ddda1a2b2f4157a7991558c5c4f2f316eebbc71e33b9c77c'


def canonical(model):
    return g.codec.canonical(model)


def pack(model):
    return gzip.compress(canonical(model),mtime=0)


def side_check(model):
    killed=generators(model)[0].copy()
    killed[31:]=0
    _,counts,_,_=flux.poisson(killed,.75)
    return float(counts[15,1])


def check_minus(theta):
    from inverse import renewal
    killed=renewal(theta,-1)
    killed[31:]=0
    return float(expm(.75*killed)[15,32])


def reconstruction(damaged,theta):
    """Does not read any target coordinate or the true environment."""
    protected={k:v for k,v in damaged.items() if k!='core'}
    current=quotient(damaged['core']['raw'])
    # Compare parameter functions and derived artifacts separately.
    ref=rebuild(damaged,theta)
    t=peak(tables(ref)-tables(damaged))
    q=peak(generators(ref)-generators(damaged))
    mismatch=peak(theta-current)
    # Physical metadata must be consistent in its own units, including aliases.
    own=g.context.load_independent(damaged['core']['raw'],31)
    metadata=max(abs(v-damaged['core']['physical'][k]) for k,v in own.physical.items())
    if not np.isfinite([t,q,mismatch,metadata]).all():
        raise ValueError('nonfinite derived data')
    if max(t,q,mismatch,metadata)<TOL:
        return damaged,dict(status='no_change',table=t,generator=q,quotient=mismatch,
                            metadata=float(metadata))
    cooked=pack(ref)
    loaded=g.codec.decode(cooked)
    assert canonical(protected)==canonical({k:v for k,v in loaded.items() if k!='core'})
    assert canonical(loaded)==canonical(ref)
    return loaded,dict(status='functional_copy',table=t,generator=q,quotient=mismatch,
                       metadata=float(metadata),copy_digest=sha256(cooked).hexdigest())


def prepare():
    cases=prompts()
    design=roots(cases,BASE['network'])
    six=reference_six(BASE)
    path=Profile(six)
    cut,_=path.select()
    pair,_=design.select(path)
    direct=path.landing(cut,landing(BASE,cut))
    h=hidden(BASE,cases,pair)
    h_only=path.solve(lambda x:design.predict(x)[pair],h)
    grad,info=gradient(np.r_[six,landing(BASE,cut)],cut,DRAFT)
    alias=path.at(.068)
    aliased=rebuild(BASE,alias)
    draft=rebuild(BASE,DRAFT)
    base=quotient(BASE['core']['raw'])
    active=base.copy()
    active[:3]=DRAFT[:3]
    moved=base.copy()
    moved[1]-=.003
    blind=rebuild(BASE,moved)
    scale=rebuild(BASE,base,BASE['core']['physical']['boundary']*1.025)
    stale=deepcopy(BASE)
    stale['core']['tables']=deepcopy(draft['core']['tables'])
    raw=deepcopy(BASE)
    raw['core']['raw']=draft['core']['raw'][:]
    faults={'clean':BASE,'scale':scale,'active':rebuild(BASE,active),
            'profile_alias':aliased,'mixed':draft,'stale_tables':stale,'raw_only':raw}
    launched=dict(faults)
    repairs={}
    for name,m in faults.items():
        before=pack(m)
        theta,status=guarded(six,design,lambda ix:landing(BASE,ix),
                            lambda ix:hidden(BASE,cases,ix))
        assert theta is not None and status['status']=='consistent'
        fixed,rec=reconstruction(m,theta)
        assert peak(tables(fixed)-tables(BASE))<TOL
        assert pack(m)==before
        assert (fixed is m)==(name in ('clean','scale'))
        repairs[name]=dict(**rec,unchanged_input=True,post_error=peak(tables(fixed)-tables(BASE)),
                           input_digest=sha256(before).hexdigest())
    assert len({r['copy_digest'] for r in repairs.values() if 'copy_digest' in r})==1
    for name,theta in [('seven',direct),('six_and_hidden',h_only),('gradient',grad),
                       ('wrong_7th_unguarded',alias),('blind_active',moved)]:
        model,_=reconstruction(draft,theta)
        launched[name]=model
    trials={}
    configurations=[
        ('target',BASE,BASE,BASE,BASE),
        ('wrong_landing',BASE,aliased,BASE,BASE),
        ('wrong_hidden',BASE,BASE,aliased,BASE),
        ('coherent_profile_shift',aliased,aliased,aliased,aliased),
        ('blind_activation',blind,BASE,BASE,BASE),
        ('coherent_active_shift',blind,blind,blind,blind)]
    for label,first_ref,land_ref,act_ref,side_ref in configurations:
        y=reference_six(first_ref)
        which=[]
        def read_hidden(ix):
            which.append(ix)
            return hidden(act_ref,cases,ix)
        theta,status=guarded(y,design,lambda ix:landing(land_ref,ix),read_hidden)
        assert len(which)==1
        status['selected']=which[0]
        if theta is not None:
            error=peak(tables(rebuild(draft,theta))-tables(BASE))
            extra=abs(check_minus(theta)-side_check(side_ref))
            status.update(table_error=error,minus_error=extra,ninth_consistent=extra<TOL)
        trials[label]=status
    trials['only_six']=guarded(six,design,None,None)[1]
    trials['missing_hidden']=guarded(six,design,lambda ix:landing(BASE,ix),None)[1]
    assert trials['target']['ninth_consistent']
    assert trials['wrong_landing']['status']==trials['wrong_hidden']['status']=='inconsistent'
    for name in ('coherent_profile_shift','coherent_active_shift'):
        assert trials[name]['ninth_consistent'] and trials[name]['table_error']>TOL
    return launched,dict(diagnostics=repairs,reference_tests=trials,gradient_evaluations=info['nfev'],
                         scale_raw_max=peak(np.array(scale['core']['raw'])-BASE['core']['raw']),
                         gradient_table=peak(tables(launched['gradient'])-tables(BASE)),
                         direct_table=peak(tables(launched['seven'])-tables(BASE)))


def freeze(p,actors):
    motions={}
    for name,actor in actors.items():
        plan={}
        def walk(s):
            sig=g.context.canonical(s)
            if sig in plan:
                return
            q=actor.predict(p,s)['q']
            assert np.isfinite(q).all()
            winner=int(np.argmax(np.where(g.CTX.legal(p,s),q,-np.inf)))
            plan[sig]=winner
            if winner not in g.TERMINAL:
                for nxt in g.children(p,s,winner):
                    walk(nxt)
        walk(g.CTX.initial(p))
        motions[name]=plan
    return motions


def trajectory_metrics(worlds,plans,actors):
    out={}
    for name,actor in actors.items():
        changed=0
        nodes=0
        hi=np.zeros(5)
        if name=='clean':
            continue
        for world,plan in zip(worlds,plans,strict=True):
            for key,original in plan['clean'].items():
                s=json.loads(key)
                other=actor.predict(world,s)
                expected=g.BASE.predict(world,s)
                q=other['q']
                chosen=int(np.argmax(np.where(g.CTX.legal(world,s),q,-np.inf)))
                changed+=int(chosen!=original)
                nodes+=1
                diffs=[peak(np.asarray(other[k])-expected[k]) for k in ('mass','bank','q','logit')]
                diffs.append(peak(activation(actor,world,s)-activation(g.BASE,world,s)))
                hi=np.maximum(hi,diffs)
        out[name]=dict(nodes=nodes,action_changes=changed,
                       max_abs=dict(zip(('mass','bank','q','logit','hidden'),hi.tolist())))
    return out


def score(p,plan):
    first={}
    selected={}
    keys={}
    for name,v in plan.items():
        key=first.setdefault(g.context.canonical(v),name)
        keys[name]=key
        selected[key]=v
    old=g.LABELS
    g.LABELS=tuple(selected)
    try:
        result,_=g.score((p,selected,None))
    finally:
        g.LABELS=old
    return {(law,name):result[law,keys[name]] for name in plan for law in g.ex.LAWS}


def run(smoke=False):
    launched,report=prepare()
    actors={k:g.CTX.deploy['NumpyPolicy'](g.codec.decode(pack(v))) for k,v in launched.items()}
    assert all('nominal_raw' not in a.artifact for a in actors.values())
    n=4 if smoke else 256
    worlds=g.worlds.sample(WORLD_SEED,n,'fp-inversion')
    signatures={g.context.canonical({k:p[k] for k in g.worlds.DOMAIN}) for p in worlds}
    assert len(signatures)==n
    plans=[freeze(p,actors) for p in worlds]
    frozen=sha256(canonical([worlds,plans])).hexdigest()
    report['baseline_states']=trajectory_metrics(worlds,plans,actors)
    g.eval_init()
    scored=[score(p,plan) for p,plan in zip(worlds,plans,strict=True)]
    stats={}
    for name in actors:
        changes=sum(p[name]!=p['clean'] for p in plans)
        stats[name]=dict(changed_plans=changes)
        for law in g.ex.LAWS:
            data=g.worlds.pool([row[law,name] for row in scored],g.ex.ETA)
            metrics={k:float(data[k]) for k in ('mean','pooled_CVaR95','calls','J')}
            if name!='clean':
                metrics['delta_J']=metrics['J']-stats['clean'][law]['J']
            stats[name][law]=metrics
    for name in ('raw_only','seven','six_and_hidden','gradient','scale'):
        assert stats[name]['changed_plans']==0
    assert sha256(canonical([worlds,plans])).hexdigest()==frozen
    original=g.codec.decode(g.E6)
    del original['nominal_raw']
    assert canonical(BASE)==canonical(original)
    return dict(**meta('replay.py','CHALLENGE.md'),**report,metrics=stats,
                seed=WORLD_SEED,worlds=n,plan_digest=frozen,smoke=smoke,adopted=False)


if __name__=='__main__':
    import sys
    print(json.dumps(run('--smoke' in sys.argv),indent=2,sort_keys=True,allow_nan=False))
