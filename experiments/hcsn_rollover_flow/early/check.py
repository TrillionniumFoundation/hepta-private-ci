"""Offline replay of aggregate identities, streaming causality and policy optimality."""
import argparse
import csv
from pathlib import Path
import numpy as np
from adaptive.fit import features
from flow.kernel import lag,flow
from joint.inference import holm
from .model import HERE,ENCODERS,RECURRENT,GAIN,T,Stream,stop,prefix,margins
from .policy import choose,locate,GRID,PLANS


def records(path):
    with path.open()as f:
        return list(csv.DictReader(f))


def same(x,y):
    np.testing.assert_allclose(x,y,atol=2.e-9,rtol=0.)


def verify_stream():
    rng=np.random.default_rng(904)
    x=rng.normal(size=(32,T,12))
    for mode in ENCODERS:
        layers=[rng.normal(0,.02,(25,24)),rng.normal(0,.02,(49,24))] if mode in RECURRENT else []
        state=Stream(mode,layers,len(x))
        bank=[]
        for t in range(1,T+1):
            z=x[:,:t]
            for w in layers:
                z=flow(lag(z)@w,mode,GAIN)[0]
            if mode=='quadratic'and t==1:
                i,j=np.triu_indices(12)
                ref=np.column_stack((z[:,0],z[:,0,i]*z[:,0,j],np.zeros((len(z),len(i)))))
            else:
                ref=features(z,mode)[:,:-1]
            same(state.step(x[:,t-1]),ref)
            bank.append((rng.normal(0,.1,(ref.shape[1]+1,6)),))
        pred=prefix(x,mode,layers,bank)
        for t in range(1,T):
            alt=x.copy()
            alt[:,t:]=rng.uniform(-3,3,size=alt[:,t:].shape)
            same(prefix(alt,mode,layers,bank)[:,:t],pred[:,:t])
        thresh=rng.uniform(0.,.4,len(x))
        for h in (1,4,8):
            scores,steps,accept=stop(x,mode,layers,bank,thresh,h)
            valid=margins(pred[:,:h])>=thresh[:,None]
            idx=np.where(valid.any(1),valid.argmax(1),h-1)
            same(scores,pred[np.arange(len(x)),idx])
            same(steps,idx+1)
            assert np.array_equal(accept,valid.any(1))


def verify_policy():
    # A feasible multiplier proves the primal candidate's optimality by weak duality.
    rng=np.random.default_rng(861)
    for force in (False,True):
        for _ in range(80):
            time=rng.uniform(1.,8.,len(GRID))
            c=np.ones(len(GRID)) if force else rng.random(len(GRID))
            v=rng.uniform(0.,.6,len(GRID))*c
            rate=.12
            i,j,w,ok=choose(time,c,v,rate,force)
            assert ok
            d=v-rate*c
            cost=time if force else -c
            minimum=(1-w)*cost[i]+w*cost[j]
            assert (1-w)*d[i]+w*d[j]<1.e-10
            lam=max(0.,np.max((minimum-cost[d>0])/d[d>0]))
            assert np.min(cost+lam*d)>=minimum-1.e-9
    idx,hit=locate(np.array([[.1,.2,.8,.0]]),[.1,.2,.8,2.],3)
    assert idx[:,0].tolist()==[0,1,2,2] and hit[:,0].tolist()==[True,True,True,False]


