"""Identify a three-state mechanism by independent conditioning and probe drives."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from scipy.linalg import expm


def chain(u, speed, recovery, mix):
    far = speed * u
    direct = speed * mix * u**2
    near = speed * (1-mix) * u
    retreat = speed * (1-u)
    q = np.array([[-far, far-direct, direct],
                  [retreat, -retreat-near, near],
                  [recovery, 0., -recovery]])
    return q, np.array([direct, near, 0.])


def uniformized(q, time):
    rate = max(-q.diagonal())
    if rate == 0. or time == 0.:
        return np.eye(len(q))
    jump = np.eye(len(q)) + q/rate
    term = np.eye(len(q))
    weight = np.exp(-rate*time)
    total = weight*term
    for n in range(1,160):
        term = term @ jump
        weight *= rate*time/n
        total += weight*term
    return total


def decompose(rates, probes):
    v,w = probes
    low,high = rates
    return (high/w-low/v)/(w-v), (w*low/v-v*high/w)/(w-v)


def first_probe(mu, v, speed, recovery, mix, h):
    q,k = chain(v,speed,recovery,mix)
    killed = np.zeros((4,4))
    killed[:3,:3] = q
    killed[:2,2] = 0.
    killed[:3,3] = k
    half = mu@expm(killed*h/2.)[:3,3]
    end = mu@expm(killed*h)[:3,3]
    return np.array([half, end-half, 1.-end])


def measure(mu, speed, recovery, mix, d, h, probe_h, calibrate, rng=None, n=0, reps=1):
    probes = (.33,.94)
    interventions = [(0.,0.),(0.,calibrate)]
    interventions += [(u,t) for u in (0.,d,2*d) for t in (h,2*h)]
    table = {}
    for u,t in dict.fromkeys(interventions):
        q,_ = chain(u,speed,recovery,mix)
        start = mu@expm(q*t)
        rates = []
        for v in probes:
            if probe_h==0:
                rates.append(start@chain(v,speed,recovery,mix)[1])
            else:
                b = first_probe(start,v,speed,recovery,mix,probe_h)
                if rng is not None:
                    counts = rng.multinomial(n,b,size=reps)
                    early,late = counts[:,:2].T/n
                else:
                    early,late = b[:2]
                rates.append((3*early-late)/probe_h)
        table[(u,t)] = decompose(rates,probes)
    a,b = table[(0.,0.)]
    delayed_b = table[(0.,calibrate)][1]
    with np.errstate(invalid="ignore",divide="ignore"):
        recovered_speed = -np.log(delayed_b/b)/calibrate
        deriv = [(-3*b+4*table[(u,h)][1]-table[(u,2*h)][1])/(2*h) for u in (0.,d,2*d)]
        curvature = (deriv[2]-2*deriv[1]+deriv[0])/(2*d*d)
        estimate = 1+curvature/(recovered_speed*a)
    return estimate,recovered_speed,a,b,curvature


def exact_suite():
    checks=[]
    for mu in (np.array([.4,.2,.4]),np.array([.2,.3,.5]),np.array([.12,.81,.07]),np.array([.77,.19,.04])):
        for speed,recovery in ((.65,5.),(3.,2.),(8.,.35)):
            for mix in (.05,.25,.50,.82,.98):
                probes=(.31,.89)
                a,b=decompose([mu@chain(v,speed,recovery,mix)[1] for v in probes],probes)
                off,_=chain(0,speed,recovery,mix)
                end = mu@uniformized(off,.6/speed)
                _,end_b=decompose([end@chain(v,speed,recovery,mix)[1] for v in probes],probes)
                recovered=-np.log(end_b/b)/(.6/speed)
                d=.47
                cur=[]
                actual=[]
                bound=[]
                h=.08/max(speed,recovery)
                for u in (0.,d,2*d):
                    q,_=chain(u,speed,recovery,mix)
                    g=np.array([0.,speed*(1-mix),0.])
                    one=mu@q@g
                    two=mu@(4*uniformized(q,h)-uniformized(q,2*h)-3*np.eye(3))@g/(2*h)
                    cur.append(one)
                    actual.append(two)
                    bound.append(h*h*np.max(abs(q@q@q@g))/3.)
                true_curv=(cur[2]-2*cur[1]+cur[0])/(2*d*d)
                finite_curv=(actual[2]-2*actual[1]+actual[0])/(2*d*d)
                cb=(bound[2]+2*bound[1]+bound[0])/(2*d*d)
                estimate=1+true_curv/(recovered*a)
                checks.append([abs(estimate-mix),abs(recovered-speed),abs(finite_curv-true_curv)/(cb or 1.)])
                assert abs(estimate-mix)<3e-12 and abs(recovered-speed)<2e-12
                assert abs(finite_curv-true_curv)<=cb+4e-12
    t=np.array(checks)
    return dict(cases=len(t),max_mix_error=t[:,0].max(),max_speed_error=t[:,1].max(),max_fraction_of_finite_prep_curvature_bound=t[:,2].max())


def run():
    out={"analytic":exact_suite(),"population":[],"sampled":[]}
    speed,recovery,d,calibration=3.,2.,.45,.42
    stories=[(np.array([.4,.2,.4]),.25),(np.array([.2,.3,.5]),.5)]
    rng=np.random.default_rng(2026113051)
    for mu,mix in stories:
        vals=[]
        for h in (.12,.06,.03,.015):
            row={"prep_window":h}
            for p in (0.,.015,.0075):
                result=measure(mu,speed,recovery,mix,d,h,p,calibration)
                row[str(p)]={"mix":float(result[0]),"speed":float(result[1])}
            vals.append(row)
        out["population"].append(dict(initial=mu.tolist(),true_mix=mix,true_speed=speed,recovery=recovery,
                                      initially_identical_polynomial=[.3,.45],windows=vals))
        h=.10; probe_h=.06; reps=1024
        for n in (20000,2000000,200000000):
            eq,speeds,a,b,curve=measure(mu,speed,recovery,mix,d,h,probe_h,calibration,rng,n,reps)
            ok=np.isfinite(eq)&(a>0)&(b>0)&(speeds>0)
            est=eq[ok]
            qvalues=np.quantile(est,[.025,.5,.975]).tolist()
            out["sampled"].append(dict(initial=mu.tolist(),mix=mix,prep_window=h,probe_window=probe_h,
                    calibration_window=calibration,n_per_probe_and_condition=n,independent_conditions=16,
                    replicates=reps,valid_fraction=float(ok.mean()),range_probability=float(((eq>=0)&(eq<=1)&ok).mean()),
                    conditional_quantiles=qvalues,conditional_rmse=float(np.sqrt(np.mean((est-mix)**2))),
                    population_at_these_windows=measure(mu,speed,recovery,mix,d,h,probe_h,calibration)[0]))
    out["design"]=dict(probes=[.33,.94],pre_drives=[0.,d,2*d],seeds=[2026113051],
        precision_note="Replicate draws use the independent exact three-category first-event multinomial; acquisition is replicated cohorts.")
    return out


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("output",type=Path)
    opt=args.parse_args()
    result=run()
    with opt.output.open("x") as f:
        json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")
