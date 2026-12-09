"""Compare actual parameter tying across six naturally paired handwriting views."""

import collections
import gzip
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

from hepta_cells.semantic import LocalHead

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / 'PLAN.json').read_bytes())
VIEWS = PLAN['dataset']['order']
LAMBDAS = [0.0001, 0.01, 0.1, 1.0]
COSTS = [0, 0.002, 0.01]
SIZES = [4,16,50]


def packed(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def save(name, value):
    b=gzip.compress(packed(value),compresslevel=9,mtime=0)
    (ROOT/name).write_bytes(b)
    return digest(b)


def checked_head(weights,bias):
    return LocalHead(np.asarray(weights),np.asarray(bias))


def stats(x):
    mean=x.mean(axis=0)
    sd=x.std(axis=0)
    sd[sd==0]=1
    return mean,sd


def transform(raw, frozen):
    mean,sd,prototype,zmean,zsd=map(np.asarray,frozen)
    x=(raw-mean)/sd
    # Distances are computed from centered vectors directly.
    d=-np.stack([np.square(x-q).mean(axis=1) for q in prototype],axis=1)
    return (d-zmean)/zsd,d


def fit_prototypes(raw,labels):
    m,s=stats(raw)
    values=(raw-m)/s
    centers=np.stack([values[labels==k].mean(axis=0) for k in range(10)])
    separation=-np.stack([np.square(values-q).mean(axis=1) for q in centers],axis=1)
    zmean,zsd=stats(separation)
    return [v.tolist() for v in (m,s,centers,zmean,zsd)]


def fit_ridge(x,y,alpha):
    mean=x.mean(axis=0);target=y.mean(axis=0);xc=x-mean;yc=y-target
    n,width=xc.shape
    if width<=n:
        gram=xc.T@xc
        gram.flat[::width+1]+=n*alpha
        w=np.linalg.solve(gram,xc.T@yc)
    else:
        gram=xc@xc.T
        gram.flat[::n+1]+=n*alpha
        w=xc.T@np.linalg.solve(gram,yc)
    return checked_head(w,target-mean@w)


def fit_partially_pooled(x,y,alpha,gamma):
    # Unpenalized independent intercepts are eliminated exactly by centering.
    # Penalizing 70 x 10 coefficients gives the same 6 functions on deployment.
    n=x[0].shape[0]
    gram=np.zeros((70,70));rhs=np.zeros((70,10))
    mean=np.stack([a.mean(axis=0) for a in x]);ym=y.mean(axis=0)
    for v in range(6):
        xc=x[v]-mean[v];yc=y-ym;g=xc.T@xc;h=xc.T@yc
        lo=10*(1+v);sl=slice(lo,lo+10)
        gram[:10,:10]+=g;gram[sl,sl]+=g
        gram[:10,sl]+=g;gram[sl,:10]+=g
        rhs[:10]+=h;rhs[sl]+=h
    gram.flat[::71]+=np.r_[np.full(10,6*n*alpha),np.full(60,n*gamma)]
    w=np.linalg.solve(gram,rhs);heads=[]
    for v in range(6):
        weights=w[:10]+w[10*(v+1):10*(v+2)]
        heads.append(checked_head(weights,ym-mean[v]@weights))
    return heads


def all_partitions(n):
    blocks=[]
    def build(i):
        if i==n:
            yield tuple(blocks)
            return
        for j in range(len(blocks)):
            blocks[j]|=1<<i
            yield from build(i+1)
            blocks[j]^=1<<i
        blocks.append(1<<i);yield from build(i+1);blocks.pop()
    yield from build(0)


def member_indices(mask):
    return [i for i in range(6) if (1<<i)&mask]


def encode(head):
    return dict(weight=head.first.tolist(),bias=head.bias.tolist(),digest=head.digest)


def restore(record):
    head=checked_head(record['weight'],record['bias'])
    assert head.digest==record['digest']
    return head


def per_row(pred,y):
    gold=np.eye(10)[y]
    return np.square(pred-gold).mean(axis=1),(pred.argmax(axis=1)!=y).astype(int)


def metric(pred,y):
    a,b=per_row(pred,y)
    return [float(a.mean()),float(b.mean())]


def heads_development(models,x,y):
    return float(np.mean([metric(h.predict(a),y)[0] for h,a in zip(models,x)]))


def train():
    doc=np.load(ROOT/'training.npz',allow_pickle=False)
    assert not (ROOT/'held.npz').exists()
    y0=doc['prototype_y'];yfit=doc['head_y'];ydev=doc['dev_y']
    assert [len(y0),len(yfit),len(ydev)]==[500,500,400]
    frozen=[fit_prototypes(doc[f'prototype_{v}'],y0) for v in VIEWS]
    allx=[transform(doc[f'head_{v}'],p)[0] for v,p in zip(VIEWS,frozen)]
    dev=[transform(doc[f'dev_{v}'],p)[0] for v,p in zip(VIEWS,frozen)]
    raws=[((doc[f'head_{v}']-p[0])/p[1]) for v,p in zip(VIEWS,frozen)]
    rawdev=[((doc[f'dev_{v}']-p[0])/p[1]) for v,p in zip(VIEWS,frozen)]
    parts=list(all_partitions(6))
    assert len(parts)==203 and len(set(parts))==203
    all_data=[];counts=collections.Counter()
    for examples in SIZES:
        indices=np.concatenate([np.flatnonzero(yfit==k)[:examples] for k in range(10)])
        yy=np.eye(10)[yfit[indices]];xs=[a[indices] for a in allx]
        models={};metrics={}
        for mask in range(1,64):
            ids=member_indices(mask)
            design=np.concatenate([xs[v] for v in ids]);labels=np.tile(yy,(len(ids),1))
            for j,lam in enumerate(LAMBDAS):
                h=fit_ridge(design,labels,lam);models[mask,j]=h
                metrics[mask,j]=[metric(h.predict(dev[v]),ydev) for v in ids]
                counts['hard_unique_group_fits']+=1
        choices=[];records=[]
        for part in parts:
            for j in range(len(LAMBDAS)):
                row=[float(sum(y[i] for m in part for y in metrics[m,j])/6) for i in range(2)]
                records.append([list(part),j,*row])
                counts['hard_partition_lambda_development_evaluations']+=1
        def pick(members):
            return min(members,key=lambda r:(r[2],r[3],r[0],r[1]))
        selected_by_k=[pick([r for r in records if len(r[0])==k]) for k in range(1,7)]
        for fee in COSTS:
            w=min(selected_by_k,key=lambda r:(r[2]+fee*(len(r[0])-1),len(r[0]),r[3],r[0],r[1]))
            choices.append([fee,len(w[0])])
        chosen={}
        for k,record in enumerate(selected_by_k,1):
            partitions,j=record[:2]
            actual={}
            for mask in partitions:
                chosen[str(mask)+'/'+str(j)]=encode(models[mask,j])
                for v in member_indices(mask):actual[v]=models[mask,j]
            assert len({id(h) for h in actual.values()})==k
            assert len(actual)==6
        soft=[]
        for a,lam in enumerate(LAMBDAS):
            for g,gamma in enumerate(LAMBDAS):
                hs=fit_partially_pooled(xs,yy,lam,gamma)
                soft.append([heads_development(hs,dev,ydev),a,g,hs])
                counts['ordinary_partially_pooled_fits']+=1
        chosen_soft=min(soft,key=lambda r:tuple(r[:3]))
        # Each raw single-view comparator chooses its own regularizer on development.
        rawfits=[]
        for v in range(7):
            rawtr=np.concatenate(raws,axis=1) if v==6 else raws[v]
            rawdv=np.concatenate(rawdev,axis=1) if v==6 else rawdev[v]
            candidates=[]
            for j,lam in enumerate(LAMBDAS):
                h=fit_ridge(rawtr[indices],yy,lam)
                candidates.append([*metric(h.predict(rawdv),ydev),j,h])
                counts['ordinary_raw_fits']+=1
            best=min(candidates,key=lambda r:tuple(r[:3]))
            rawfits.append(dict(index=best[2],dev=best[:2],head=encode(best[3])))
        all_data.append(dict(examples=examples,hard_models=chosen,selected_by_k=selected_by_k,
            selections=choices,records=records,group_dev_values={str(m)+'/'+str(j):val for (m,j),val in metrics.items()},soft_grid=[s[:3] for s in soft],
            soft_choice=chosen_soft[:3],soft_heads=[encode(h) for h in chosen_soft[3]],
            raw_selections=rawfits))
    assert counts=={'hard_unique_group_fits':756,'hard_partition_lambda_development_evaluations':2436,
                    'ordinary_partially_pooled_fits':48,'ordinary_raw_fits':84}
    cp=dict(schema='hepta.multiview_parameter_groups.checkpoint.v1',plan=digest((ROOT/'PLAN.json').read_bytes()),
            study=digest((ROOT/'study.py').read_bytes()),frozen=frozen,stages=all_data,counts=counts)
    h=save('mfeat-checkpoint.json.gz',cp)
    return dict(counts=counts,checkpoint_sha256=h,train_examples=[500,500,400],partitions=203)


def test():
    doc=np.load(ROOT/'held.npz',allow_pickle=False)
    assert not (ROOT/'training.npz').exists()
    cp=json.loads(gzip.decompress((ROOT/'mfeat-checkpoint.json.gz').read_bytes()))
    assert cp['plan']==digest((ROOT/'PLAN.json').read_bytes()) and cp['study']==digest((ROOT/'study.py').read_bytes())
    truth=doc['test_y'];raw=[doc['test_'+v] for v in VIEWS];assert len(truth)==600
    tx=[];old=[];raw_z=[]
    for a,p in zip(raw,cp['frozen']):
        z,dist=transform(a,p);tx.append(z);old.append(dist);raw_z.append((a-p[0])/p[1])
    stages=[]
    for stage in cp['stages']:
        models={key:restore(rec) for key,rec in stage['hard_models'].items()}
        rows={};cross={}
        def get_pred(head,features):
            pred=head.predict(features)
            # Explicit ordinary normal matrix implementation on the same information.
            assert np.array_equal(pred,features@head.first+head.bias)
            return pred
        def count_scores(name,preds):
            actual=[per_row(a,truth) for a in preds]
            rows[name]=dict(per_view=[metric(a,truth) for a in preds],
                   char_mean_mse=np.mean([v[0] for v in actual],axis=0).tolist(),
                   char_error_count=np.sum([v[1] for v in actual],axis=0).tolist(),
                   measurements=len(preds))
        for k,record in enumerate(stage['selected_by_k'],1):
            blocks,j=record[:2]
            route=[None]*6
            for mask in blocks:
                h=models[str(mask)+'/'+str(j)]
                for v in member_indices(mask):route[v]=h
            assert len(set(map(id,route)))==k
            predictions=[get_pred(h,x) for h,x in zip(route,tx)]
            count_scores('hard_k'+str(k),predictions)
            cross[str(k)]=[[metric(get_pred(h,x),truth) for x in tx] for h in route]
            if k==1:
                assert all(cross[str(k)][i]==cross[str(k)][0] for i in range(6))
        count_scores('soft_pool',[get_pred(restore(rec),x) for rec,x in zip(stage['soft_heads'],tx)])
        choices=stage['raw_selections']
        count_scores('raw_private',[get_pred(restore(rec['head']),x) for rec,x in zip(choices[:6],raw_z)])
        count_scores('raw_all_views',[get_pred(restore(choices[6]['head']),np.concatenate(raw_z,axis=1))])
        # Only the error rate is comparable for direct nearest prototypes.
        rows['prototype_errors_by_view']=[int(np.count_nonzero(d.argmax(axis=1)!=truth)) for d in old]
        stages.append(dict(examples=stage['examples'],selections=stage['selections'],rows=rows,cross=cross))
    return dict(stages=stages,labels=truth.tolist(),held=600,
        checkpoint_sha256=digest((ROOT/'mfeat-checkpoint.json.gz').read_bytes()))


if __name__=='__main__':
    phase=sys.argv[1]
    wall=time.monotonic();cpu=time.process_time()
    data=train() if phase=='train' else test()
    data.update(passed=True,phase=phase,wall_seconds=time.monotonic()-wall,cpu_seconds=time.process_time()-cpu,
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                numpy=np.__version__,python=sys.version)
    print(phase,save('mfeat-'+phase+'.json.gz',data),flush=True)
