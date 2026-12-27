"""Public E6 proposal generation. Scorers are imported only after plan binding."""
from contingent import (HERE,ROOT,Game,M,R,scaled,np,singleton,sys,F,check,Counter)
from task import (baseline,deterministic,retime,tag,serial,worlds,orbit)
from native import matrices,solve,certify,RADIUS
from robust import plan_lp,compare
from time import process_time_ns as stamp

sys.path.insert(0,str(ROOT/'e6_dominance'))
import scene

ARMS=('e6','retime','old01','act','strong','single','fixed','box','shared05','split05','direct','bp')
DEV=123151
SEED=2012168753
N=512
UNIT=10**13


def panels(dev):
    base=worlds.sample(DEV if dev else SEED,24 if dev else N,'contingent')
    index=lambda rows:{tag({k:p[k] for k in worlds.DOMAIN}) for p in rows}
    assert len(index(base))==len(base)
    if not dev:
        for other,n in [(DEV,96),(scene.TEST,2048),(64903751821,2048),(2012168273,1024)]:
            assert not index(base)&index(worlds.sample(other,n,'check-separation'))
    return {k:[next(orbit(p,s)) for p in base] for k,s in (('iid',False),('stress',True))}


def to_units(q,up=False):
    return int(-((-q*UNIT)//1) if up else (q*UNIT)//1)


def compile_tree(p,tree,method):
    """Same implementation as native.compile_one with timing split out."""
    system=matrices(p,tree,'all')
    if system is None:
        return False,dict(reason='linear screen'),None
    ids,A,b=system
    tic=stamp()
    try:
        x,meta=solve(A,b,method)
    except (RuntimeError,np.linalg.LinAlgError):
        return False,dict(reason='solver failure'),stamp()-tic
    elapsed=stamp()-tic
    d=np.zeros(196)
    d[ids]=x
    norm=np.linalg.norm(d)
    if not np.isfinite(norm):
        return False,dict(reason='nonfinite'),elapsed
    cap=float(RADIUS)*(1-2**-33)
    if norm>cap:
        d*=cap/norm
    ok,receipt=certify(p,tree,d.reshape(4,49))
    return ok,dict(**meta,**receipt),elapsed


def compile_all(p,original,batch,method):
    entries=[]
    times=[]
    for w,tree in batch:
        if tree==original:
            continue
        t=stamp()
        ok,receipt,solver_ns=compile_tree(p,tree,method)
        times.append([stamp()-t,solver_ns])
        entries.append(dict(weight=str(w),tree=tag(serial(singleton(tree))),ok=ok,**receipt))
    passed=all(e['ok'] for e in entries)
    return (batch if passed else singleton(original)),passed,entries,times


def old_policy(p,b):
    nodes=scene.first(p)
    assert scene.target(nodes,())==b
    old,_=scene.plan(nodes,scene.integrate(p,nodes,scene.OWN),Counter())
    return scene.target(nodes,old['tv01'])


def prior_audit(game,batch):
    d,a=scaled(game.extract(batch))
    return game.certify(a,d,game.nom)[0],game.certify(a,d,game.box)[0]


def worker(job):
    i,p=job
    start=stamp()
    e6,_,act=baseline(p)
    b=retime(p,e6)
    assert len(e6)==len(b)
    for x,y in zip(e6,b,strict=True):
        assert x.q==y.q and [u[1] for u in x.path]==[v[1] for v in y.path] and x.fee>=y.fee
    strong=retime(p,act)
    _,single=plan_lp(p,strong,Counter())
    plans=dict(e6=singleton(e6),retime=singleton(b),old01=singleton(old_policy(p,e6)),
               act=deterministic(act),strong=deterministic(strong),
               single=deterministic(strong) if single is None else single[0])
    game=Game(p,b)
    orig=game if e6==b else Game(p,e6)
    stats=Counter()
    for name in ('act','old01'):
        fixed,box=prior_audit(orig,plans[name])
        stats[name+'_nominal_fail']=int(fixed<0)
        stats[name+'_interval_fail']=int(box<0)
        assert name!='act' or fixed>=0
    stats.update(dict(leaves=game.L,variables=game.K,words=len(game.words),
                      word_knots=len(game.words)*game.T))
    timing=dict(prior_ns=stamp()-start)
    proofs={}
    witness={}
    lower={}
    for name,channel in (('fixed',game.nom),('box',game.box)):
        tic=stamp()
        a,v,u,info=game.solve(channel)
        plans[name]=game.mixture(a,M)
        timing[name+'_ns']=stamp()-tic
        lower[name]=to_units(v)
        proofs[name]=dict(masses=a,lower=str(v),upper=str(u),**info)
        stats[name+'_lp_failure']=int(info.get('failure',False))
        stats[name+'_accepted']=int(v>0)
        stats[name+'_mixed']=int(len(plans[name])>1)
        stats[name+'_with_later_stop']=int(any(a[2:]))
        stats[name+'_nested']=int(any(game.offset(a,h)>0 and sum(a[j:j+2])>0
                                       for h,j in game.index.items()))
        if u is not None:
            stats[name+'_upper']=to_units(u,True)
            stats[name+'_gap']=to_units(u-v,True)
            assert u>=v
        else:
            stats[name+'_missing']=1
        if v>0:
            m,call,threshold,_=compare(p,singleton(b),plans[name])
            stats[name+'_loses_mean']=int(m<0)
            stats[name+'_loses_stoploss']=int(threshold<0)
            assert call>=0
        if name=='fixed':
            inside,case=game.certify(a,M,game.box)
            stats['fixed_box_fail']=int(inside<0)
            stats['fixed_box_pass_positive']=int(inside>0)
            s,z=game.tv(a,M)
            assert z<=s<=v
            stats['shared_stricter_than_fixed']=int(s<v)
            stats['split_stricter_than_shared']=int(z<s)
            stats['shared_only']=int(s>=0 and z<0 and v>0)
            for arm,bound in (('shared05',s),('split05',z)):
                ok=v>0 and bound>=0
                stats[arm+'_accepted']=int(ok)
                plans[arm]=plans['fixed'] if ok else plans['retime']
                lower[arm]=to_units(bound) if ok else 0
            proofs[name].update(inside=str(inside),shared=str(s),split=str(z))
            if inside<0:
                witness['damaged']=dict(gap=str(inside),**case)
            if stats['shared_only']:
                witness['split']=dict(shared=str(s),split=str(z))
        else:
            if len(plans[name])>1:
                _,modal=max(plans[name],key=lambda x:x[0])
                d,masses=scaled(game.extract(singleton(modal)))
                risk,case=game.certify(masses,d,game.box)
                stats['modal_fails']=int(risk<0)
                if risk<0:
                    witness['modal']=dict(gap=str(risk),**case)
            if stats['box_loses_stoploss']:
                witness['strict']=dict(stoploss=str(threshold),mean=str(m))
    entries={}
    for method in ('direct','bp'):
        plans[method],ok,entries[method],timing[method]=compile_all(p,e6,plans['box'],method)
        stats[method+'_fallback']=int(not ok)
        stats[method+'_copied_box_change']=int(ok and stats['box_accepted'])
        lower[method]=lower['box'] if ok else 0
    assert set(plans)==set(ARMS)
    stats['methods_disagree']=int(plans['direct']!=plans['bp'])
    stats['box_diff_fixed']=int(plans['box']!=plans['fixed'])
    for key,policy in plans.items():
        stats[key+'_changed']=int(policy!=plans['e6'])
        for w,t in policy:
            assert w>0
            check(p,t)
    return dict(index=i,stats=stats,proofs=proofs,plans=plans,lower=lower,entries=entries,
                timing=timing,witness=witness)
