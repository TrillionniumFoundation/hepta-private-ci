"""Post-primary balanced CE and fresh physical process clocks."""
import os
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np
from scipy.linalg import null_space
from scipy.optimize import minimize
from scipy.special import expit, logsumexp
from edit_study import data, features, ridge, CLOCK

HERE = Path(__file__).resolve().parent


def cross_entropy(seed, arm, weights_path=None):
    start=CLOCK()
    images, labels, old, support, anchors, held=data()
    ix=np.r_[old,support]
    raw,_=features(images[ix],arm,seed)
    mu,sd=raw[:len(old)].mean(0),raw[:len(old)].std(0)
    sd=np.where(sd>1.e-7,sd,1.)
    standard=lambda m:np.column_stack(((m-mu)/sd,np.ones(len(m))))
    all_x=standard(raw)
    old_x=all_x[:len(old)]
    parent=ridge(old_x,labels[old],9)
    fit_start=CLOCK()
    null=null_space(old_x[anchors])
    z=all_x@null
    scores=all_x@parent/.1
    baseline=logsumexp(scores,axis=1)
    target=(labels[ix]==9).astype(float)
    weight=1/(10*np.bincount(labels[ix])[labels[ix]])
    def loss(p):
        delta=z@p/.1-baseline
        # With old rows frozen, the binary softmax against the aggregate old
        # partition gives the exact full softmax gradient in the new row.
        return np.dot(weight,np.logaddexp(0.,delta)-target*delta)+.0005*(p@p),z.T@(weight*(expit(delta)-target))/.1+.001*p
    opt=minimize(loss,np.zeros(z.shape[1]),jac=True,method="L-BFGS-B",
                 options={"ftol":1.e-14,"gtol":1.e-8,"maxiter":1500})
    if not opt.success: raise RuntimeError(opt.message)
    w=null@opt.x
    fit_s=CLOCK()-fit_start
    raw_h,_=features(images[held],arm,seed)
    h=standard(raw_h)
    oldscore=h@parent
    pred=np.column_stack((oldscore,h@w)).argmax(1)
    edit=all_x[len(old):]
    isold=labels[held]!=9
    rng=np.random.default_rng(943)
    d=rng.normal(size=len(opt.x))
    l=opt.x + .02*d
    grad_error=abs((loss(l+1.e-6*d)[0]-loss(l-1.e-6*d)[0])/2.e-6-loss(l)[1]@d)
    if grad_error>1.e-6: raise AssertionError(grad_error)
    assert max(abs(old_x[anchors]@w)) < 1.e-8
    if weights_path is not None:
        np.savez_compressed(weights_path,parent=parent,extra=w,mu=mu,sd=sd,seed=seed,arm=arm)
    return dict(seed=seed,arm=arm,support_correct=int((np.column_stack((edit@parent,edit@w)).argmax(1)==9).sum()),
                novel_correct=int((pred[~isold]==9).sum()),old_correct=int((pred[isold]==labels[held][isold]).sum()),
                old_flips=int((pred[isold]!=oldscore[isold].argmax(1)).sum()),
                max_old_anchor_abs_score=float(max(abs(old_x[anchors]@w))),
                training_gradient_inf=float(np.linalg.norm(opt.jac,ord=np.inf)),
                gradient_directional_error=float(grad_error),evals=int(opt.nfev),
                fit_seconds=fit_s,full_within_process_seconds=CLOCK()-start)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int)
    ap.add_argument("--arm",default="physical")
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    if a.seed is not None:
        a.out.write_text(json.dumps(cross_entropy(a.seed,a.arm),indent=2)+"\n")
        return
    methods=["equality","inequality","lbfgsb","logistic"]
    clocks=[]
    with tempfile.TemporaryDirectory() as d:
        for j,seed in enumerate([17,41,73]):
            for round_id in range(2):
                order=np.roll(methods,j).tolist()
                if round_id: order.reverse()
                for m in order:
                    out=Path(d)/'raw.json'
                    fn="clock_and_ce.py" if m=="logistic" else "edit_study.py"
                    cmd=[sys.executable,str(HERE/fn),"--seed",str(seed),"--arm","physical","--out",str(out)]
                    if m!="logistic":cmd+=["--method",m]
                    tick=CLOCK()
                    subprocess.run(cmd,check=True)
                    elapsed=CLOCK()-tick
                    row=json.loads(out.read_text())
                    measure=row if m=="logistic" else row[0]["rows"][m]
                    clocks.append(dict(seed=seed,round=round_id,method=m,process_seconds=elapsed,measure=measure))
        controls=[cross_entropy(s,arm) for arm in ("price_off","lif","pixels") for s in ([17] if arm=="pixels" else [17,41,73])]
    a.out.write_text(json.dumps(dict(physical=clocks,controls=controls),indent=2)+"\n")

if __name__=="__main__":main()
