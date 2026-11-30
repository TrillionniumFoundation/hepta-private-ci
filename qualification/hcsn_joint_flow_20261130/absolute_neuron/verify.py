"""Independent SciPy distribution, normalized discrete filtering, direct quadrature and raw-bin audit."""
import argparse
import io
import itertools
import json
from pathlib import Path
import zipfile

import numpy as np
from scipy.integrate import quad
from scipy.special import expit,logsumexp
from scipy.stats import invgauss

import firstpass as fp


def scipy_distributions(t,d,v):
    rv=invgauss(mu=1./(d*v),scale=d*d)
    return rv.logcdf(t),rv.logsf(t)


def stable_sub(x,y):
    # Arrays contain exact negatives of cumulative hazards or CDF tails.
    with np.errstate(invalid="ignore",divide="ignore"):
        return x+np.log(-np.expm1(np.minimum(y-x,-np.finfo(float).eps)))


def scipy_interval(t0,t1,d,v):
    c0,s0=scipy_distributions(t0,d,v)
    c1,s1=scipy_distributions(t1,d,v)
    return np.where(c1<np.log(.5),stable_sub(c1,c0),stable_sub(s0,s1))


def alternative_forecast(trial,model,info):
    w=trial["windows"]
    theta=np.asarray(info["theta"])
    if model=="glm":
        x=(w["glm"]-np.array(info["mean"]))/np.array(info["sd"])
        probs=np.sum(x*theta[1:],axis=1)+theta[0]
        return probs,None
    probs=np.exp(np.r_[0.,theta[2:5]]);probs/=probs.sum()
    weights=theta[5:7] if model in ["history","combined"] else np.zeros(2)
    a=theta[-1] if model in ["frailty","combined"] else 0.
    offsets=[-a,a] if model in ["frailty","combined"] else [0.]
    drift=np.exp(theta[1])
    elo,ehi,emark=trial["events"]
    e0=np.sum(elo*probs,axis=1);e1=np.sum(ehi*probs,axis=1)
    t0=np.sum(w["a0"]*probs,axis=1);t1=np.sum(w["a1"]*probs,axis=1)
    component_evidence=[]
    conditional_mass=[]
    conditional_zero=[]
    survivor_now=[]
    for delta in offsets:
        event_gaps=np.exp(theta[0]+delta+np.sum(emark*weights,axis=1))
        gaps=np.exp(theta[0]+delta+np.sum(w["m"]*weights,axis=1))
        e=scipy_interval(e0,e1,event_gaps,drift)
        s0=scipy_distributions(t0,gaps,drift)[1]
        s1=scipy_distributions(t1,gaps,drift)[1]
        mass=scipy_interval(t0,t1,gaps,drift)
        component_evidence.append(e)
        conditional_mass.append(mass-s0)
        conditional_zero.append(s1-s0)
        survivor_now.append(s0)
    e=np.array(component_evidence).T
    alpha=np.full((len(e)+1,len(offsets)),-np.log(len(offsets)))
    for k,logpmf in enumerate(e):
        nxt=alpha[k]+logpmf
        alpha[k+1]=nxt-np.logaddexp.reduce(nxt)
    posterior=alpha[np.maximum(w["idx"],0)]+np.array(survivor_now).T
    posterior-=np.logaddexp.reduce(posterior,axis=1)[:,None]
    num=np.logaddexp.reduce(posterior+np.array(conditional_mass).T,axis=1)
    denom=np.logaddexp.reduce(posterior+np.array(conditional_zero).T,axis=1)
    return num-denom,np.exp(posterior)


def fixture():
    # Verify integrated and survivor masses directly from the analytic hitting density.
    diff=0.;n=0
    for d in [.35,1.2,3.4]:
        for v in [.2,1.1,2.2]:
            def pdf(x):
                return d*np.exp(-(d-v*x)**2/(2*x))/np.sqrt(2*np.pi*x**3) if x>0 else 0.
            for lo,hi in [(.03,.2),(.3,.7),(1.1,1.7),(2.1,4.)]:
                actual=quad(pdf,lo,hi,epsabs=2e-14,epsrel=2e-13,limit=300)[0]
                after=quad(pdf,hi,np.inf,epsabs=2e-14,epsrel=2e-13,limit=300)[0]
                diff=max(diff,abs(np.exp(fp.logmass(lo,hi,d,v))-actual),
                         abs(np.exp(fp.ig_logs(hi,d,v)[1])-after))
                n+=2
    assert diff<1e-12
    # Two-point posterior from exactly enumerating one observed past interval,
    # survival to the query and occurrence in the query window.
    ds=np.array([.7,1.6]);v=.9
    mass=np.exp(fp.logmass(.5,.7,ds,v))
    survive=np.exp(fp.ig_logs(.65,ds,v)[1]);next_survive=np.exp(fp.ig_logs(1.05,ds,v)[1])
    q=1-next_survive/survive
    post_event=mass/mass.sum()
    post_risk=post_event*survive/(post_event@survive)
    correct=post_risk@q
    enumer=(mass@(survive-next_survive))/(mass@survive)
    assert abs(correct-enumer)<1e-14 and abs(correct-post_event@q)>.01
    return {"density_integral_or_survival_fixtures":n,"max_mass_error":float(diff),
            "mixture_window_conditional_risk":float(correct),
            "omitting_current_survival_risk":float(post_event@q),
            "enumeration_error":float(abs(correct-enumer))}


