"""Offline invariants, independent tree enumeration and causality replay with synthetic data."""
from pathlib import Path
import hashlib
import json
from itertools import product
import numpy as np
import joint
import mix
import safe
from revisions import CAP,COST,ACTIONS,allocate,calibrate,run
from study import FILMS,PAIRS,fit_media,schedule,policy_fit,summarize,edit,words

HERE=Path(__file__).resolve().parent


def report(name):
    return json.loads((HERE/(name+'.json')).read_text())


def arrays(n,rng):
    return dict(ref=np.array(['a b','a','b a','a c']*(n//4)),
        text=np.array([['a','a b','a b'],['','a b','a'],['a','b a','c'],['','a','b']]*(n//4)),
        media=rng.random((n,3,68)),target=rng.random((n,68)),
        feat=rng.random((n,3,10)),context=rng.normal(size=(n,64)))


def slow_pair(a,b,u,v):
    """Reference Bellman tree. Integrate the two independent middle branches before the root."""
    actions=[(x,y) for x,y in product(range(8),repeat=2) if COST[x]+COST[y]<=CAP]
    result=0.
    for i,p in enumerate(u[1]):
        for j,q in enumerate(u[1]):
            left=a+u[0][i]
            right=b+u[0][j]
            stage=[]
            for short,long in ((right,left),(left,right)):
                value=0.
                for k,w in enumerate(v[1]):
                    value+=w*max(short[0,s]+long[1,t]+v[0][k,t] for s,t in actions)
                stage.append(value)
            result+=p*q*max(stage)
    return result


def synthetic():
    assert edit(words("it isn't a text"),words("it isn't"))==2
    assert len(ACTIONS)==42 and len(np.unique(ACTIONS,axis=0))==42
    assert np.array_equal(COST,[sum(c for j,c in enumerate((16,48,4)) if m>>j&1) for m in range(8)])
    rng=np.random.default_rng(236)
    a,b=arrays(20,rng),arrays(12,rng)
    fit=fit_media(a)
    policy=policy_fit(a,fit)
    rules=calibrate(a,fit)
    models={k:joint.fit(a,k) for k in (False,True)}
    for model in models.values():
        for e,p in (model.shocks2,model.shocks3):
            np.testing.assert_allclose(np.tensordot(p,e,axes=1),0,atol=1e-12)
        g=rng.normal(size=(4,2,8))
        for i,j in PAIRS:
            x=joint.initial_value(g[i],g[j],model)
            y=slow_pair(g[i],g[j],model.shocks2,model.shocks3)
            np.testing.assert_allclose(x,y,rtol=1e-13,atol=1e-13)
    # The policy below receives no references or targets, no unpurchased observations.
    for rule in ('hepta','blind','pre','no_final','wrong','last_entropy','option_pre','option_post','tail_post'):
        sparse={k:np.full_like(b[k],np.nan) for k in ('feat','media')}
        sparse['context']=b['context']
        bought=np.zeros((12,3),bool)

        def read(ids,t):
            assert not bought[ids,t:].any() and bought[ids,:t].all()
            for k in ('feat','media'):
                sparse[k][ids,t]=b[k][ids,t]
            bought[ids,t]=True

        read(np.arange(12),0)
        if rule in joint.RULES:
            model=models[rule!='blind']
            expect=joint.route(b,model,rule)
            result=joint.route(sparse,model,rule,read)
        else:
            level=schedule(b,policy,rule)
            expect=(level,allocate(b,level,rules)[1])
            level=schedule(sparse,policy,rule,read)
            result=(level,allocate(sparse,level,rules)[1])
        assert all(np.array_equal(x,y) for x,y in zip(expect,result,strict=True))
        assert np.array_equal(bought,np.arange(3)<=result[0][:,None])
    results=joint.assess(a,b)
    assert all(v['metrics'][0]>=results['oracle']['metrics'][0] for v in results.values())
    assert run(a,b,'option_post')['unlimited']['metrics']==summarize(a,b)['scores']['option_post']


def safety():
    assert hashlib.sha256((HERE/'SAFE_PROTOCOL.zh-CN.md').read_bytes()).hexdigest()==safe.PROTOCOL
    for n in (9,21,39,100):
        for denom in (10,40):
            z=np.arange(n+1)
            misses=sum(z[i]>safe.cutoff(np.delete(z,i),denom) for i in range(n+1))
            assert misses*denom<=n+1
    rng=np.random.default_rng(962)
    for magnitude in (1.,.03):
        x,y=rng.random((2,100,68))
        z=x+magnitude*(rng.random(x.shape)-x)
        d=safe.distance(x,z)
        assert (np.abs(safe.distance(x,y)-safe.distance(z,y))<=d+1e-12).all()
        np.testing.assert_allclose(safe.distance(z,x),d)
    q=rng.uniform(-1,1,(120,2,8))
    d=rng.random(q.shape)/10
    for threshold in (0.,.67,2.,np.inf):
        proposals=safe.gate(q,d,threshold,.05)
        for out,pred,lim in zip(proposals,q,d,strict=True):
            feasible=[]
            for x,y in product(range(8),repeat=2):
                if COST[x]+COST[y]>CAP:
                    continue
                changes=[(i,m) for i,m in enumerate((x,y)) if m!=safe.BASE[i]]
                if all(0<lim[i,m]<=.05 and pred[i,m]>threshold for i,m in changes):
                    feasible.append((sum((pred[i,m]-threshold)*lim[i,m] for i,m in changes),x,y))
            assert tuple(out)==max(feasible,key=lambda u:u[0])[1:]
    g=rng.normal(size=(16,2,8))
    brute=[max(block[i,0,m]+block[j,1,k] for i,j in product(range(4),repeat=2)
               for m,k in ACTIONS if i!=j) for block in g.reshape(4,4,2,8)]
    np.testing.assert_allclose(mix.oracle_values(g),brute)
    a,b=arrays(44,rng),arrays(20,rng)
    trial=safe.run(a,b)
    assert trial['quantiles']['group90'] is None
    assert trial['mix']['group90']==trial['mix']['baseline']


def check_live(payments,scores,n):
    for key,rec in payments.items():
        assert rec['agreement'] and rec['asr_calls']==[n,n//2,n//4]
        assert rec['input_seconds']==11*n//4
        r=scores[key]
        assert rec['metrics']==r['metrics'] and rec['revision_cost']==r['sum_cost']
        assert rec['max_cost']==r['max_cost']<=CAP
        assert abs(rec['metrics'][2]-rec['word_counts'][0]/rec['word_counts'][1])<1e-8
        assert round(rec['metrics'][-1]*n)==rec['word_counts'][2]
        assert sum(rec['asr_seconds'])<=rec['service_seconds']+.00001
        assert len(bytes.fromhex(rec['hash']))==hashlib.sha256().digest_size


def check_actions(r,n):
    assert len(r['metrics'])==10
    assert sum(r['counts'])==n//2
    assert int(COST@r['counts'])==r['sum_cost']<=r['max_cost']*n//4
    assert r['max_cost']<=CAP


def aggregates():
    study=report('study')
    for film in FILMS:
        first=study[film]
        n=first['n']
        original=report('corpus')[film]
        assert n==original['used'] and original['asr_calls']==3*n
        assert first['decoded_vocabulary']>16 and first['minmax_hypothesis_words'][0]==0
        rev=report('revisions')[film]
        for key,options in rev.items():
            assert options['unlimited']['metrics']==first['scores'][key]
            for name,z in options.items():
                if name!='unlimited':
                    check_actions(z,n)
                    assert z['metrics'][0]>=options['oracle']['metrics'][0]
        check_live(report('live')[film],{k:v['conditioned'] for k,v in rev.items()},n)
        j=report('joint')[film]
        assert j['min_context_gap']>3.5
        scores=j['scores']
        for key,z in scores.items():
            check_actions(z,n)
            assert z['metrics'][0]>=scores['oracle']['metrics'][0]
            assert sum(z['paired'][w] for w in ('hepta_win','hepta_loss','tie'))==n//4
        assert scores['hepta']['metrics'][1:5]==scores['no_final']['metrics'][1:5]
        check_live(report('joint_live')[film],scores,n)
        mx=report('mix')[film]
        batches,weights=mix.quartets(n)
        assert len(batches)==mx['quartets'] and abs(weights.sum()-1)<1e-12
        assert mx['scores']['fixed']['metrics']==scores['fixed']['metrics']
        for r in mx['scores'].values():
            assert r['mean_cost']<=CAP and r['metrics'][0]>=mx['oracle_risk']
        gate=report('safe')[film]
        assert gate['quantiles']['group90'] is None and gate['quantiles']['row90']>1
        assert gate['fit_rows']+gate['calibration_rows']+1==64-n
        for tag,summary in (('fixed',scores),('mix',mx['scores'])):
            w=gate[tag]
            assert w['baseline']['metrics']==summary['last_entropy']['metrics']
            assert w['group90']==w['baseline']==w['row90']
            for rec in w.values():
                assert rec['mean_cost']<=CAP and rec['metrics'][1:5]==w['baseline']['metrics'][1:5]
                assert abs(rec['metrics'][0]-w['baseline']['metrics'][0])<=rec['max_distance']+1e-8
            assert w['distance']['max_distance']<=safe.LIMIT


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    synthetic()
    safety()
    aggregates()
    print('open / synthetic tree, restricted observations, quotas, paid ASR, safe gates and aggregate checks passed')
