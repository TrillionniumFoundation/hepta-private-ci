"""Replay frozen first-pool fits against entirely distinct catalog product families."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from threadpoolctl import threadpool_limits
from retrieval import (ARMS,G0,H,SEEDS,axes,features,hit,inverse_hit,metrics,norm,read_inputs,run)


def ordinary(x,y,xv,yv,xe,ye,seed,arm,score):
    a,b=axes(x,y)
    q,r=np.linalg.qr(np.random.default_rng(seed).normal(size=(H,H)))
    q*=np.sign(np.diag(r))
    a=a@q;b=b@q
    if arm=='rotated_tanh':
        def pair(dx,dy):
            return norm(np.tanh(dx@a)),norm(np.tanh(dy@b))
    else:
        target=inverse_hit(.50+.35*np.tanh(.5*(x@a+y@b)))
        def fit(k):
            m=k.mean(0);t=target.mean(0);hh=k-m
            w=cho_solve(cho_factor(hh.T@hh+.1*np.eye(k.shape[1])),hh.T@(target-t))
            return w,t-m@w
        wa,oa=fit(x);wb,ob=fit(y)
        def pair(dx,dy):
            return norm(hit(dx@wa+oa)-G0),norm(hit(dy@wb+ob)-G0)
    return dict(arm=arm,seed=seed,epoch=0,development=metrics(*pair(xv,yv)),
                test=score(*pair(xe,ye),None))


def pool(start,allset):
    info,rows,x=read_inputs(start)
    new,allrows,xx=read_inputs(allset)
    oldm=json.loads((start/'manifest.json').read_text())
    fullm=json.loads((allset/'manifest.json').read_text())
    orig={r['handle']:r for r in oldm}
    full={r['handle']:r for r in fullm}
    bygroup=defaultdict(set)
    for handle,r in orig.items():
        bygroup[full[handle]['group']].add(r['split'])
    bridges=[sorted(v) for v in bygroup.values() if len(v)>1]
    used=set(bygroup)
    selected=[i for i,r in enumerate(allrows) if r['group'] not in used]
    selected.sort(key=lambda i:hashlib.sha256(('external-fixed-gallery:'+allrows[i]['handle']).encode()).hexdigest())
    n,d,t=info['split_counts']
    nb=len(selected)
    merged=np.vstack((x[:n+d],xx[selected]))
    records=rows[:n+d]+[allrows[i] for i in selected]
    return {**info,'split_counts':[n,d,nb]},records,merged,dict(
        total_catalog=len(fullm),first_pool_records=len(oldm),total_distinct_groups=new['unique_products'],
        untouched_family_count=nb,bridging_component_splits=bridges,
        whole_groups_of_220=nb//220,ignored_in_fixed_gallery_only=nb%220)


def main():
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True)
    p.add_argument('--all-inputs',type=Path,required=True);p.add_argument('--price-dir',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path('external_results.json'));args=p.parse_args()
    sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    info,rows,x,details=pool(args.inputs,args.all_inputs)
    def scoring(a,b,unused):
        size=len(a);chunks=[]
        for s in range(0,(size//220)*220,220):
            chunks.append(metrics(a[s:s+220],b[s:s+220],True))
        return dict(full=metrics(a,b,True),fixed_galleries=chunks)
    out=[]
    with threadpool_limits(limits=1):
        sets,_,_=features(info,rows,x)
        for seed in SEEDS:
            for arm in (*ARMS,'rotated_tanh','linear_inverse_target'):
                if arm in ARMS:
                    ans=run(arm,seed,sets,None,0.,0.,prices,score_test=scoring,only_best=True)
                    row=ans['checkpoints'][0]
                    out.append(dict(arm=arm,seed=seed,epoch=row['epoch'],development=row['dev'],test=row['test']))
                else:
                    out.append(ordinary(*sets[0],*sets[1],*sets[2],seed,arm,scoring))
            print(f'Full novel gallery replayed for {seed}.',flush=True)
    args.output.write_text(json.dumps(dict(source=info['source'],pool=details,runs=out),
                                     separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    main()