def score_direct(l,y):
    y=np.asarray(y,dtype=float)
    event=-np.logaddexp(0.,-l);zero=-np.logaddexp(0.,l)
    prob=np.exp(event)
    nll=-(np.where(y>0,event,zero)).mean()
    brier=np.dot(prob-y,prob-y)/len(y)
    calibration=[]
    for i,(left,right) in enumerate(zip(fp.CAL[:-1],fp.CAL[1:])):
        sel=(prob>=left)&((prob<right) if i<len(fp.CAL)-2 else (prob<=right))
        calibration.append([int(sel.sum()),float(prob[sel].sum()),int(y[sel].sum())])
    return nll,brier,np.array(calibration)


def verify(archive,results):
    data=fp.get_data(archive)
    worst_prob=0.;worst_score=0.;worst_bins=0.;checks=0
    n_windows=0
    certain={}
    with zipfile.ZipFile(archive) as z:
        for stim in fp.STIM:
            ts=data[stim]
            outcomes=[]
            for r,t in enumerate(ts):
                name=f"ChallengeA/training/{stim}-{r}.spiketimes"
                spikes=np.loadtxt(io.BytesIO(z.read(name)))[:,0].astype(int)
                raster=np.zeros(34000,dtype=bool);raster[spikes]=True
                bins=raster[2500:].reshape(-1,10).any(1)
                assert np.array_equal(bins,t["windows"]["hit"])
                outcomes.append(bins)
                n_windows+=int(t["windows"]["valid"].sum())
            for model in fp.MODELS:
                fit=results["folds"][stim]["models"][model]["fit"]
                own=[]
                post=[]
                low_gap=[]
                for t in ts:
                    logits,p=alternative_forecast(t,model,fit)
                    reference=fp.forecast(t,model,fit)
                    worst_prob=max(worst_prob,float(np.max(abs(expit(logits)-expit(reference)))))
                    own.append(logits)
                    if model=="frailty":
                        valid=t["windows"]["valid"]
                        post.append(np.max(p[valid],axis=1))
                        low_gap.append(p[:,0])
                if post:
                    c=np.concatenate(post)
                    eligible=np.logical_and.reduce([t["windows"]["valid"] for t in ts])
                    class_low=np.array(low_gap)[:,eligible]>.5
                    certain[stim]={"max_posterior_at_least_95pct":float(np.mean(c>=.95)),
                                   "max_posterior_at_least_99pct":float(np.mean(c>=.99)),
                                   "first_forecast_mean_max":float(np.mean([j[0] for j in post])),
                                   "same_MAP_state_all_four":float(np.mean(class_low.min(0)==class_low.max(0))),
                                   "lower_gap_MAP_per_repeat":[float(j.mean()) for j in class_low]}
                absolute_l=np.concatenate([l[t["windows"]["valid"]] for t,l in zip(ts,own)])
                absolute_y=np.concatenate([y[t["windows"]["valid"]] for t,y in zip(ts,outcomes)])
                pair_l=[];pair_y=[];pair_exact=[]
                for a,b in itertools.combinations(range(4),2):
                    windows=[t["windows"] for t in ts]
                    t0=windows[a]["t"]
                    eligible=(outcomes[a] != outcomes[b])
                    for tr in ts:
                        eligible&=np.searchsorted(tr["spikes"],t0)>=2
                    age=[]
                    for rep in (a,b):
                        s=ts[rep]["spikes"]
                        latest=s[np.maximum(np.searchsorted(s,t0)-1,0)]
                        dur=t0-latest
                        eligible&=(dur>=20)&(dur<=1250)
                        age.append(dur)
                    eligible &= abs(age[1]-age[0])<=10
                    pair_l.append((own[a]-own[b])[eligible])
                    pair_y.append(outcomes[a][eligible]);pair_exact.append((age[0]==age[1])[eligible])
                pair_l=np.concatenate(pair_l);pair_y=np.concatenate(pair_y);ex=np.concatenate(pair_exact)
                for metric,l,y in (("absolute",absolute_l,absolute_y),("paired",pair_l,pair_y),
                                   ("exact",pair_l[ex],pair_y[ex])):
                    nll,br,cals=score_direct(l,y)
                    ref=results["folds"][stim]["models"][model]["held"][metric]
                    assert len(y)==ref["n"] and y.sum()==ref["hits"]
                    worst_score=max(worst_score,abs(nll-ref["nll"]),abs(br-ref["brier"]))
                    worst_bins=max(worst_bins,float(np.max(abs(cals-np.array(ref["calibration"])))))
                    checks+=1
    assert worst_prob<5e-8 and worst_score<5e-8 and worst_bins<2e-6
    return {"source_archive_sha256":fp.ARCHIVE,"raw_window_outcomes_verified":n_windows,
            "fold_model_endpoint_scores_verified":checks,"max_single_probability_error":worst_prob,
            "max_NLL_or_Brier_error":worst_score,"max_calibration_bin_sum_error":worst_bins,
            "frailty_held_posterior_concentration":certain,"fixtures":fixture()}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");p.add_argument("results");p.add_argument("output")
    a=p.parse_args()
    r=verify(a.archive,json.loads(Path(a.results).read_text()))
    Path(a.output).write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print(json.dumps(r,indent=2))
