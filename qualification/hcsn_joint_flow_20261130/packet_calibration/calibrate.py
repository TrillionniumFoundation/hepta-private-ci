"""Positive score calibration for direct ridge vs joint finite-bit training."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter
from zipfile import ZipFile

import numpy as np
from scipy.linalg import cholesky, cho_solve, solve_triangular
from scipy.optimize import brentq
from scipy.special import log_softmax, softmax
from threadpoolctl import threadpool_limits


def temperature(scores,labels):
    center=scores-scores.max(axis=1,keepdims=True)
    truth=center[np.arange(len(labels)),labels]
    def grad(scale):
        return float((np.einsum("ij,ij->i",softmax(scale*center,axis=1),center)-truth).mean())
    lo,hi=1e-6,128.
    if grad(lo)>=0:return lo
    if grad(hi)<=0:return hi
    return brentq(grad,lo,hi,xtol=1e-12,rtol=1e-12)


def metrics(scores,labels,scale):
    p=softmax(scores*scale,axis=1)
    return dict(correct=int((scores.argmax(axis=1)==labels).sum()),
        cross_entropy=float(-log_softmax(scale*scores,axis=1)[np.arange(len(labels)),labels].mean()),
        brier=float(np.mean(np.sum((p-np.eye(10)[labels])**2,axis=1))),
        prediction_sha256=sha256((scores*scale).argmax(axis=1).astype('<i2').tobytes()).hexdigest())


def ridge_loo(design,labels):
    n,d=design.shape
    y=np.eye(10)[labels]; mu=design.mean(axis=0); ym=y.mean(axis=0)
    x=design-mu
    l=cholesky(x.T@x+np.eye(d),lower=True)
    w=cho_solve((l,True),x.T@(y-ym));b=ym-mu@w
    fit=design@w+b
    u=solve_triangular(l,x.T,lower=True)
    lev=1/n+np.einsum("ji,ji->i",u,u)
    loo=y+(fit-y)/(1-lev[:,None])
    return w,b,fit,loo,lev


def main():
    ap=argparse.ArgumentParser();ap.add_argument("speech_code",type=Path);ap.add_argument("fit_code",type=Path)
    ap.add_argument("archive",type=Path);ap.add_argument("--out",type=Path,default=Path("calibration.json"));args=ap.parse_args()
    sys.path.insert(0,str(args.speech_code.resolve()));sys.path.insert(0,str(args.fit_code.resolve()))
    import speech,fit
    prior=json.loads((args.fit_code/"results.json").read_text())
    if sha256((args.fit_code/"weights.npz").read_bytes()).hexdigest()!=prior["parameter_sha256"]:raise ValueError("weights hash")
    if sha256(args.archive.read_bytes()).hexdigest()!="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d":raise ValueError("data hash")
    with ZipFile(args.archive) as src:
        tr,labels=speech.load_utterances(src,"Train_Arabic_Digit.txt",6600)
        te,y=speech.load_utterances(src,"Test_Arabic_Digit.txt",2200)
    with np.load(args.fit_code/"weights.npz") as weights,threadpool_limits(limits=1):
        train=fit.initial_margins((tr-weights['train_mean'])/weights['train_std'])
        held=fit.initial_margins((te-weights['train_mean'])/weights['train_std'])
        times=np.geomspace(.01,1,5); g0=np.zeros(52)
        direct=[]; iterative=[]
        for bits in (None,2,8):
            begin=perf_counter()
            x,_=fit.round_values(fit.all_features(train,g0,times),bits)
            w,b,scores,loo,lev=ridge_loo(x,labels)
            after_fit=perf_counter()
            tau_loo=temperature(loo,labels)
            after_loo_calibration=perf_counter()
            tau_source=temperature(scores,labels)
            after_source=perf_counter()
            test,_=fit.round_values(fit.all_features(held,g0,times),bits)
            prediction=test@w+b
            ref=(test@weights[f'direct_{bits}_w']+weights[f'direct_{bits}_b'])
            loo_test=[]
            for j in (91,3417,6166):
                mask=np.arange(len(labels))!=j
                wj,bj=speech.ridge(x[mask],labels[mask])
                loo_test.append(float(abs(x[j]@wj+bj-loo[j]).max()))
            direct.append(dict(bits=bits,tau_loo=tau_loo,tau_source=tau_source,hat_max=float(max(lev)),
                      direct_rebuild_max_logit_error=float(abs(ref-prediction).max()),
                      deleted_fit_max_error=max(loo_test),raw=metrics(prediction,y,1.),
                      loo_calibrated=metrics(prediction,y,tau_loo),source_calibrated=metrics(prediction,y,tau_source),
                      feature_fit_and_all_leverages_s=after_fit-begin,loo_scalar_s=after_loo_calibration-after_fit,
                      total_direct_loo_s=after_loo_calibration-begin,source_scalar_on_reuse_s=after_source-after_loo_calibration))
        for row in prior['rows']:
            name=f"{row['method']}_{row['bits']}_{row['seed']}"
            w=weights[name+'_w'];b=weights[name+'_b'];g=weights[name+'_g']
            begin=perf_counter()
            x,_=fit.round_values(fit.all_features(train,g,times),row['bits'])
            tau=temperature(x@w+b,labels)
            extra=perf_counter()-begin
            test,_=fit.round_values(fit.all_features(held,g,times),row['bits'])
            scores=test@w+b
            out=metrics(scores,y,tau)
            if out["correct"]!=row["deployed_correct"]:raise AssertionError(name)
            iterative.append(dict(name=name,method=row['method'],bits=row['bits'],seed=row['seed'],tau_source=tau,
                              source_calibration_s=extra,update_and_calibration_s=extra+row['training_s'],
                              full_with_shared_initialization_s=extra+row['training_s']+prior['train_earlier_representation_s'],
                              calibrated=out))
    for row in direct:
        if len({row[k]['prediction_sha256'] for k in ('raw','loo_calibrated','source_calibrated')})!=1:raise AssertionError("rank")
    output=dict(source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),protocol_sha256=sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest(),
                trained_parameter_file_sha256=prior["parameter_sha256"],source_count=6600,held_count=2200,direct=direct,iterative=iterative)
    args.out.write_text(json.dumps(output,indent=2)+"\n")


if __name__=="__main__":main()
