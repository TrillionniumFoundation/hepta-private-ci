"""Fixed six-condition phone diagnostic. No held data drive any parameter choice."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from benchmark import Encoder, bench_time, calibrate, evaluate, shuffled, speech, update
import numpy as np
from scipy.linalg import cho_factor, cho_solve


def cmvn(x):
    return (x-x.mean(1,keepdims=True))/np.sqrt(x.var(1,keepdims=True)+.2**2)


def head_fit(model,x,y):
    features=model.design(x)
    target=4*(np.eye(4)[y]-.25)
    gram=features.T@features/len(x)
    gram.flat[::len(gram)+1]+=.01
    return cho_solve(cho_factor(gram),features.T@target/len(x))


def run(base,registration,out):
    with np.load(base) as z:corpus={k:z[k] for k in z.files}
    with np.load(registration) as z:alt={k:z[k] for k in z.files}
    shifts=alt["test_shifts"]
    report={"onset_statistics_full_test_source":{},"runs":[]}
    for j,k,tag in [(0,1,"old_detector"),(2,3,"robust_detector")]:
        err=10*np.abs(shifts[:,j]-shifts[:,k])
        report["onset_statistics_full_test_source"][tag]={"n":len(err),
            "median_abs_ms":float(np.median(err)),"mean_abs_ms":float(np.mean(err)),
            "q90_abs_ms":float(np.quantile(err,.9))}
    with tempfile.TemporaryDirectory() as tmp:
        source=Path(tmp)/"data.npz"
        for front in ("auto","robust","oracle"):
            for standardize in (False,True):
                data=corpus.copy()
                for split in ("train","dev","test"):
                    if front=="robust":
                        data[split+"_old"]=alt[split+"_robust_old"]
                        data[split+"_new"]=alt[split+"_robust_new"]
                    elif front=="oracle":data[split+"_new"]=alt[split+"_oracle_new"]
                    if standardize:
                        for dom in ("old","new"):data[split+"_"+dom]=cmvn(data[split+"_"+dom])
                np.savez(source,**data)
                for seed in range(1,6):
                    raw=speech(seed,source)
                    (train,y),_,_,_,test=calibrate(raw)
                    gen=np.random.default_rng(seed+3400)
                    groups=[gen.permutation(np.flatnonzero(data["train_y"]==j)) for j in range(4)]
                    pre=np.concatenate([g[12:] for g in groups])
                    assert np.array_equal(data["train_old"][pre],raw[0][0])
                    mu=raw[0][0].mean((0,1));sd=np.maximum(raw[0][0].std((0,1)),1e-4)
                    new=(data["train_new"][pre]-mu)/sd
                    rr={"front":front,"cmvn":standardize,"seed":seed}
                    for tag,xfit,yfit,size in [("clean",train,y,64),("augmented",np.concatenate([train,new]),np.tile(y,2),128)]:
                        model=Encoder("boundary",16,12,20,4,seed)
                        start=bench_time()
                        w=head_fit(model,xfit,yfit)
                        fit_time=bench_time()-start
                        rand=evaluate(model,w,test)
                        start=bench_time()
                        for _ in update(model,shuffled(xfit,yfit,24,seed+300,size=size),.003):pass
                        train_time=bench_time()-start
                        trained=evaluate(model,model.head(),test)
                        rr[tag]={"random_head_test":rand,"random_fit_s":fit_time,
                                 "end_to_end_test":trained,"end_to_end_s":train_time}
                    report["runs"].append(rr)
                    out.write_text(json.dumps(report,indent=2)+"\n")
                print(front,standardize,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("base","registration","out"):p.add_argument(n,type=Path)
    a=p.parse_args();run(a.base,a.registration,a.out)
