"""Exact targeted adaptation on frozen HCSN video features with independent old-function checks."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.linalg import null_space
import torch

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
try:
    from encoder import Boundary,Encoder,SEEDS,predict,tensor_data
except ImportError:
    from mosi_model import Boundary,Encoder,SEEDS,predict,tensor_data

METHODS=('none','bias','ridge','null8','low_curvature','trust_full')
ALPHAS=(.01,.1,1.,10.)
BOUND=.15


def score_delta(x,r,alpha,eigen,budget):
    # Woodbury in the support dimension keeps even one- or four-label edits well conditioned.
    def solve(eta):
        dinv=1/(alpha+eta*eigen)
        left=dinv[:,None]*x.T
        return left@np.linalg.solve(x@left+len(x)*np.eye(len(x)),r)
    delta=solve(0.)
    if budget is None or float((eigen*delta)@delta)<=budget**2:return delta
    lo,hi=0.,1.
    while float((eigen*solve(hi))@solve(hi))>budget**2:hi*=4.
    for _ in range(36):
        mid=(lo+hi)/2;u=solve(mid)
        if (eigen*u)@u>budget**2:lo=mid
        else:hi=mid
    return solve(hi)


def fingerprint(name):
    return hashlib.sha256(name.encode()).hexdigest()


def features(panel,price,out):
    start=time.perf_counter();torch.set_num_threads(1)
    raw=np.load(panel);x=tensor_data(raw)
    output={'y':raw['y'].astype('f8'),'videos':raw['videos'],'keys':raw['keys'],'partition':raw['partition']}
    for seed in SEEDS:
        network=Encoder('finance',Boundary(json.loads(price.read_bytes())))
        network.load_state_dict(torch.load(out/f'finance-{seed}.pt',weights_only=True))
        captured=[]
        hook=network.head.register_forward_pre_hook(lambda module,inp:captured.append(inp[0].detach().numpy().copy()))
        before=predict(network,x,np.arange(len(output['y'])));hook.remove()
        h=np.c_[np.concatenate(captured).astype('f8'),np.ones(len(before))]
        orig=np.r_[network.head.weight.detach().numpy().ravel(),network.head.bias.detach().numpy()].astype('f8')
        assert np.max(abs(h@orig-before))<1e-6
        output['h'+str(seed)]=h;output['parent'+str(seed)]=h@orig
    np.savez_compressed(out/'adapt_features.npz',**output)
    return time.perf_counter()-start


def project(h,old,anchors):
    covariance=h[old].T@h[old]/len(old)
    vals,u=np.linalg.eigh(covariance);vals=np.maximum(vals,0)
    dims=h.shape[1];bias=np.eye(dims)[:,-1:]
    return {'bias':(bias,np.zeros(1),None),'ridge':(np.eye(dims),np.zeros(dims),None),
            'null8':(null_space(h[anchors]),None,None),'low_curvature':(u[:,:32],vals[:32],BOUND),
            'trust_full':(u,vals,BOUND)}


def run(panel,price,out,stage):
    prep=0.
    if stage=='fit':prep=features(panel,price,out)
    with np.load(out/'adapt_features.npz') as d:
        y=d['y'];videos=d['videos'];keys=d['keys'];parts=d['partition']
        video_set=sorted(set(videos[parts==0]),key=fingerprint)
        old=(np.isin(videos,video_set[:40]));old_eval=np.isin(videos,video_set[40:])
        anchors=sorted(np.flatnonzero(old),key=lambda i:fingerprint(str(keys[i])))[:8]
        selected_videos=sorted(set(videos[parts==(1 if stage=='fit' else 2)]))
        if stage=='test':sealed=json.loads((out/'adapt.dev.json').read_bytes())['selected']
        rows=[];setup=0.;timings={m:[] for m in METHODS}
        for seed in SEEDS:
            h=d['h'+str(seed)];parent=d['parent'+str(seed)]
            t=time.perf_counter();maps=project(h,old,anchors)
            old_eval_cov=h[old_eval].T@h[old_eval]/np.count_nonzero(old_eval)
            setup+=time.perf_counter()-t
            for vid in selected_videos:
                group=np.flatnonzero(videos==vid)
                for m in (1,4):
                    if len(group)<=m:continue
                    for sample in range(4):
                        salt=int(fingerprint(vid+'|'+str(m)+'|'+str(sample))[:15],16)
                        take=np.random.default_rng(salt).choice(group,size=m,replace=False)
                        tail=np.setdiff1d(group,take);target=y[take]-parent[take]
                        for name in METHODS:
                            qs=(0.,) if name=='none' else ALPHAS
                            if stage=='test':qs=(sealed[name+'-'+str(m)]['alpha'],)
                            for alpha in qs:
                                now=time.perf_counter()
                                if name=='none':change=np.zeros(h.shape[1])
                                else:
                                    basis,ev,budget=maps[name]
                                    if ev is None:ev=np.zeros(basis.shape[1])
                                    local=score_delta(h[take]@basis,target,alpha,ev,budget)
                                    change=basis@local
                                timings[name].append(time.perf_counter()-now)
                                residual=h[tail]@change+parent[tail]-y[tail]
                                rows.append((name,seed,vid,m,sample,alpha,float(np.mean(abs(residual))),
                                    float(np.sqrt(max(0,change@old_eval_cov@change))),float(np.max(abs(h[anchors]@change)))))
    def summarize(rr):
        a=np.array([[r[6],r[7],r[8]] for r in rr])
        return dict(new_mae=float(a[:,0].mean()),old_rms=float(a[:,1].mean()),old_anchor_max=float(a[:,2].max()),edits=len(rr))
    chosen={};byvideo={}
    for name in METHODS:
        for m in (1,4):
            k=name+'-'+str(m);rr=[r for r in rows if r[0]==name and r[3]==m]
            options=[dict(alpha=a,**summarize([r for r in rr if r[5]==a])) for a in sorted(set(r[5] for r in rr))]
            eligible=[o for o in options if o['old_rms']<=BOUND+1e-10]
            best=min(eligible,key=lambda o:o['new_mae']) if eligible else min(options,key=lambda o:o['old_rms'])
            chosen[k]=dict(**best,old_gate=bool(eligible),candidates=options)
            rv=[r for r in rr if r[5]==best['alpha']]
            byvideo[k]={v:summarize([r for r in rv if r[2]==v]) for v in sorted(set(r[2] for r in rv))}
    b={};rng=np.random.default_rng(81306)
    for k,vals in byvideo.items():
        base=byvideo['none-'+k.split('-')[-1]]
        dif=np.array([z['new_mae']-base[v]['new_mae'] for v,z in vals.items()])
        indices=rng.integers(0,len(dif),size=(5000,len(dif)))
        b[k]=dict(delta=float(dif.mean()),paired_video_95=np.quantile(dif[indices].mean(1),[.025,.975]).tolist())
    report=dict(stage=stage,selected=chosen,byvideo=byvideo,contrasts=b,precomputed_all_features_seconds=prep,
        three_parent_curvature_and_basis_seconds=setup,update_only_median_ms={k:1000*float(np.median(v)) for k,v in timings.items()},
        old_reference_videos=40,old_eval_videos=12,split_video_count=len(selected_videos))
    (out/('adapt.dev.json' if stage=='fit' else 'adapt.test.json')).write_text(json.dumps(report,indent=2)+'\n')
    print(stage,{k:[round(v['new_mae'],5),round(v['old_rms'],5)] for k,v in chosen.items()},flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for arg in ['panel','price','out']:p.add_argument(arg,type=Path)
    p.add_argument('stage',choices=['fit','test']);run(**vars(p.parse_args()))
