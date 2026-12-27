"""Choose a weight file before the first observation. There is no online routing."""
from task import (BASE,F,tag,serial,singleton,deterministic,baseline,retime,
                  check,emissions,Counter,worlds,np)
from native import compile_one,reload_actor,obstruction
from robust import plan_lp,compare,eligible
import random

UNIT=10**12
ARMS=('e6','positive','act','strong','ref_native','pure_rule','single','new_rule','direct',
      'gradient','bp','Q','B','bias','mode_unsafe')
CORES=('direct','gradient','bp')
BLOCKS=('Q','B','bias')


def rounded(x,lower=True):
    return int(x*UNIT//1 if lower else -((-x*UNIT)//1))


def choose_member(batch,bit):
    """Sample once using independent unbiased bits, without rounding the probabilities."""
    assert batch and all(w>0 for w,_ in batch) and sum(w for w,_ in batch)==1
    if len(batch)==1:
        return batch[0][1]
    code=0
    base=1
    while True:
        digit=bit()
        if type(digit)!=int or digit not in (0,1):
            raise ValueError('invalid random bit')
        base*=2
        code=2*code+digit
        lower=F(0)
        for w,entry in batch:
            upper=lower+w
            if base*lower<=code and code+1<=base*upper:
                return entry
            lower=upper


def targets(p):
    e6,positive,act=baseline(p)
    primary=retime(p,act)
    for tree in {e6,positive,act}:
        check(p,tree)
    return e6,positive,act,primary


def mixture(tree):
    batch=deterministic(tree)
    for j,r in enumerate(tree):
        assert sum(w*t[j].q for w,t in batch)==r.q
    return batch


def compile_batch(p,e6,batch,method,mode,cache,stats,details):
    members=[]
    passed=True
    intrinsic=False
    for probability,tree in batch:
        key=method,mode,tree
        if tree==e6:
            members.append((probability,None))
            continue
        if key not in cache:
            d,record=compile_one(p,tree,method,mode)
            cache[key]=(d,record)
            details.append(dict(method=method,mode=mode,tree=tag(serial(singleton(tree))),**record))
            label=method+'_'+mode
            stats[label+'_attempts']+=1
            if d is not None:
                stats[label+'_passed']+=1
                stats[label+'_words']+=record['words']
                stats[label+'_nodes']+=record['nodes']
                assert record['restored']
            else:
                stats[label+'_rejected_'+record['reason']]+=1
            if 'calls' in record:
                stats[label+'_evaluations']+=record['calls']
        d,report=cache[key]
        passed&=d is not None
        intrinsic|=obstruction(p,tree,mode)
        members.append((probability,d))
    if intrinsic:
        assert not passed
        stats[mode+'_obstruction']+=1
    return tuple(members) if passed else None


def search(p):
    e6,positive,act,strong=targets(p)
    summary={}
    stats=Counter()
    exact={}
    parent=singleton(e6)
    previous=singleton(strong)
    old=mixture(strong)
    first=compare(p,parent,singleton(act))
    second=compare(p,singleton(act),previous)
    assert min(first)>=0 and min(second)>=0
    pure,mix=plan_lp(p,strong,stats,exact)
    bound=exact.get('upper')
    opt=mix[1][-1] if mix else F(0)
    if bound is not None:
        assert bound>=opt
        stats['upper_units']=rounded(bound,False)
        stats['gap_units']=rounded(bound-opt,False)
    else:
        stats['upper_missing']=1
    refs=dict(e6=parent,positive=singleton(positive),act=singleton(act),strong=previous)
    arms=dict(**refs,pure_rule=pure[0] if pure else old,new_rule=mix[0] if mix else old)
    stats['retime']=int(act!=strong)
    stats['act_changed']=int(act!=e6)
    stats['act_rng']=int(len(old)>1)
    stats['strong_changed']=int(strong!=e6)
    stats['pure_found']=int(bool(pure))
    stats['mixed_found']=int(bool(mix))
    stats['pure_lower_units']=rounded(pure[1][-1]) if pure else 0
    stats['lower_units']=rounded(opt)
    stats['demonstrated_rng']=int(bool(mix) and exact.get('deterministic')==0)
    if mix:
        batch=mix[0]
        stats['support_'+str(len(batch))]=1
        stats['calls_guaranteed_drop']=int(mix[1][1]>0)
        stats['new_dates']=int(any(emissions(t)-emissions(strong) for _,t in batch))
        modal=max(batch,key=lambda z:z[0])[1]
        arms['mode_unsafe']=singleton(modal)
        negative=compare(p,previous,arms['mode_unsafe'])
        stats['modal_violation']=int(min(negative)<0)
        stats['modal_excess_violation']=int(negative[2]<0)
        stats['modal_call_violation']=int(negative[1]<0)
        summary.update(quality=list(map(str,mix[1])),modal_minima=list(map(str,negative)))
    else:
        arms['mode_unsafe']=old
    cache={}
    details=[]
    originals=((F(1),None),)
    payloads={}
    def compile_for(key,batch,method,mode='all'):
        payload=compile_batch(p,e6,batch,method,mode,cache,stats,details)
        if payload is not None:
            arms[key]=batch
            payloads[key]=payload
        return payload is not None
    def retain(key):
        arms[key]=parent
        payloads[key]=originals
    # Every optimizer sees the same union of targets, including both backups.
    jobs=[old]+[entry[0] for entry in (pure,mix) if entry]
    for method in CORES:
        for proposal in jobs:
            compile_batch(p,e6,proposal,method,'all',cache,stats,details)
    for method in CORES[1:]:
        assert stats[method+'_all_attempts']==stats['direct_all_attempts']
    for (label,mode,t),(d,record) in cache.items():
        if label!='direct' or mode!='all':
            continue
        for alternative in CORES[1:]:
            other,proof=cache[alternative,mode,t]
            stats[alternative+'_target_disagreement']+=int((d is None)!=(other is None))
            if d is not None and other is not None:
                record['distance_'+alternative]=float(np.linalg.norm(d-other))
    if not compile_for('ref_native',old,'direct'):
        stats['ref_fail']+=1
        retain('ref_native')
    if pure and compile_for('single',pure[0],'direct'):
        stats['single_new']+=1
    elif len(old)==1 and compile_for('single',old,'direct'):
        stats['single_previous']+=1
    else:
        stats['single_parent']+=1
        retain('single')
    for method in CORES:
        rank=0
        if mix and compile_for(method,mix[0],method):
            rank=1
            gain=opt
        elif pure and compile_for(method,pure[0],method):
            rank=2
            gain=pure[1][-1]
        elif compile_for(method,old,method):
            rank=3
            gain=F(0)
        else:
            rank=4
            gain=None
            retain(method)
        stats[method+'_rank_'+str(rank)]+=1
        if gain is not None:
            stats[method+'_lower_units']=rounded(gain)
        if rank<=3:
            if rank<=2:
                actual=compare(p,previous,arms[method])
                assert actual[-1]==gain and min(actual)>=0
            else:
                assert arms[method]==old
        else:
            stats[method+'_baseline_fallback']+=int(strong!=e6)
        if len(arms[method])>1:
            stats[method+'_randomized']+=1
    for mode in BLOCKS:
        # Component ablation only for the new proposal. The fallback here is
        # the prior *decoder*, isolated from any encoder implementation issues.
        if mix and compile_for(mode,mix[0],'direct',mode):
            stats[mode+'_advanced']+=1
        else:
            arms[mode]=old
    stats['different_methods']=int(arms['direct']!=arms['gradient'])
    stats['different_bp']=int(arms['direct']!=arms['bp'])
    assert set(arms)==set(ARMS) and len(arms['single'])==1
    summary.update(dual=exact.get('multipliers'),upper=str(bound),
                   deterministic=str(exact.get('deterministic',0)))
    return arms,payloads,stats,summary,details


def ahead(p,bit=None,method='direct'):
    """Runtime API. Call once with public schedule; run returned actor unchanged."""
    if method not in ('direct','gradient','single','ref_native'):
        raise ValueError('unknown native method')
    _,payloads,_,_,_=search(p)
    if bit is None:
        source=random.SystemRandom()
        bit=lambda:source.getrandbits(1)
    d=choose_member(payloads[method],bit)
    if d is None:
        return BASE
    return reload_actor(d)[0]


def worker(job):
    j,p=job
    actions,payloads,stats,diagnostic,records=search(p)
    public={k:p[k] for k in worlds.DOMAIN}
    hashes=[tag(serial(actions[k])) for k in ARMS]
    proof=None
    if stats['cases']:
        weights=[]
        if stats['mixed_found']:
            candidates=eligible(p,actions['strong'][0][1])
            weights=[(candidates.index(t),str(w)) for w,t in actions['new_rule']]
        proof=[diagnostic['dual'],weights]
    given=[None if d is None else d.tolist() for w,d in payloads['direct']] if stats['mixed_found'] else None
    seal=tag([public,hashes,records,diagnostic,dict(stats),proof,given])
    return dict(index=j,plans=actions,stats=stats,seal=seal,details=records,
                proof=proof,delta=given,diagnostic=diagnostic if stats['mixed_found'] else None)
