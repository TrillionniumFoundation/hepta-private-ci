"""Native metric writes which provably change only example-dependent temperature."""
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

from metric_edit import SEEDS, admitted, digest, dump, fp32_integer_units, positive_root, read_member, unit_rows


def coordinates(x,t,w):
    root = positive_root(w@w.T)
    a, b = unit_rows(x@root), unit_rows(t@root)
    _, singular, vt=np.linalg.svd(b, full_matrices=True)
    rank = int((singular > 1e-10*singular[0]).sum())
    u=vt[rank:].T
    delta=root@u@u.T@np.linalg.solve(root,w)
    return a@u, 12*a@b.T, delta, rank


def fit(args,core,pins,archives):
    args.output.mkdir(exist_ok=False)
    results,weights={},{}
    for s in SEEDS:
        start=time.perf_counter()
        p=args.inputs/archives[str(s)]['file']
        if digest(p.read_bytes())!=archives[str(s)]['sha256']:
            raise ValueError('archive digest')
        d=read_member(p,s,'basis.npz',pins)
        x,t,w,dev=[d[k].astype(float) for k in ('train','text','W0','dev')]
        y,dy=d['train_y'],d['dev_y']
        projected,z,delta,rank=coordinates(x,t,w)
        i,j=np.triu_indices(projected.shape[1])
        old=projected[y>=36]
        design=old[:,i]*old[:,j]*np.where(i==j,1.,np.sqrt(2.))
        singular=np.linalg.svd(design,compute_uv=False)
        mass=np.sum(projected**2,axis=1,keepdims=True)
        radius=.19999*np.linalg.norm(w)/np.linalg.norm(delta)
        candidates=np.unique(np.r_[np.linspace(max(-1+1e-6,-radius),radius,81),0.])
        base=core.metrics(z,y)
        grid=[]
        for beta in candidates:
            scale=np.sqrt(1+(2*beta+beta*beta)*mass)
            m=core.metrics(z/scale,y)
            if m["old"]["nll"] <= base["old"]["nll"]+.1+1e-12:
                grid.append((m["new"]["nll"],abs(beta),beta))
        beta=float(min(grid)[2])
        pi=fp32_integer_units(w)
        choices=[(str(c),(w+c*beta*delta).astype(np.float32)) for c in (0.,.25,.5,1.)]
        choices=[(label,value) for label,value in choices if admitted(value,pi)]
        selected,dev_result=core.choose(dev,t,dy,w,choices)
        weights[str(s)]=selected
        results[str(s)]={"train_s":time.perf_counter()-start,"text_rank":rank,"protected_train_rows":len(old),
                         "design_columns":len(i),"design_singular_min":float(singular[-1]),
                         "design_singular_max":float(singular[0]),"design_condition":float(singular[0]/singular[-1]),
                         "design_ranks":{str(tol):int((singular>tol*singular[0]).sum()) for tol in (1e-6,1e-8,1e-10,1e-12)},
                         "minimum_parent_score_range":float(np.min(np.ptp(z[y>=36],axis=1))),
                         "beta_train":beta,"radius_max_beta":float(radius),"dev":dev_result}
    np.savez_compressed(args.output/'calibration_heads.npz',**weights)
    dump(args.output/'calibration_seal.json',{'fit':results,'source':digest(Path(__file__).read_bytes()),
         'weights':digest((args.output/'calibration_heads.npz').read_bytes())})


def confirm(args,core,pins,archives):
    seal=json.loads((args.output/'calibration_seal.json').read_text())
    path=args.output/'calibration_heads.npz'
    if digest(path.read_bytes())!=seal['weights'] or digest(Path(__file__).read_bytes())!=seal['source']:
        raise ValueError('seal mismatch')
    rows={}
    with np.load(path,allow_pickle=False) as weights:
        for s in SEEDS:
            p=args.inputs/archives[str(s)]['file']
            w=read_member(p,s,'basis.npz',pins)['W0'].astype(float)
            d=read_member(p,s,'held.npz',pins)
            x,t=d['held'].astype(float),d['text'].astype(float)
            y=d['held_y']
            fit=seal['fit'][str(s)]
            dev=fit['dev']
            beta=fit['beta_train']*float(dev['name'])
            proj,z,_,_=coordinates(x,t,w)
            predicted=z/np.sqrt(1+(2*beta+beta*beta)*np.sum(proj**2,axis=1,keepdims=True))
            actual=core.scores(x,t,weights[str(s)].astype(float))
            m,p0=core.metrics(actual,y),core.metrics(z,y)
            rows[str(s)]={'beta_deployed':beta,'target_gain':p0['new']['nll']-m['new']['nll'],
                          'protected_nll_change':m['old']['nll']-p0['old']['nll'],
                          'top1_changes':int(np.count_nonzero(z.argmax(1)!=actual.argmax(1))),
                          'rows_any_rank_change':int(np.count_nonzero(np.any(z.argsort(axis=1)!=actual.argsort(axis=1),axis=1))),
                          'max_deployed_score_error_vs_scalar':float(np.max(np.abs(actual-predicted))),
                          'quality_pass_dev':dev['candidates'][dev['index']]['quality_pass'],
                          'quality_pass_held':core.quality_pass(m,p0),'metrics':m,'parent':p0}
    dump(args.output/'calibration_held.json',{'seal_sha256':digest((args.output/'calibration_seal.json').read_bytes()),'rows':rows})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=('fit','confirm'))
    p.add_argument('--upstream',type=Path,required=True)
    p.add_argument('--inputs',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    sys.path.insert(0,str(args.upstream.resolve()))
    import core
    pins=json.loads((args.upstream/'ROUND2_PROTOCOL.json').read_text())
    archives=json.loads((args.upstream/'INPUT_SOURCES.json').read_text())
    (fit if args.mode=='fit' else confirm)(args,core,pins,archives)
