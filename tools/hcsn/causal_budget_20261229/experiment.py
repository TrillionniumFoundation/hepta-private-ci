"""Retrospective closed CPU experiment and compact export recipes."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from inputs import HERE,N,ARTIFACTS,cases,split,offsets,load,supplied,pick,check,TOL,digest
from reader import layout,sha
from solver import solve,Slots,D4,HEADER_BYTES,CAP_BYTES,SLOT,locality,replay,peak,f64

FILES=('PLAN_ZH.md','inputs.py','solver.py','reader.py','experiment.py')


def measure(x,h,base,head,y,fids,lids,records):
    accepted=sorted(fids+lids)
    target=f64(h['edits'])@f64(base).T+y
    obs=replay(h['edits'],head)
    adjust=locality(records,x['edits'])
    obs[0]+=adjust
    obs[1:]=(obs[1:].astype('f')+adjust)
    old=replay(h['keep'],head)
    check(not locality(records,x['keep']).any(),'old support')
    err=peak(obs[:,accepted]-target[accepted])
    anchor=peak(old-f64(h['keep'])@f64(base).T)
    check(max(err,anchor)<=TOL,'final retained response')
    result=dict(accepted=len(accepted),fixed=len(fids),local=len(lids),
             rejected=N-len(accepted),pairs=sum(1 for j in range(80) if j in accepted and j+80 in accepted),
             target_peak=err,anchor_peak=anchor,
             all_requests_correct=int((np.max(abs(obs-target),axis=(0,2))<=TOL).sum()),
             all_request_abs=float(np.mean(abs(obs[1]-target))))
    digests={}
    for k in h:
        before=h[k]@base.T
        after=h[k]@head.T+locality(records,x[k])
        digests[k]=digest(after)
        diff=f64(after)-before
        mask=x[k][:,-1,16:20].astype(bool)
        result[k]=dict(mae=float(abs(diff).mean()),peak=peak(diff),
             changed=int((abs(diff).max(axis=1)>TOL).sum()),
             flips=int(np.sum(pick(before[:,:4],mask)!=pick(after[:,:4],mask))))
        if k=='near':
            goal=y[accepted]
            near=abs(diff[accepted]-goal)
            result[k].update(changed_entry_mae=float(near[goal!=0].mean()),
                within_0_01=int(np.sum(near.max(axis=1)<=.01)))
    result['scores']=digests
    return result


def trial(size,cache,out):
    x=split(cases())
    h,op=load(size,cache)
    w=supplied(size).head[20:28].copy()
    y=offsets()
    info=dict(schema='hepta.bounded.edit.v1',native=op,profile=size,width=w.shape[1],
              parent=ARTIFACTS[size],source={p:sha((HERE/p).read_bytes()) for p in FILES},
              paths={},decisions={},actions=0,gpu=False,retrospective=True)
    arrays={}
    def record(key,mode,radius,f,slots):
        stored=slots.records()
        wire=layout(size,mode,radius,w.shape[1],slots.cap,f.accept,f.w,stored)
        row=measure(x,h,w,f.w,y,f.accept,slots.accept,stored)
        row.update(mode=mode,radius=radius,capacity=slots.cap,
            file_bytes=len(wire),file_sha256=sha(wire),joint_norm=(slots.n2/D4)**.5,
            head_distance=float(np.linalg.norm(f64(f.w)-w)),fixed_trace=mode+str(radius),
            slot_status=dict(Counter(v['status'] for v in slots.trace)),
            norm_slack=radius-(slots.n2/D4)**.5,
            max_step=max([r.get('step',0.) for r in f.trace+slots.trace if r['status']=='ok']+[0.]))
        arrays[key+'_fixed']=np.array(f.accept,'<i4')
        arrays[key+'_ids']=np.array(slots.accept,'<i4')
        arrays[key+'_left']=stored['left']
        arrays[key+'_radii']=stored['radius']
        arrays[key+'_status']=np.array([r['status'] for r in slots.trace],dtype='<U12')
        if mode!='local':
            arrays[row['fixed_trace']+'_head']=f.w
        info['paths'][key]=row
        print(size,key,row['accepted'],row['fixed'],round(row['joint_norm'],6),row['file_bytes'],flush=True)
    for radius in (1,4):
        for mode in ('fixed','hybrid','local'):
            f,slots=solve(mode,radius,N if mode!='fixed' else 0,x,h,w,y)
            prefix=mode+str(radius)
            info['decisions'][prefix]=dict(fixed=f.trace,counts=dict(Counter(v['status'] for v in f.trace)))
            if mode=='fixed':
                record(prefix,mode,radius,f,slots)
                continue
            record(prefix+'_160',mode,radius,f,slots)
            capacities=[('128',128)]
            if mode=='hybrid':
                capacities.append(('equal',(CAP_BYTES-HEADER_BYTES-w.nbytes)//SLOT.itemsize))
            for label,cap in capacities:
                short=Slots(x,h,f.w,w,y,f.accept,cap,radius)
                for q in slots.trace:
                    short.attempt(q['index'])
                check(short.accept==slots.accept[:cap],'capacity prefix')
                record(prefix+'_'+label,mode,radius,f,short)
    dest=out/(size+'.npz')
    with dest.open('xb') as file:
        np.savez_compressed(file,**arrays)
    info['archive']=sha(dest.read_bytes())
    with (out/(size+'.json')).open('x') as file:
        print(json.dumps(info,indent=2,sort_keys=True,allow_nan=False),file=file)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cache',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('profiles',nargs='*')
    args=ap.parse_args()
    args.out.mkdir(exist_ok=True)
    for size in args.profiles or ARTIFACTS:
        trial(size,args.cache,args.out)
