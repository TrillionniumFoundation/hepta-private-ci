"""Post-hoc prefix sweep. Ground truth is used for measurement only."""
from pathlib import Path
import json,sys
from itertools import product
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from rehearsal import evaluate as R
from knowledge_distill.compress import compress,quant,D,MODES,need
from orbit_field import select_child as S
from sensor_tiers.scan import data_panels


def votes(root,panels):
    full,ids,_,_=compress(root)
    keys=json.loads((HERE/'CHILDREN.json').read_text())
    need(R.E.run(root)==keys)
    records=[r for rows,_ in panels for r in rows]
    drives=(D.pen(np.stack([r.pen for r in records])/50.-1),
            D.optical(np.stack([r.optical for r in records])),
            D.voice([r.voice for r in records]))
    all_modes=[]
    for mode,u in zip(MODES,drives,strict=True):
        query=quant(D.field(u,'full'))
        extra=keys['result']['guarded'][mode]['add']
        all_modes.append(np.stack([R.E.leaders(R.E.scores(query,*R.E.table(full[mode],ids[mode],extra[:j])))
                                   for j in range(len(extra)+1)]))
    return all_modes


def grade(v,meta):
    truth=np.array([m[0] for m in meta])
    results=[]
    for ctl in S.CONTROLS:
        order=S.placement(meta,ctl)
        heads=[z[:,order[m]] for z,m in zip(v,MODES,strict=True)]
        pen=heads[0][:,None,:]
        image=heads[1][None,:,:]
        sound=heads[2][0]
        yes=(pen==sound)&(image==sound)&(sound>=0)
        good=yes.copy()
        for mode in MODES:
            good&=truth[order[mode]]==sound
        results.append((good.sum(-1),(yes&~good).sum(-1)))
    a=results[0][0]
    h=np.stack([b for _,b in results],axis=2)
    s=np.stack(np.broadcast_arrays((v[0]==truth).sum(1)[:,None],(v[1]==truth).sum(1)[None,:],
                     np.full(a.shape,int(np.sum(v[2][0]==truth)))),axis=2)
    ok=(a>a[0,0])&(h<=h[0,0]).all(-1)&(s>=s[0,0]).all(-1)
    return a,h,s,ok


def run(data,root):
    panels,_=data_panels(data)
    Z=votes(root,panels)
    src=json.loads((HERE/'RESULTS.json').read_text())['results']
    detail=[]
    b=0
    for k,(_,meta) in enumerate(panels):
        v=[z[:,b:b+len(meta)] for z in Z]
        b+=len(meta)
        a,h,s,ok=grade(v,meta)
        for i,name in ((0,'parent'),(-1,'guarded')):
            prev=src[name]['panels'][k]['scores']
            need(a[i,i]==prev['aligned'] and h[i,i].tolist()==[prev['controls'][c]['harm'] for c in S.CONTROLS])
            need(s[i,i].tolist()==[prev['sensors'][m] for m in MODES])
        detail.append((a,h,s,ok))
    combined=np.stack([z[-1] for z in detail])
    good=combined.all(0)
    aligned=np.stack([z[0] for z in detail])
    harms=np.stack([z[1] for z in detail])
    metrics={}
    corners={'parent':(0,0),'both':(-1,-1),'pen_only':(-1,0),'optical_only':(0,-1)}
    for name,(i,j) in corners.items():
        metrics[name]=[dict(aligned=int(a[i,j]),harms=h[i,j].tolist(),sensors=s[i,j].tolist(),
                            passed=bool(ok[i,j])) for a,h,s,ok in detail]
    return dict(shape=list(good.shape),number=int(good.size),passed=np.argwhere(good).tolist(),
                pass_counts=combined.sum((1,2)).tolist(),corners=metrics,aligned=aligned.tolist(),
                total_harms=harms.sum(-1).tolist(),
                improves_all_aligned=int((aligned>aligned[:,0,0][:,None,None]).all(0).sum()),
                all_conflict_counts_nonincreasing=int((harms<=harms[:,0,0,:][:,None,None,:]).all((0,3)).sum()),
                control_order=list(S.CONTROLS),authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),separators=(',',':'),sort_keys=True))
