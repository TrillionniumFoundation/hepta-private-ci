"""Fit old, calibrate old, then score new and old on the official writer-independent split."""
import os
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter as now

import numpy as np
from scipy.linalg import null_space
from scipy.optimize import minimize
from scipy.special import expit, logsumexp

from acquire import obtain
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"experiments"))
from edit_study import features, ridge, problem, solve

METHODS=("equality","inequality","logistic")


def load_data(root):
    obtain(root)
    read=lambda n:np.loadtxt(root/(n+".csv"),delimiter=",")
    y=np.r_[read("label_train"),read("label_test")].astype(int)-1
    path=np.vstack([read("dyn_train"),read("dyn_test")]).reshape(-1,8,2)/100
    raster=np.vstack([read("sta8_train"),read("sta8_test")]).reshape(-1,8,8)/4
    assert len(y)==10992 and set(y)==set(range(10))
    return y,path,raster


def extract(z,arm,seed):
    if arm=="raw":return z.reshape(len(z),-1)
    if z.shape[2]==2:z=np.tile(z,(1,1,4))
    if arm!="passive":return features(z,arm,seed)[0]
    rng=np.random.default_rng(seed)
    w=rng.normal(size=(8,16))/np.sqrt(8); b=rng.normal(scale=.12,size=16)
    rec=rng.normal(size=(16,16))/np.sqrt(16)
    drive=(z-.2)@w+b
    state=np.zeros((len(z),16))
    signals=[]
    for x in drive.transpose(1,0,2):
        state=np.tanh(x+state@rec)
        signals.append(state)
    return np.stack(signals,1).reshape(len(z),4,2,16).mean(2).reshape(len(z),64)


def splits(y):
    fit,cal={},{}
    ntrain=7494
    for c in range(10):
        ordered=np.random.default_rng(913017+c).permutation(np.flatnonzero(y[:ntrain]==c))
        mask=np.arange(len(ordered))%4==0
        fit[c],cal[c]=ordered[~mask],ordered[mask]
    for c in range(10):
        old=np.concatenate([fit[k] for k in range(10) if k!=c])
        valid=np.concatenate([cal[k] for k in range(10) if k!=c])
        support=fit[c][:8]
        anchors=[np.flatnonzero(y[old]==k)[0] for k in range(10) if k!=c]
        yield c,old,valid,support,anchors


def balanced(old,support,w0,y_old,anchors):
    null=null_space(old[anchors])
    joined=np.vstack([old,support]); z=joined@null
    combined=np.r_[y_old,np.repeat(9,len(support))]
    base=logsumexp(joined@w0/.1,axis=1)
    weights=1/(10*np.bincount(combined)[combined])
    labels=(combined==9)
    def loss(v):
        delta=z@v/.1-base
        return weights@(np.logaddexp(0,delta)-labels*delta)+.0005*(v@v), z.T@(weights*(expit(delta)-labels))/.1+.001*v
    opt=minimize(loss,np.zeros(null.shape[1]),jac=True,method="L-BFGS-B",
                 options={"gtol":1.e-8,"ftol":1.e-14,"maxiter":1500,"maxls":50})
    if not opt.success:raise RuntimeError(opt.message)
    return null@opt.x,{"gradient_evals":int(opt.nfev)}


def evaluate(scores,calibration,held_labels,c,old_order,support_score,rawtime):
    old=held_labels!=c; maxold=scores[0].max(1); top=old_order[scores[0].argmax(1)]
    score=scores[1]-maxold
    parent_old_correct=int((top[old]==held_labels[old]).sum())
    results={}
    for alpha in (None,.001,.01,.05):
        if alpha is None:tau=0.
        else:
            order=int(np.ceil((len(calibration)+1)*(1-alpha)))-1
            tau=np.inf if order>=len(calibration) else float(np.partition(calibration,order)[order])
        accept=score>tau
        pred=np.where(accept,c,top)
        results[str(alpha)]=dict(threshold=tau,calib_flips=int((calibration>tau).sum()),
                support=int((support_score>tau).sum()),novel=int(accept[~old].sum()),old_flips=int(accept[old].sum()),
                old_correct=int((pred[old]==held_labels[old]).sum()))
    return dict(parent_old_correct=parent_old_correct,old_n=int(old.sum()),new_n=int((~old).sum()),cal_n=len(calibration),levels=results,**rawtime)


def round_study(feat,y):
    reports=[]
    for c,o,v,s,anchors in splits(y):
        start=now()
        mu,sd=feat[o].mean(0),feat[o].std(0)
        sd=np.where(sd>1.e-7,sd,1.)
        X=np.column_stack(((feat-mu)/sd,np.ones(len(feat))))
        yo=y[o]-(y[o]>c)
        old_order=np.array([k for k in range(10) if k!=c])
        w0=ridge(X[o],yo,9)
        parent_s=now()-start
        req=(X[s]@w0).max(1)+.1
        oldtest=X[7494:]@w0;oldcal=(X[v]@w0).max(1);olds=(X[s]@w0).max(1)
        record=dict(class_id=c,parents_seconds=parent_s,support_ids=s.tolist(),
                    fit_n=len(o),fit_ids_sha256=hashlib.sha256(o.tobytes()).hexdigest(),
                    calib_ids_sha256=hashlib.sha256(v.tobytes()).hexdigest(),methods={})
        for method in METHODS:
            tick=now()
            try:
                if method=="logistic":w,debug=balanced(X[o],X[s],w0,yo,anchors)
                else:
                    p=problem(X[o],X[s],anchors,req)
                    w,debug=solve(method,p)
                fit_s=now()-tick
                if abs(X[o][anchors]@w).max()>1.e-6:raise ValueError("anchor error")
                if method!="logistic" and (X[s]@w-req).min() < -1.e-6:raise ValueError("support constraints infeasible")
                begin=now()
                row=evaluate((oldtest,X[7494:]@w),X[v]@w-oldcal,y[7494:],c,old_order,X[s]@w-olds,
                             dict(fit_seconds=fit_s,details=debug))
                row["score_calibrate_seconds"]=now()-begin
                record["methods"][method]=row
            except (ValueError,RuntimeError,np.linalg.LinAlgError) as e:
                record["methods"][method]=dict(failed=str(e),fit_seconds=now()-tick)
        reports.append(record)
    return reports


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--seed",type=int,required=True);parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True);parser.add_argument("--arm",choices=["physical","price_off","passive","lif","raw"],required=True)
    args=parser.parse_args()
    start=now();y,path,raster=load_data(args.data); loaded=now()
    dp=extract(path,args.arm,args.seed); path_done=now()
    di=extract(raster,args.arm,args.seed); raster_done=now()
    combined=np.column_stack((dp,di)) if args.arm=="raw" else .5*(dp+di)
    results={v:round_study(f,y) for v,f in [("path",dp),("raster",di),("combined",combined)]}
    args.out.write_text(json.dumps(dict(seed=args.seed,arm=args.arm,load_s=loaded-start,path_encode_s=path_done-loaded,
                raster_encode_s=raster_done-path_done,total_s=now()-start,results=results),indent=1,allow_nan=False)+"\n")

if __name__=="__main__":main()
