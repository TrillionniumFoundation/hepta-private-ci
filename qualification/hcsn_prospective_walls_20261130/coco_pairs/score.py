"""Score the frozen 12 checkpoints and a train-pair CCA on every held caption."""
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
from scipy.linalg import cholesky,solve_triangular,svd
import torch
from binding import binding,validate,digest
from fit import ARMS,SEEDS,Pair,collate,embed,jsonify,scores

ROOT=Path(__file__).parent


def cca(images,captions,owners,vocab):
    a=images.reshape(len(images),-1).astype(float)
    counts=np.zeros((len(captions),vocab+2),dtype=np.float64)
    idx,tid=np.nonzero(captions);np.add.at(counts,(idx,captions[idx,tid]),1.)
    counts/=np.maximum(counts.sum(1,keepdims=True),1.)
    train=owners<2048; lookup=a[owners[train]];m=lookup.mean(0);u=counts[train].mean(0)
    a-=m;counts-=u;aa=a[owners[train]];bb=counts[train];n=len(aa)
    start=time.perf_counter();ca=aa.T@aa/n;cb=bb.T@bb/n;ca.flat[::len(ca)+1]+=.1;cb.flat[::len(cb)+1]+=.1
    la=cholesky(ca,lower=True);lb=cholesky(cb,lower=True);cross=solve_triangular(la,aa.T@bb/n,lower=True);cross=solve_triangular(lb,cross.T,lower=True).T
    left,s,right=svd(cross,full_matrices=False,lapack_driver='gesdd');wi=solve_triangular(la.T,left[:,:32]);wt=solve_triangular(lb.T,right[:32].T)
    elapsed=time.perf_counter()-start;project=lambda x,w:(lambda z:z/np.maximum(np.linalg.norm(z,axis=1,keepdims=True),1e-12))(x@w)
    result={}
    for label,lo,hi in [('dev',2048,2304),('held',2304,2816)]:
        part=(owners>=lo)&(owners<hi);result[label]=jsonify(scores(project(a[lo:hi],wi),project(counts[part],wt),owners[part]-lo))
    result.update(linear_algebra_seconds=elapsed,typical_correlations=s[:32].tolist());return result


def chance(owners):
    sizes=np.bincount(owners);n=len(sizes);m=len(owners);im=[];text=[]
    for k in (1,5,10):
        im.append(float(np.mean([1.-math.prod((m-p-j)/(m-j) for j in range(k)) for p in sizes])));text.append(k/n)
    return dict(image_to_text=im,text_to_image=text,mean=(.5*(np.array(im)+text)).tolist())


if __name__=='__main__':
    torch.set_num_threads(1);directory=ROOT/'working';expected=binding();meta=json.loads((ROOT/'source.json').read_text());quotes=json.loads((ROOT/'quotes.json').read_text());arms={}
    for seed in SEEDS:
        for arm in ARMS:
            key=f'{arm}-{seed}';arms[key]=validate(directory/key,arm,seed,expected)
    (ROOT/'training_seal.json').write_text(json.dumps(arms,indent=2)+'\n')
    if digest(directory/'cohort.npz')!=expected['cohort_sha256']:raise ValueError('full cohort changed')
    data=np.load(directory/'cohort.npz');img,cap,own=collate(data,torch.device('cpu'));output=dict(cohort=meta,rows={},chance=chance(own[own>=2304]-2304))
    output['cca']=cca(data['images'],data['captions'],own,meta['vocab'])
    per={'cca':np.array(output['cca']['held'].pop('per_image'))};output['cca']['dev'].pop('per_image')
    for key,seal in arms.items():
        model=Pair(seal['arm'],meta['vocab'],quotes);model.load_state_dict(torch.load(directory/key/'selected.pt',weights_only=True,map_location='cpu'))
        result=jsonify(embed(model,img,cap,own,2304,2816));per[key]=np.asarray(result.pop('per_image'));output['rows'][key]=result
    rng=np.random.default_rng(4781);indices=rng.integers(512,size=(2500,512));output['contrasts']={}
    for arm in ('price_off','lif','transformer','cca'):
        paired=np.mean([per[f'price-{s}'] - per[f'{arm}-{s}' if arm!='cca' else 'cca'] for s in SEEDS],axis=0)
        output['contrasts']['price_minus_'+arm]=dict(mean=paired.mean(0).tolist(),descriptive_image_bootstrap_95=np.quantile(paired[indices].mean(1),[.025,.975],axis=0).T.tolist())
    np.savez_compressed(ROOT/'held_per_image.npz',**per);(ROOT/'results.json').write_text(json.dumps(output,indent=2)+'\n')
