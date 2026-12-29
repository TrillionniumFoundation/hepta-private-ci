"""Recheck fixed geometry by a dual solve and replay every residual assignment independently."""
import argparse
import json
from pathlib import Path
import math

import numpy as np

from inputs import N,GAMMA,ARTIFACTS,cases,offsets,load,supplied,split,check,TOL


def norm(a):
    return float(np.linalg.norm(a))


def dual(rows,limit,h,y,w,saved):
    # Rebuild each constrained solution without the sequential orthogonal basis.
    x=h['background'].astype(float)
    inverse=np.linalg.solve(x@x.T+len(x)/GAMMA*np.eye(len(x)),x)
    anchor=h['keep'].astype(float)
    accepted=[]
    field=w.copy()
    worst=0.
    gap_errors=[]
    for row in rows:
        i=row['index']
        idx=accepted+[i]
        a=np.vstack((anchor,h['edits'][idx]))
        rhs=np.vstack((np.zeros((len(anchor),8)),y[idx]))
        current=field.astype(float)-w
        op=np.linalg.solve(a@a.T,a)
        base=rhs.T@op
        projected=(current@a.T)@op
        m,s,d=norm(base),norm(base-projected),norm(current-projected)
        worst=max(worst,abs(m-row['required_norm']),abs(s-row['required_step']),
                  abs(d-row['separation']))
        if m>limit:
            status='cumulative'
        elif s>1:
            status='step'
        else:
            g=math.sqrt(limit**2-m*m)+math.sqrt(1-s*s)-d
            gap_errors.append(abs(g-row['gap']))
            status='separation' if g<0 else 'ok'
        check(status==row['status'],'admission geometry')
        if status!='ok':
            continue
        weighted=a-(a@x.T)@inverse
        wish=rhs.T@np.linalg.solve(a@weighted.T,weighted)
        r0=math.sqrt(max(0.,(limit-1e-6)**2-m*m))
        r1=math.sqrt(max(0.,(1-1e-6)**2-s*s))
        safe=base+(current-projected)*(r0/(r0+r1) if r0+r1 else 0.)
        t=row['fraction']
        check(0<=t<=1,'path fraction')
        field=(w+(1-t)*safe+t*wish).astype('f')
        accepted.append(i)
    error=float(abs(field-saved).max())
    check(worst<1e-3 and error<1e-3,'dual replay drift')
    return dict(writes=len(accepted),decisions=len(rows),worst_geometry_difference=worst,
                coefficient_peak=error,largest_gap_difference=max(gap_errors,default=0.))


def residual(pack,path,info,x,h,w,y):
    """Use direct geometric residuals and numeric norms as an independent cross-check."""
    key=info['fixed_trace']
    head=w if info['mode']=='local' else pack[key+'_head']
    fixed=pack[path+'_fixed']
    status=pack[path+'_status']
    active=pack[path+'_ids']
    centres=x['edits'].reshape(N,128).astype(float)
    old=x['keep'].reshape(-1,128).astype(float)
    total=norm(head.astype(float)-w)**2
    ids=[]
    for i,code in enumerate(status,N-len(status)):
        if len(ids)>=info['capacity']:
            check(code=='full','cap exhausted')
            continue
        z=centres[i]
        error=y[i]-(head.astype(float)-w)@h['edits'][i]
        left=(error/(1+z@z)).astype('f')
        extra=(1+z@z)*norm(left.astype(float))**2
        if extra>1 or total+extra>info['radius']**2:
            check(code=='norm','cumulative refusal')
            continue
        check(code=='ok' and np.max(abs(pack[path+'_left'][len(ids)]-left))<1e-7,
              'local coefficient')
        ids.append(i)
        total+=extra
    check(np.array_equal(ids,active),'accepted IDs')
    for j,i in enumerate(active):
        others=np.vstack((old,centres[fixed],np.delete(centres[active],j,axis=0)))
        gap=np.min(np.linalg.norm(others-centres[i],axis=1))
        r=min(math.sqrt(1+centres[i]@centres[i])/16,.49*gap)
        check(abs(float(pack[path+'_radii'][j])-r)<1e-11,'routing radii')
    check(abs(math.sqrt(total)-info['joint_norm'])<1e-6,'residual total')
    return len(status)


def audit(size,directory,cache):
    info=json.loads((directory/(size+'.json')).read_bytes())
    h,_=load(size,cache)
    x=split(cases())
    w=supplied(size).head[20:28]
    y=offsets()
    report=dict(linear={},local={})
    with np.load(directory/(size+'.npz'),allow_pickle=False) as pack:
        for name in ('fixed1','fixed4','hybrid1','hybrid4'):
            limit=math.sqrt(int(name[-1])**2-(.25 if name.startswith('hybrid') else 0))
            report['linear'][name]=dual(info['decisions'][name]['fixed'],limit,h,y,w,pack[name+'_head'])
        for path,item in info['paths'].items():
            report['local'][path]=residual(pack,path,item,x,h,w,y)
            check(item['max_step']<=1 and item['norm_slack']>=0 and
                  max(item['anchor_peak'],item['target_peak'])<=TOL,'reported guards')
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path)
    ap.add_argument('cache',type=Path)
    args=ap.parse_args()
    print(json.dumps({s:audit(s,args.directory,args.cache) for s in ARTIFACTS},
                     sort_keys=True,indent=2,allow_nan=False))
