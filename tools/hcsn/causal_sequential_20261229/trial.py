"""Write 160 distinct synthetic ACT/LEARN facts against a single immutable parent."""
from collections import Counter
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from contexts import (ARTIFACTS,FILES,HERE,N,TOL,RADIUS,check,cases,digest,offsets,pick,split,supplied)
from fields import Linear,Local,f64,peak

STAGES=(1,16,32,64,80,96,128,160)
METHODS=('minimum','background','hidden_field','raw_field','history_table','frame_table')
NUMERICS=('admitted','projected','directions','minimum','residual_norm','unconstrained',
          'gamma','step_norm','anchor','old','new','cumulative','far_mae','far_flips')


def source(size,cache):
    model=supplied(size)
    with np.load(cache/(size+'.npz'),allow_pickle=False) as data:
        h,impulses,meta=data['h'],data['impulses'],json.loads(str(data['metadata']))
    x,y=cases(),offsets()
    check(meta['archive']==ARTIFACTS[size] and meta['profile']==size and meta['head']==digest(model.head)
          and meta['keys']==digest(h) and meta['requests']==digest(x) and meta['delta']==digest(y)
          and meta['impulses']==digest(impulses),'encoder artifacts')
    check(h.shape==(len(x),model.d+1) and (h[:,-1]==1).all() and np.isfinite(h).all(),
          'hidden keys')
    check(meta['native']['pairs']==meta['observations']*model.layers*model.d,'HIA coverage')
    keys=split(h)
    keys['probe']=impulses.reshape(-1,model.d+1)
    return keys,model.head[20:28].copy(),split(x),y,meta


def features(x,raw):
    return {k:np.column_stack((a.reshape(len(a),-1),np.ones(len(a),'f'))) if raw
            else np.ascontiguousarray(a.reshape(len(a),-1)) for k,a in x.items()}


def method(name,h,w,x,y):
    if name in ('minimum','background'):
        return Linear(h,w,y,name=='background')
    if name=='hidden_field':
        return Local(h,w,y,h)
    if name=='frame_table':
        return Local(h,w,y,{k:a[:,-1] for k,a in x.items()},lookup=True)
    return Local(h,w,y,features(x,name=='raw_field'),lookup=name=='history_table')


def drift(base,out,mask):
    diff=abs(f64(out)-base)
    before=pick(base[:,:4],mask)
    after=pick(out[:,:4],mask)
    return dict(mae=float(diff.mean()),act=float(diff[:,:4].mean()),learn=float(diff[:,4:].mean()),
             peak=float(diff.max()),flips=int(sum(before!=after)),
             nonzero=int(sum((diff>2e-5).any(1))))


def inspect(m,h,x,y,base,masks,i,far):
    stats=dict(step=i+1,writes=len(m.accept),far=far)
    for kind in ('background','collision','keep'):
        stats[kind]=drift(base[kind],m.predict(kind),masks[kind])
    z=m.predict('edits')-base['edits']
    idx=m.accept
    held=abs(f64(z[idx])-y[idx])
    peak_error=float(held.max(initial=0.))
    check(peak_error<2*TOL,'accepted key lost')
    # All requested terms, including the ones that were rejected.
    good=np.max(abs(f64(z[:i+1])-y[:i+1]),axis=1)<=TOL
    stats.update(served=int(sum(good)),accepted_delta_error=peak_error)
    if idx:
        goal=y[idx]
        actual=m.predict('near')[idx]-base['near'][idx]
        mask=goal!=0
        near=abs(f64(actual)-goal)
        stats['near']=dict(changed_entry_mae=float(near[mask].mean()),
              within_0_01=int(sum(near.max(axis=1)<=.01)),count=len(idx),
              drift_all=float(abs(actual).mean()))
    return stats


def exercise(name,h,w,x,y):
    m=method(name,h,w,x,y)
    masks={k:a[:,-1,16:20].astype(bool) for k,a in x.items()}
    base={k:a@w.T for k,a in h.items()}
    trace=[]
    diagnostics=[]
    for i in range(N):
        start=m.identity()
        event=m.attempt(i)
        if not event['admitted']:
            check(start==m.identity(),'rejection mutated state')
        event['step']=i+1
        far=drift(base['far'],m.predict('far'),masks['far'])
        event.update(far_mae=far['mae'],far_flips=far['flips'])
        trace.append(event)
        if i+1 in STAGES:
            diagnostics.append(inspect(m,h,x,y,base,masks,i,far))
    stats=m.diagnostics()
    if name in ('minimum','background','hidden_field'):
        diff=(m.predict('probe')-base['probe']).reshape(64,2,8)
        contrast=(diff[:32]-diff[32:])*.5
        stats['unprotected_signed_impulse_max']=peak(contrast)
    stats['accepted_model_keys_peak']=peak(f64(m.predict('edits')[m.accept])-m.want[m.accept])
    stats['acceptance']=len(m.accept)/N
    stats['accepted']=len(m.accept)
    stats['both_opposed_members']=sum(1 for j in range(80) if j in m.accept and j+80 in m.accept)
    stats['rejected']=dict(Counter(v['reason'] for v in trace if not v['admitted']))
    stats['first_reject']=next((v['step'] for v in trace if not v['admitted']),None)
    stats['old_peak']=m.old_error
    stats['anchors_peak']=m.protected_error
    stats['new_peak']=max([v['new'] for v in trace if v['admitted']]+[0.])
    stats['max_step_norm']=max([v['step_norm'] for v in trace if v['admitted']]+[0.])
    stats['smallest_accepted_step_margin']=RADIUS-stats['max_step_norm']
    stats['largest_far_mae']=max(v['far_mae'] for v in trace)
    stats['largest_far_flips']=max(v['far_flips'] for v in trace)
    stats['penalty_reductions']=sum(1 for v in trace if v.get('unconstrained',0)>1 and v['admitted'])
    stats['path']=diagnostics
    check(max(stats[k] for k in ('accepted_model_keys_peak','anchors_peak','old_peak','new_peak'))<=TOL,
          'deployed key error')
    snap=m.snapshot()
    snap['trace']=np.array([[v.get(k,-1.) for k in NUMERICS] for v in trace],np.float64)
    snap['status']=np.array([v.get('reason','ok') for v in trace])
    return stats,snap


def run(size,cache,dest):
    dest.mkdir(exist_ok=True)
    h,w,x,y,info=source(size,cache)
    report=dict(schema='hepta.pft.sequential.v1',profile=size,base=info,requests=N,
        key_tolerance=TOL,per_step_radius=RADIUS,trace_fields=NUMERICS,methods={},
        authority='DENY_ALL',external_actions=0,gpu=False,source_digests=FILES,
        local={p:sha256((HERE/p).read_bytes()).hexdigest()
               for p in ('PLAN_ZH.md','contexts.py','fields.py','trial.py')})
    arrays={'offsets':y,'original':w}
    for name in METHODS:
        stats,snap=exercise(name,h,w,x,y)
        report['methods'][name]=stats
        arrays.update({name+'_'+k:v for k,v in snap.items()})
        print(size,name,stats['accepted'],stats['rejected'],stats['path'][-1]['far'],flush=True)
    check(digest(supplied(size).head)==info['head'],'parent changed')
    path=dest/(size+'.npz')
    with path.open('xb') as f:
        np.savez_compressed(f,**arrays)
    report['artifact_sha256']=sha256(path.read_bytes()).hexdigest()
    with (dest/(size+'.json')).open('x') as f:
        print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False),file=f)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cache',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('sizes',nargs='*')
    args=ap.parse_args()
    for size in args.sizes or ARTIFACTS:
        run(size,args.cache,args.out)
