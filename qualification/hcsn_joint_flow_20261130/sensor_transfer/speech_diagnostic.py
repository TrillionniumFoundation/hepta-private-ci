"""Speaker-cluster intervals and positive control for the telephone perturbation."""
import argparse
import json
from pathlib import Path

from benchmark import Encoder, accuracy, bench_time, calibrate, shuffled, speech, update
import numpy as np


def cov_transport(xn,xo):
    X=xn.reshape(-1,xn.shape[-1])
    Y=xo.reshape(-1,xo.shape[-1])
    def power(A,p):
        value,vec=np.linalg.eigh(A)
        return (vec * np.maximum(value,1e-8)**p) @ vec.T
    T=power(np.cov(X,rowvar=False)+.01*np.eye(X.shape[1]),-.5) @ power(np.cov(Y,rowvar=False)+.01*np.eye(Y.shape[1]),.5)
    return T,Y.mean(0)-X.mean(0)@T


def main(path,results,out):
    with np.load(path) as ds:
        corpus={k:ds[k] for k in ds.files}
    test_rng=np.random.default_rng(43115)
    groups=[test_rng.permutation(np.flatnonzero(corpus["test_y"]==j)) for j in range(4)]
    chosen=np.concatenate([g[:min(map(len,groups))] for g in groups])
    ids=corpus["test_ids"][chosen]
    speaker=np.array([x.split("-")[0] for x in ids])
    members=sorted(set(speaker))
    reference=json.loads(results.read_text())
    report={"test_ids":ids.tolist(),"speakers":members,"runs":[]}
    scores=[]
    for rec in reference["runs"]:
        if rec["task"]!="speech": continue
        seed=rec["seed"]
        raw=speech(seed,path)
        (x,y),(xa,_),(xe,_,paired),_,(xo,xn,yt)=calibrate(raw)
        # Recover indices within train using exact deterministic anchor selection.
        gen=np.random.default_rng(seed+3400)
        group=[gen.permutation(np.flatnonzero(corpus["train_y"]==j)) for j in range(4)]
        pre=np.concatenate([g[12:] for g in group])
        assert np.array_equal(raw[0][0],corpus["train_old"][pre])
        assert np.array_equal(raw[-1][0],corpus["test_old"][chosen])
        models={}
        for kind in ("boundary","snn","tanh","attention"):
            q=rec["models"][kind]
            model=Encoder(kind,x.shape[1],x.shape[2],q["width"],4,seed)
            for _ in update(model,shuffled(x,y,reference["epochs"],seed+300),.003): pass
            base=model.design(xo)@model.head()
            expected=q["pre_test"][0]
            assert np.isclose(accuracy(base,yt),expected)
            models[kind]=base.argmax(1)==yt
            if kind=="boundary":
                T,b=cov_transport(xe,paired)
                moments=model.design(xn@T+b)@model.head()
                moment_accuracy=accuracy(moments,yt)
        observed=np.stack([models[k] for k in ("boundary","snn","tanh","attention")])
        scores.append(observed)
        # Fully supervised same-channel positive control with identical source labels.
        source=corpus["train_new"][pre].astype(float)
        target=corpus["test_new"][chosen].astype(float)
        mean=source.mean((0,1));sd=np.maximum(source.std((0,1)),1e-4)
        phone_model=Encoder("boundary",source.shape[1],source.shape[2],20,4,seed)
        start=bench_time()
        for _ in update(phone_model,shuffled((source-mean)/sd,y,reference["epochs"],seed+300),.003): pass
        sec=bench_time()-start
        phone=phone_model.design((target-mean)/sd)@phone_model.head()
        report["runs"].append({"seed":seed,"correct_per_speaker":{
            sp:observed[:,speaker==sp].sum(1).tolist() for sp in members},
            "held_per_speaker":{sp:int(sum(speaker==sp)) for sp in members},
            "telephone_pretraining_test":accuracy(phone,yt),"telephone_train_s":sec,
            "unpaired_covariance_transfer_test":moment_accuracy})
    scores=np.mean(np.stack(scores),0)
    totals=np.stack([scores[:,speaker==sp].sum(1) for sp in members])
    sizes=np.array([sum(speaker==sp) for sp in members])
    rng=np.random.default_rng(301122)
    weights=rng.multinomial(len(members),np.full(len(members),1/len(members)),size=5000)
    boot=weights@totals/(weights@sizes)[:,None]
    report["paired_cluster_diff_ci95"]={}
    for i,kind in enumerate(("snn","tanh","attention"),1):
        diffs=boot[:,0]-boot[:,i]
        report["paired_cluster_diff_ci95"][kind]=dict(estimate=float(np.mean(scores[0]-scores[i])),
            interval=np.quantile(diffs,[.025,.975]).tolist())
    out.write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("features","benchmark_results","out"): p.add_argument(arg,type=Path)
    a=p.parse_args()
    main(a.features,a.benchmark_results,a.out)
