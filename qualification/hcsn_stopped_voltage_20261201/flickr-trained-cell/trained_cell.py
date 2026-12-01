"""Training-only task-supervised frame directions followed by a native recurrent cell."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np
import scipy

sibling=Path(__file__).resolve().parents[1]/"flickr-direct-cell"
if sibling.exists():
    sys.path.insert(0,str(sibling))
from direct_cell import ARMS,Prices,WIDTH,features,sha
from linear_cca import PAIRS,PANEL,SEEDS,SOURCE,fit,inputs,rank


ALL_ARMS=(*ARMS,"skip")
TRAIN=[6000,30000,30000]
TEST=[(7000,8000),(35000,40000),(35000,40000)]


def joined_ids():
    clips=np.arange(30000)
    return [np.repeat(np.arange(6000),5),clips,clips]


def frame_contributions(v,mean,W,rotation):
    maps=W @ rotation
    frames=(v-mean).reshape(len(v),8,-1)
    kl=maps.reshape(8,-1,WIDTH)
    axis=np.einsum("ntd,tdk->ntk",frames,kl,optimize=True)
    skip=axis.sum(axis=1)
    direct=(v-mean) @ maps
    err=np.max(abs(skip-direct))
    assert err<1e-9
    return axis,skip.astype("f4"),float(err)


def packet(x,residual,scale,arm,prices):
    if arm=="skip":
        return residual,{}
    stream,wall=features(x/scale,arm,prices)
    return np.column_stack((residual,stream.astype("f4"))),wall


def stage1(views,output):
    start=perf_counter()
    means,W,_=fit(views,joined_ids())
    stacked=np.vstack(W)
    signs=np.where(stacked[np.argmax(abs(stacked),axis=0),np.arange(WIDTH)]>=0,1.,-1.)
    W=[v*signs for v in W]
    out={}
    for i,(mu,wi) in enumerate(zip(means,W)):
        out[f"mean_{i}"]=mu
        out[f"map_{i}"]=wi
    saved=output/"stage1.npz"
    np.savez_compressed(saved,**out)
    return means,W,dict(seconds=perf_counter()-start,weights_sha256=sha(saved),parameters=sum(i.size for i in W))


def fit_all(views,prices,path):
    ids=joined_ids()
    means,W,stage1_info=stage1(views,path)
    runs={}
    for seed in SEEDS:
        Q,R=np.linalg.qr(np.random.default_rng(np.random.SeedSequence([seed,55369])).normal(size=(WIDTH,WIDTH)))
        Q*=np.where(np.diag(R)>=0,1.,-1.)
        begin=perf_counter()
        z=[frame_contributions(v[:n],mu,ww,Q) for v,n,mu,ww in zip(views,TRAIN,means,W)]
        scales=[np.maximum(np.sqrt(np.mean(frames**2,axis=(0,1))),1e-6) for frames,_,_ in z]
        transform_s=perf_counter()-begin
        for arm in ALL_ARMS:
            tick=perf_counter()
            outputs=[packet(x,s,scale,arm,prices) for (x,s,_),scale in zip(z,scales)]
            features_s=perf_counter()-tick
            # fit uses float64 arrays as required by the preserved baseline protocol.
            tick=perf_counter()
            m,c,_=fit([a.astype(np.float64) for a,_ in outputs],ids)
            fit_s=perf_counter()-tick
            par=dict(rotation=Q)
            for j in range(3):
                par[f"rms_{j}"]=scales[j]
                par[f"head_mean_{j}"]=m[j]
                par[f"head_coef_{j}"]=c[j]
            target=path/f"weights-{seed}-{arm}.npz"
            np.savez_compressed(target,**par)
            runs[f"{seed}-{arm}"]=dict(weight_sha256=sha(target),frame_transform_s=transform_s,
                train_features_s=features_s,second_stage_fit_s=fit_s,
                complete_fit_s=stage1_info["seconds"]+transform_s+features_s+fit_s,
                learned_stage2_weights=sum(a.size for a in c),
                max_train_skip_reconstruction_error=max(k[2] for k in z),
                train_wall=[w for _,w in outputs])
            del outputs
    seal=dict(source=SOURCE,panel=PANEL,seeds=list(SEEDS),pairs=30000,photos=6000,
              stage1=stage1_info["weights_sha256"],fitted={k:r["weight_sha256"] for k,r in runs.items()})
    (path/"training_seal.json").write_text(json.dumps(seal,indent=2)+"\n")
    return runs,stage1_info


def execute_test(views,path,prices,runs,stage1_info):
    seal=json.loads((path/"training_seal.json").read_text())
    assert sha(path/"stage1.npz")==stage1_info["weights_sha256"]==seal["stage1"]
    all_scores={}
    with np.load(path/"stage1.npz") as p:
        means=[p[f"mean_{j}"] for j in range(3)]
        W=[p[f"map_{j}"] for j in range(3)]
    for seed in SEEDS:
        for arm in ALL_ARMS:
            key=f"{seed}-{arm}"
            weights=path/f"weights-{key}.npz"
            assert sha(weights)==seal["fitted"][key]
            fs=[];zs=[];walls=[]
            started=perf_counter()
            with np.load(weights) as p:
                for j,(v,(lo,hi)) in enumerate(zip(views,TEST)):
                    x,s,_=frame_contributions(v[lo:hi],means[j],W[j],p["rotation"])
                    f,wall=packet(x,s,p[f"rms_{j}"],arm,prices)
                    embed=(f-p[f"head_mean_{j}"]) @ p[f"head_coef_{j}"]
                    fs.append(f)
                    zs.append((embed/np.maximum(np.linalg.norm(embed,axis=1,keepdims=True),1e-12)).astype("f4"))
                    walls.append(wall)
            embed_s=perf_counter()-started
            tick=perf_counter()
            arrays={r:rank(zs[i],zs[j],r,1000) for r,i,j in PAIRS}
            score_s=perf_counter()-tick
            app={}
            for tag,fields in [("f",dict(zip(["image","speech","text"],fs))),("z",dict(zip(["image","speech","text"],zs))),("held",arrays)]:
                dest=path/f"{tag}-{key}.npz"
                np.savez_compressed(dest,**fields)
                app[tag+"_sha256"]=sha(dest)
            per_role={r:a.mean(0).tolist() for r,a in arrays.items()}
            runs[key].update(**app,held=per_role,aggregate=np.mean(list(per_role.values()),0).tolist(),
                             embed_s=embed_s,score_s=score_s,held_wall=walls)
            all_scores[key]=np.mean(list(arrays.values()),axis=0)
            print(key,runs[key]["aggregate"],flush=True)
    return all_scores


def compare(scores):
    B=np.random.default_rng(69003).multinomial(1000,np.full(1000,.001),size=20000)/1000
    return {other:summary(scores,B,other) for other in ("dormant","smooth","skip")}


def summary(scores,B,other):
    delta=np.mean([scores[f"{s}-native"]-scores[f"{s}-{other}"] for s in SEEDS],axis=0)
    return dict(mean=delta.mean(0).tolist(),marginal_95=np.quantile(B @ delta,[.025,.975],axis=0).tolist())


def main(source,path):
    path.mkdir(parents=True,exist_ok=True)
    start=perf_counter()
    views=inputs(source)
    decode=perf_counter()-start
    tick=perf_counter()
    prices=Prices()
    cache=perf_counter()-tick
    check=prices.verify()
    runs,stage1_info=fit_all(views,prices,path)
    scores=execute_test(views,path,prices,runs,stage1_info)
    result=dict(source=SOURCE,panel=PANEL,training_seal_sha256=sha(path/"training_seal.json"),
                source_cpu_affinity=sorted(os.sched_getaffinity(0)),numpy=np.__version__,scipy=scipy.__version__,
                platform=platform.platform(),processor=platform.processor(),decoded_s=decode,cache_s=cache,price_check=check,
                stage1=stage1_info,runs=runs,paired_native_minus=compare(scores),all_in_wall_s=perf_counter()-start)
    (path/"results.json").write_text(json.dumps(result,indent=2)+"\n")
    print("complete",result["all_in_wall_s"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    opts=p.parse_args();main(opts.source,opts.output)