def check(out):
    verify_stream()
    verify_policy()
    pre=records(out/'prefix.csv')
    val=records(out/'heads.csv')
    test=records(out/'policies.csv')
    policies=records(out/'policy.csv')
    paired=records(out/'paired.csv')
    assert len(pre)==len(val)==9*T
    assert len(test)==len(policies)==9*len(PLANS) and len(paired)==30
    pred={(r['model'],int(r['step'])):r for r in pre}
    train={(r['model'],int(r['step'])):r for r in val}
    for k,row in pred.items():
        assert int(row['samples'])==16*k[1] and int(row['n'])==2947
        same(float(row['accuracy']),int(row['correct'])/2947)
        assert float(row['person_low'])<=float(row['person_accuracy'])<=float(row['person_high'])
    for r in records(HERE.parent/'adaptive'/'har_results.csv'):
        if r['mode'] in ENCODERS:
            k=r['mode']+'/ridge',8
            same(float(r['test_mse']),float(pred[k]['risk']))
            same(float(r['val_mse']),float(train[k]['val_risk']))
            same(int(r['test_correct']),int(pred[k]['correct']))
    ref=next(r for r in records(HERE.parent/'solve'/'reference_test.csv')if r['task']=='har')
    same(float(ref['mse']),float(pred['quadratic/rbf',8]['risk']))
    same(int(ref['correct']),int(pred['quadratic/rbf',8]['correct']))
    for r,v in zip(test,policies,strict=True):
        assert (r['model'],r['plan'])==(v['model'],v['plan'])
        assert 0<=float(v['mix_b'])<=1.
        if int(v['feasible']):
            assert 0<=float(v['val_error'])<=float(v['target'])+1.e-10
        if int(v['mandatory']):
            same(float(r['coverage']),1.)
            same(float(r['full_wrong']),1.-float(pred[r['model'],8]['accuracy']))
        same(float(r['wrong']),float(r['full_wrong'])+float(r['lost'])-float(r['fixed']))
        if float(r['coverage'])>0:
            same(float(r['error']),float(r['wrong'])/float(r['coverage']))
        assert int(r['met_target'])==int(0<=float(r['error'])<=float(v['target'])+1.e-12)
        assert 1.-1.e-10<=float(r['steps'])<=float(v['deadline'])+1.e-10
    same(holm(np.array([float(r['p'])for r in paired])),[float(r['p_holm'])for r in paired])
    for r in paired:
        assert sum(int(r[k])for k in ('win','tie','loss'))==9
        assert abs(float(r['p'])*512-round(float(r['p'])*512))<1.e-9
        assert float(r['omit_min'])-1.e-9<=float(r['delta'])<=float(r['omit_max'])+1.e-9
    if (out/'robust.csv').exists():
        robust=records(out/'robust.csv')
        alternative=records(out/'robust_lock.csv')
        assert len(robust)==len(alternative)==len(test)
        for r,v in zip(robust,alternative,strict=True):
            assert (r['model'],r['plan'])==(v['model'],v['plan'])
            if int(v['feasible']):
                assert 0<=float(v['val_max_error'])<=float(v['target'])+1.e-10
            if int(v['mandatory']):
                same(float(r['coverage']),1.)
                same(float(r['full_wrong']),1.-float(pred[r['model'],8]['accuracy']))
            same(float(r['wrong']),float(r['full_wrong'])+float(r['lost'])-float(r['fixed']))
            if float(r['coverage'])>0.:
                same(float(r['error']),float(r['wrong'])/float(r['coverage']))
            assert int(r['met_target'])==int(0<=float(r['error'])<=float(v['target'])+1.e-12)
        robust_pairs=records(out/'robust_paired.csv')
        assert len(robust_pairs)==30
        same(holm(np.array([float(r['p'])for r in robust_pairs])),[float(r['p_holm'])for r in robust_pairs])
        for r in robust_pairs:
            assert sum(int(r[k]) for k in ('win','tie','loss'))==9
            assert abs(float(r['p'])*512-round(float(r['p'])*512))<1.e-9
    for filename in ('timing.csv','robust_timing.csv'):
        if not (out/filename).exists():
            continue
        timings=records(out/filename)
        assert len(timings)==72
        for r in timings:
            assert 0<float(r['cpu_min'])<=float(r['cpu_ms'])<=float(r['cpu_max'])
    if (out/'endpoint.csv').exists():
        rows=records(out/'endpoint.csv')
        assert len(rows)==18
        for r in rows:
            same(int(r['correct']),int(pred[r['model'],8]['correct']))
            assert 0<float(r['cpu_min'])<=float(r['cpu_ms'])<=float(r['cpu_max'])
    print('HAR prefix results, validation policies and paired comparisons verified.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    check(args.output)
