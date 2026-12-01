"""Frozen He-Xiong and matched generic recurrent features for Flickr8k."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
import scipy
from scipy.interpolate import CubicSpline
from scipy.special import expit
from he_xiong_reference import RolloverCell
from linear_cca import PAIRS,PANEL,SEEDS,SOURCE,fit,inputs,rank


ARMS=("native","dormant","smooth")
WIDTH=16
NGRID=2048


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Prices:
    def __init__(self):
        self.cell=c=RolloverCell()
        self.debt_free=c.amortized+c.terminal
        self.units=np.array([c.equity(1.),self.debt_free-c.bond(0.)])
        knots=np.linspace(0.,1.5,NGRID+1)
        self.spline=CubicSpline(knots,self.exact(knots)/self.units,axis=0).c
        self.grid=knots

    def exact(self,x):
        return np.array([(self.cell.equity(t),self.debt_free-self.cell.bond(t)) for t in x])

    def cached(self,x):
        xp=np.clip(x,0,1.5)
        i=np.minimum(np.floor(xp*(NGRID/1.5)).astype(np.int32),NGRID-1)
        rem=xp-self.grid[i]
        c=self.spline
        return tuple(((c[0,i,j]*rem+c[1,i,j])*rem+c[2,i,j])*rem+c[3,i,j] for j in [0,1])

    def verify(self):
        rng=np.random.default_rng(49187)
        x=np.r_[(self.grid[:-1]+self.grid[1:])/2,rng.uniform(0,1.5,1024),[-.6,-.12,0.,1.,1.5]]
        approx=np.column_stack(self.cached(x)); exact=self.exact(x)
        d=abs(exact-self.units*approx)
        assert np.max(d)<1e-7
        return dict(boundary=self.cell.boundary,unit_values=self.units.tolist(),probes=len(x),
                    max_abs_error_in_original_units=d.max(axis=0).tolist(),
                    max_abs_error_on_normalized_channels=(d/self.units).max(axis=0).tolist())


def prepare(v,n,seed,j):
    frames=v[:n].reshape(n,8,-1)
    mu=frames.mean(axis=(0,1))
    sd=frames.std(axis=(0,1)).clip(1e-4)
    rng=np.random.default_rng(np.random.SeedSequence([seed,j,98113]))
    w=rng.normal(0,1/np.sqrt(frames.shape[-1]),(frames.shape[-1],WIDTH))
    return mu,sd,w


def project(v,weights):
    mu,sd,w=weights
    frames=v.reshape(len(v),8,-1)
    return ((frames-mu)/sd) @ w


def features(z,arm,prices):
    prev=np.full((len(z),WIDTH),.30)
    stream=np.empty_like(z)
    hits=0
    clipped=0
    for t in range(8):
        raw=.65*prev+.35*(.30+.80*np.tanh(z[:,t,:]))
        m=np.clip(raw,-.6,1.5)
        hits+=int(np.count_nonzero(m<=0))
        clipped+=int(np.count_nonzero(raw!=m))
        if arm=="native":
            a,b=prices.cached(m)
            prev=m+.15*(a-b)
        elif arm=="smooth":
            a=(np.logaddexp(0,4*m)-np.log(2))/(np.logaddexp(0,4)-np.log(2))
            b=2*expit(-4*m)
            prev=m+.15*(a-b)
        else:
            prev=m
        stream[:,t,:]=prev
    return stream.reshape(len(z),-1),dict(wall_count=hits,clipped=clipped,total=z.size)


def training(views,prices,dest):
    n=[6000,30000,30000]
    pictures=np.repeat(np.arange(6000),5)
    clips=np.arange(30000)
    ids=[pictures,clips,clips]
    info={}
    for seed in SEEDS:
        tick=perf_counter()
        maps=[prepare(v,size,seed,j) for j,(v,size) in enumerate(zip(views,n))]
        z=[project(v[:size],w) for v,size,w in zip(views,n,maps)]
        projection_time=perf_counter()-tick
        for arm in ARMS:
            started=perf_counter()
            signals=[features(a,arm,prices) for a in z]
            feature_time=perf_counter()-started
            means,cs,cca_time=fit([v for v,_ in signals],ids)
            params={}
            for j,(tr,m,c) in enumerate(zip(maps,means,cs)):
                for name,value in zip(("input_mean","input_scale","projection"),tr):
                    params[f"{name}_{j}"]=value
                params[f"cca_mean_{j}"]=m
                params[f"cca_coef_{j}"]=c
            path=dest/f"weights-{seed}-{arm}.npz"
            write_started=perf_counter()
            np.savez_compressed(path,**params)
            info[f"{seed}-{arm}"]=dict(projection_seconds=projection_time,feature_seconds=feature_time,
                                       cca_seconds=cca_time,complete_fit_seconds=projection_time+feature_time+cca_time,
                                       weight_write_seconds=perf_counter()-write_started,weight_sha256=sha(path),
                                       train_wall=[v for _,v in signals])
            del signals
    return info


def test(views,prices,dest,trained):
    counts=[(7000,8000),(35000,40000),(35000,40000)]
    all_scores={}
    for seed in SEEDS:
        for arm in ARMS:
            key=f"{seed}-{arm}"
            path=dest/f"weights-{key}.npz"
            assert sha(path)==trained[key]["weight_sha256"]
            tick=perf_counter()
            enc=[]; stats=[]
            with np.load(path,allow_pickle=False) as p:
                for j,(v,(start,end)) in enumerate(zip(views,counts)):
                    z=project(v[start:end],(p[f"input_mean_{j}"],p[f"input_scale_{j}"],p[f"projection_{j}"]))
                    f,stats_j=features(z,arm,prices)
                    a=(f-p[f"cca_mean_{j}"]) @ p[f"cca_coef_{j}"]
                    a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-12)
                    enc.append(a.astype(np.float32));stats.append(stats_j)
            embed=perf_counter()-tick
            tick=perf_counter()
            raw={role:rank(enc[i],enc[j],role,1000) for role,i,j in PAIRS}
            score_seconds=perf_counter()-tick
            summary={role:row.mean(0).tolist() for role,row in raw.items()}
            ap=dest/f"held-{key}.npz"
            np.savez_compressed(ap,**raw)
            trained[key].update(held=summary,aggregate=np.mean(list(summary.values()),0).tolist(),
                                held_embedding_seconds=embed,score_seconds=score_seconds,held_wall=stats,
                                held_sha256=sha(ap))
            all_scores[key]=np.mean(list(raw.values()),axis=0)
            print(key,trained[key]["aggregate"],flush=True)
    return all_scores


def compare(scores):
    boot=np.random.default_rng(72631).multinomial(1000,np.full(1000,.001),size=20000)/1000
    out={}
    for other in ["dormant","smooth"]:
        delta=np.mean([scores[f"{s}-native"]-scores[f"{s}-{other}"] for s in SEEDS],axis=0)
        out[f"native_minus_{other}"]=dict(point=delta.mean(0).tolist(),
                                         marginal_95=np.quantile(boot @ delta,[.025,.975],axis=0).tolist())
    return out


def main():
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args();dest=args.output;dest.mkdir(exist_ok=True,parents=True)
    origin=perf_counter()
    views=inputs(args.source); decode=perf_counter()-origin
    tick=perf_counter()
    prices=Prices(); cache=perf_counter()-tick
    validation=prices.verify()
    info=training(views,prices,dest)
    lock=dict(source=SOURCE,panel=PANEL,seed=list(SEEDS),train_ids=[0,5999],caption_ids=[0,29999],
              pricing=validation,weight_hashes={k:s["weight_sha256"] for k,s in info.items()})
    (dest/"training_seal.json").write_text(json.dumps(lock,indent=2)+"\n")
    scores=test(views,prices,dest,info)
    res=dict(source=SOURCE,panel=PANEL,cpu_affinity=sorted(os.sched_getaffinity(0)),numpy=np.__version__,
             scipy=scipy.__version__,platform=platform.platform(),python=platform.python_version(),
             decode_s=decode,price_cache_construction_s=cache,price_check=validation,
             raw_widths=[v.shape[1] for v in views],recurrent_width=WIDTH,embedding_width=16,
             parameter_count_readout=3*8*WIDTH*16,runs=info,paired=compare(scores),end_to_end_s=perf_counter()-origin,
             training_seal_sha256=sha(dest/"training_seal.json"))
    (dest/"results.json").write_text(json.dumps(res,indent=2)+"\n")
    print("complete",res["end_to_end_s"],flush=True)


if __name__=="__main__":
    main()
