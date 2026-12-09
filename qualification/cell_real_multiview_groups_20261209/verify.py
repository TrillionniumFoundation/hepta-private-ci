"""Cold independent score, route and character-cluster uncertainty checks."""

import collections
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics
import sys
import time
import numpy as np


def read(p):
    return json.loads(gzip.decompress(p.read_bytes()))


def linear(x,rec):
    return x @ np.asarray(rec['weight'])+np.asarray(rec['bias'])


def row_scores(s,y):
    by=np.square(s-np.eye(10)[y]).mean(axis=1)
    err=np.argmax(s,axis=1)!=y
    return by,err


def verify(base):
    start=time.monotonic()
    cp=read(base/'mfeat-checkpoint.json.gz');obs=read(base/'mfeat-test.json.gz');tr=read(base/'mfeat-train.json.gz')
    assert tr['passed'] and obs['passed'] and cp['counts']==tr['counts'] and len(cp['stages'])==3
    sha=hashlib.sha256((base/'mfeat-checkpoint.json.gz').read_bytes()).hexdigest()
    assert obs['checkpoint_sha256']==tr['checkpoint_sha256']==sha
    plan=json.loads((base/'PLAN.json').read_bytes())
    assert cp['plan']==hashlib.sha256((base/'PLAN.json').read_bytes()).hexdigest()
    assert cp['study']==hashlib.sha256((base/'study.py').read_bytes()).hexdigest()
    names=plan['dataset']['order'];testing=np.load(base/'held.npz',allow_pickle=False);y=testing['test_y']
    assert len(y)==600 and np.array_equal(y,obs['labels'])
    assert all(np.count_nonzero(y==j)==60 for j in range(10))
    x=[];raw=[];centroid=[]
    for n,params in zip(names,cp['frozen']):
        orig=testing['test_'+n];u,s,c,m,t=map(np.asarray,params)
        scaled=(orig-u)/s
        # Algebraically equivalent distance by a Gram expansion.
        d=-(np.sum(scaled**2,axis=1)[:,None]+np.sum(c**2,axis=1)[None,:]-2*scaled@c.T)/scaled.shape[1]
        raw.append(scaled);x.append((d-m)/t);centroid.append(d.argmax(axis=1))
    def validate(name,preds,reported):
        sc=[row_scores(p,y) for p in preds]
        pv=[[a.mean(),b.mean()] for a,b in sc];mse=np.mean([v[0] for v in sc],axis=0);errors=np.sum([v[1] for v in sc],axis=0)
        assert np.allclose(reported['per_view'],pv,rtol=4e-10,atol=1e-10),name
        assert np.allclose(reported['char_mean_mse'],mse,rtol=4e-10,atol=1e-10),name
        assert np.array_equal(reported['char_error_count'],errors),name
        return dict(mse=float(mse.mean()),error=float(errors.mean()/len(sc)),per_view=pv), (mse,errors/len(sc))
    stages=[];checked=collections.Counter()
    bootstrap=np.random.default_rng(int.from_bytes(hashlib.sha256(b'hepta-mfeat-cluster-interval-043f').digest()[:8],'big'))
    draw=np.concatenate([bootstrap.choice(np.flatnonzero(y==j),size=(2000,60),replace=True) for j in range(10)],axis=1)
    for d,o in zip(cp['stages'],obs['stages']):
        assert d['examples']==o['examples'] and d['selections']==o['selections']
        group=d['group_dev_values'];assert len(group)==63*4
        choices={};parts=set()
        for masks,lam,mse,err in d['records']:
            assert sum(m.bit_count() for m in masks)==6 and sum(masks)==63 and all(1<=m<64 for m in masks)
            assert all((a&b)==0 for a,b in itertools.combinations(masks,2))
            parts.add(tuple(masks))
            stats=[p for mask in masks for p in group[str(mask)+'/'+str(lam)]]
            assert len(stats)==6
            assert abs(statistics.fmean(p[0] for p in stats)-mse)<2e-12
            assert abs(statistics.fmean(p[1] for p in stats)-err)<2e-12
            k=len(masks);key=(mse,err,masks,lam)
            if k not in choices or key<choices[k]:choices[k]=key
            checked['development_hard_candidates']+=1
        assert len(parts)==203 and {k:sum(len(g)==k for g in parts) for k in range(1,7)}=={1:1,2:31,3:90,4:65,5:15,6:1}
        views={};scores={};vectors={};cross_delta={}
        for k,(mse,error,part,j) in sorted(choices.items()):
            assert d['selected_by_k'][k-1]==[part,j,mse,error]
            rid=[next(mask for mask in part if mask & (1<<v)) for v in range(6)]
            heads=[d['hard_models'][str(mask)+'/'+str(j)] for mask in rid]
            assert len(set(rid))==k
            hv=[linear(xx,h) for xx,h in zip(x,heads)]
            key='hard_k'+str(k)
            scores[key],vectors[key]=validate(key,hv,o['rows'][key])
            views[str(k)]={'masks':part,'lambda':[.0001,.01,.1,1][j],'view_groups':[[names[v] for v in range(6) if mask&(1<<v)] for mask in part]}
            extra=[]
            for h in heads:
                one=[]
                for xx in x:
                    a,b=row_scores(linear(xx,h),y);one.append([a.mean(),b.mean()])
                extra.append(one)
            assert np.allclose(extra,o['cross'][str(k)],atol=2e-10,rtol=4e-10)
            cross_delta[str(k)]=[[float(extra[i][j][0]-extra[j][j][0]) for j in range(6)] for i in range(6)]
            checked['cross_use_view_pairs']+=36
        assert np.allclose([np.count_nonzero(p!=y) for p in centroid],o['rows']['prototype_errors_by_view'])
        assert min(d['soft_grid'])==d['soft_choice']
        for key,preds in [
          ('soft_pool',[linear(xx,h) for xx,h in zip(x,d['soft_heads'])]),
          ('raw_private',[linear(xx,rec['head']) for xx,rec in zip(raw,d['raw_selections'][:6])]),
          ('raw_all_views',[linear(np.concatenate(raw,axis=1),d['raw_selections'][6]['head'])])]:
            scores[key],vectors[key]=validate(key,preds,o['rows'][key])
        checked['scored_model_samples']+=600*(6*8+1)
        selected={}
        for fee,k in d['selections']:
            best=min(choices,key=lambda j:(choices[j][0]+fee*(j-1),j,choices[j][1],choices[j][2],choices[j][3]))
            assert k==best
            selected[str(fee)]=k
        primary=vectors['hard_k'+str(selected['0.002'])]
        intervals={}
        for baseline in ('soft_pool','raw_private'):
            intervals[baseline]={}
            for i,measure in enumerate(('mse','error')):
                delta=primary[i]-vectors[baseline][i]
                vals=delta[draw].mean(axis=1)
                intervals[baseline][measure]=dict(mean=float(delta.mean()),lower=float(np.quantile(vals,.025)),upper=float(np.quantile(vals,.975)))
        stages.append(dict(per_class_fit=d['examples'],complexity_selections=selected,groups=views,
            protected=scores,character_paired_bootstrap=intervals,transfer_excess_mse=cross_delta,
            soft_hyperparameters=d['soft_choice'],raw_lambda_choices=[z['index'] for z in d['raw_selections']],
            nearest_prototype_error=float(np.mean([np.mean(p!=y) for p in centroid]))))
    result=dict(checkpoint_sha256=sha,counts=dict(checked),stages=stages,resources={'train':{k:tr[k] for k in ('cpu_seconds','wall_seconds','max_rss_kib','numpy','python')},'test':{k:obs[k] for k in ('cpu_seconds','wall_seconds','max_rss_kib','numpy','python')}},
                completed=True,wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time())
    (base/'mfeat-independent.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('counts','completed','wall_seconds','cpu_seconds')}),flush=True)


if __name__=='__main__':verify(Path(sys.argv[1]))
