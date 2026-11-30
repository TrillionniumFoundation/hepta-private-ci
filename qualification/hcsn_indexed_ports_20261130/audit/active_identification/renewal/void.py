"""Identify Poisson false positives for refractory renewal cells using binary void indicators."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import expm


DRIVES = (.35, .85)
S = np.array([.08, .25, .8, 2.4])


def model(p, speed, recovery, mix, detection, false_rate):
    direct = speed * mix * p**2
    near = speed * (1-mix) * p
    K = np.array([[-recovery, recovery, 0.],
                  [0., -speed*p, speed*p - direct],
                  [0., speed*(1-p), -(speed*(1-p) + near)]])
    ones = np.ones(3)
    J = np.outer(-K @ ones, [1.,0.,0.])
    Q = K + J
    pi = np.linalg.solve(np.vstack([Q.T[:2], ones]), [0.,0.,1.])
    return pi, K + (1-detection)*J - false_rate*np.eye(3), pi @ J @ ones


def derivatives(pi, M):
    ones = np.ones(3)
    return -(pi @ M @ ones), pi @ M @ M @ ones


def separated(first, second):
    # A negative radicand is an explicit invalid observation. It is never silently clipped for fitting.
    radicand = first**2-second
    positive = np.sqrt(np.maximum(radicand, 0.))
    return first-positive, positive, radicand


def from_laplace(y):
    z=[]; c2=[]; b0=[]
    for drive in y:
        X=np.stack([drive*S*S,drive*S,drive-1.,-S],axis=1)
        a,b,c,d=np.linalg.solve(X,-drive*S**3)
        z.append(c/d);c2.append(a);b0.append(c)
    speed=(z[0]-z[1])/(DRIVES[1]-DRIVES[0])
    mix=speed/(z[0]+speed*DRIVES[0])
    recovery=np.mean(c2-speed*(1+(1-mix)*np.array(DRIVES)))
    detection=np.array(b0)/(recovery*speed**2*np.array(DRIVES)**2*(1-mix*np.array(DRIVES)))
    return np.r_[speed,recovery,mix,detection]


def verify():
    err=[];cases=0
    for speed in (.6,3.,6.):
        for r in (.7,2.):
            for mix in (.25,.5,.82):
                for qs,fs in (((.85,.75),(.04,.10)),((.65,1.),(.7,0.))):
                    y=[]
                    for p,q,f in zip(DRIVES,qs,fs):
                        pi,M,j=model(p,speed,r,mix,q,f)
                        first,second=derivatives(pi,M)
                        fp,signal,disc=separated(first,second)
                        one=np.ones(3)
                        vals=[]
                        for s in S:
                            resolvent=pi @ np.linalg.solve((s-fp)*np.eye(3)-M,one)
                            vals.append((s*s*resolvent-s+signal)/signal)
                        y.append(vals)
                        err.append([abs(fp-f),abs(signal-q*j),0.])
                    fit=from_laplace(np.array(y))
                    err.append([0.,0.,np.max(np.abs(fit-np.r_[speed,r,mix,qs]))]);cases+=1
    peak=np.max(err,axis=0)
    assert peak[0]<4e-13 and peak[1]<4e-13 and peak[2]<2e-5
    return dict(paired_cases=cases,drive_cases=cases*2,max_false_rate_error=peak[0],
                max_detected_true_rate_error=peak[1],max_five_parameter_error=peak[2],
                poisson_counterexample=dict(observed_poisson_rate=1.,two_partitions=[[.25,.75],[.6,.4]],
                                            interpretation="Independent true and false Poisson streams with these rates have identical observations at every width."))


def truth_at(model_tuple,h):
    pi,M,_=model_tuple
    zero=expm(h*M)
    v=pi @ zero @ np.ones(3); v2=pi @ zero @ zero @ np.ones(3)
    return np.array([v2,v-v2,v-v2,1-2*v+v2])


def binned_from_cells(probs,h):
    v=probs[...,0]+.5*(probs[...,1]+probs[...,2])
    v2=probs[...,0]
    first=(3-4*v+v2)/(2*h)
    second=probs[...,3]/h**2
    return separated(first,second)


def window_panel():
    seed=2026113058
    rng=np.random.default_rng(seed);rows=[]
    for mix in (.25,.5):
        for p,q,f in zip(DRIVES,(.85,.75),(.04,.10)):
            par=model(p,3.,2.,mix,q,f)
            for h in (.005,.02,.10,.25,.5):
                probs=truth_at(par,h)
                fp,signal,rad=binned_from_cells(probs,h)
                cells=[] 
                for duration in (1000.,10000.,100000.):
                    n=int(duration/(2*h))
                    obs=rng.multinomial(n,probs,size=2048)/n
                    fit,sig,disc=binned_from_cells(obs,h)
                    legal=(disc>0)&(fit>=0)
                    cells.append(dict(exposure=duration,independent_two_bin_windows=n,replicates=2048,
                                      expected_both_positive=n*probs[3],legal_fraction=float(legal.mean()),
                                      negative_discriminant=float((disc<0).mean()),
                                      negative_false_rate_given_real=float(((fit<0)&(disc>=0)).mean()),
                                      false_rate_quantile_among_legal=np.quantile(fit[legal],[.025,.5,.975]).tolist() if legal.any() else None,
                                      error_within_abs_005_including_invalid_as_fail=float(np.mean(legal&(np.abs(fit-f)<.05)))))
                rows.append(dict(mix=mix,drive=p,bin_width=h,true_false_rate=f,true_detected_signal=q*par[2],
                                 infinite_sample_raw_false=fp,infinite_sample_raw_signal=signal,
                                 infinite_sample_discriminant=rad,finite=cells))
    return dict(rng_seed=seed,scope="Independent stationary two-bin windows, fixed total exposure per drive, joint 2x2 multinomial. One long correlated record can have a different sampling variance.",rows=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("result",type=Path);args=parser.parse_args()
    result=dict(continuous=verify(),binary_windows=window_panel())
    with args.result.open("x") as fh:
        json.dump(result,fh,indent=2,sort_keys=True,allow_nan=False);fh.write("\n")
