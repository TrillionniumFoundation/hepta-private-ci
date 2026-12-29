"""Recompute timing, all selected prediction pins and paired costs from saved DSADS records."""
from pathlib import Path
from statistics import median
import hashlib
import json
import math
import sys
import numpy as np

ARMS = ['hcsn_full', 'gru', 'transformer', 'lif']
T = [0.05, 0.1, 0.25, 0.5, 1, 2, 4]
NAMES = ['gru_initial', 'mean_8']


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    return digest(p.read_bytes())


def read(p):
    return json.loads(p.read_bytes())


def vector(a):
    check(len(a)==3 and all(math.isfinite(z) and z>=0 for z in a),'clock')
    return a


def summary(rows):
    fields = list(rows[0])
    return {k:median(r[k] for r in rows) for k in fields}


def evaluate(root, name, plan, fit, test):
    y=np.repeat(np.arange(19),480)
    people=np.tile(np.repeat(np.arange(1,9),60),19)
    keys=[]
    pins=[]
    predicted=[]
    truth=[]
    groups=[]
    nll=[]
    for i,mask in enumerate(plan['masks']):
        expected=np.flatnonzero((people-1)//2==i)
        path=root/'study/test'/f'fold{i}.npz'
        check(sha(path)==test['folds'][i]['sample_sha'],'coordinates')
        with np.load(path,allow_pickle=False)as a:
            check(np.array_equal(a['rows'],expected)and np.array_equal(a['g'],people[expected])
                  and np.array_equal(a['y'],y[expected]),'labels')
        target=y[expected]
        models=[]
        for index in range(8):
            if not (mask & (1<<index)):
                continue
            a=ARMS[index//2]
            state=('initial','selected')[index%2]
            averaged=[]
            for seed in range(3):
                key=f'{i}_{a}_seed{seed}_{state}'
                source=root/'study/test'/(key+'.npz')
                record=test['rows'][key]
                check(sha(source)==record['result']['archive'],'logits source')
                with np.load(source,allow_pickle=False)as data:
                    z=data['logits']
                check(z.shape==(2280,19)and np.all(np.isfinite(z)),'dimensions')
                q=z/T[fit['rows'][key]['result']['temperature_index']]
                u=np.exp(q-q.max(1,keepdims=True))
                prob=u/u.sum(1,keepdims=True)
                pins.append((key,record['feature_pin'],digest(z.tobytes()),digest(prob.tobytes())))
                keys.append(key)
                averaged.append(prob)
            models.append(np.mean(averaged,0))
        probs=np.mean(models,0)
        predicted.append(probs.argmax(1))
        nll.extend(-np.log(probs[np.arange(len(target)),target]))
        truth.append(target)
        groups.append(people[expected])
    pred=np.concatenate(predicted)
    y,g=np.concatenate(truth),np.concatenate(groups)
    correct=pred==y
    check(len(y)==9120 and len(keys)==plan['calls_total'] and len(set(keys))==len(keys),'coverage')
    check(int(correct.sum())==plan['hits'] and abs(np.mean(nll)-plan['ce'])<1e-12,'score')
    check(plan['classes']==np.bincount(y[correct],minlength=19).tolist(),'class')
    check(plan['people']==np.bincount(g[correct],minlength=9)[1:].tolist(),'person')
    return pins,digest(pred.tobytes()),correct


def audit(root):
    study=root/'study'
    mix=root/'mix'
    inputs=read(mix/'results.json')
    check(inputs['test']==sha(study/'evaluation.json') and inputs['decisions']==sha(mix/'selected.json'),'identity')
    fit,test=read(study/'frozen.json'),read(study/'evaluation.json')
    check(test['frozen']==sha(study/'frozen.json')==inputs['ids']['frozen'],'choices')
    selection=read(mix/'selected.json')
    check(inputs['results']['mean_8']['masks']==[v['selected']['mean_8'] for v in selection['plan']],'mixture')
    check(inputs['results']['gru_initial']['masks']==[4]*4,'control')
    runs={}
    outputs={}
    profile=None
    observed_pins=0
    for name in NAMES:
        plan=inputs['results'][name]
        pins,pred,outputs[name]=evaluate(root,name,plan,fit,test)
        series=[]
        for i in range(4):
            row=read(mix/'timing'/f'{i}_{name}.json')
            check(row['method']==name and row['script']==sha(mix/'measure.py'),'protocol')
            check(row['hits']==plan['hits']and row['n']==9120 and row['predictions']==pred,'predictions')
            check(row['body_calls']==len(pins) and row['elapsed_fields']==['wall_s','user_s','system_s'],'schema')
            check([(v['key'],v['feature'],v['logits'],v['probability'])for v in row['pins']]==pins,'replays')
            observed_pins+=len(pins)
            profile=profile or row['host']
            check(profile==row['host'],'profile')
            wall,user,system=vector(row['span'])
            detail={}
            for stage in ('encoder','load','readout'):
                parts=np.sum([vector(v[stage])for v in row['pins']],axis=0)
                check(np.allclose(parts,row['components'][stage],atol=1e-9,rtol=1e-12),'components')
                detail[stage]=float(parts[0])
            other=wall-sum(detail.values())
            check(wall>0 and other>=-1e-8 and row['high_kib']>0,'bounds')
            series.append(dict(wall_s=wall,cpu_s=user+system,peak_kib=row['high_kib'],
                               windows_s=9120/wall,hits_s=plan['hits']/wall,
                               other=other,**detail))
        runs[name]=dict(series=series,median=summary(series),hits=plan['hits'],pins=len(pins))
    delta=outputs['mean_8'].astype(int)-outputs['gru_initial'].astype(int)
    gain=int(delta.sum())
    check(gain>0,'empirical gain')
    pairs=[]
    for a,b in zip(*(runs[n]['series']for n in NAMES)):
        pairs.append(dict(time_factor=b['wall_s']/a['wall_s'],cpu_factor=b['cpu_s']/a['cpu_s'],
            peak_delta_kib=b['peak_kib']-a['peak_kib'],wall_per_extra_hit_s=(b['wall_s']-a['wall_s'])/gain,
            cpu_per_extra_hit_s=(b['cpu_s']-a['cpu_s'])/gain,hits_s_factor=b['hits_s']/a['hits_s']))
    return dict(runs=runs,pairs=pairs,median_pair=summary(pairs),gain=gain,wins=int(sum(delta>0)),
        losses=int(sum(delta<0)),replayed_pins=observed_pins)


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=1,sort_keys=True,allow_nan=False))
