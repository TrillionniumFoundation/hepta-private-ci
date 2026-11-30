"""Sample-censored Brownian first passage with trial-specific filtering and reset memory."""
import argparse
import hashlib
import io
import itertools
import json
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import expit, log_ndtr, logsumexp, softmax

ARCHIVE="fe228e9794bb9825f5e8e914d48eae9a3f4fdbad8023e00fe45f1d6b248dd95d"
STIM=["00","04","05","06","08","09","11","12"]
MODELS=["fixed","history","frailty","combined","glm"]
CAL=np.array([0.,.01,.025,.05,.1,.2,.4,.65,.9,1.])
LOG_HALF=np.log(.5)
LOG_TWO=np.log(2.)


def logdiff(big,small):
    # expm1 resolves both the left-tail CDF and the right-tail survival subtraction.
    tiny=np.finfo(float).eps
    return big+np.log(-np.expm1(np.minimum(small-big,-tiny)))


def ig_logs(a,d,v):
    a,d=np.broadcast_arrays(a,d)
    positive=(a>0.)
    safe=np.where(positive,a,1.)
    sd=np.sqrt(safe)
    x=(v*safe-d)/sd
    y=-(v*safe+d)/sd
    second=2*v*d+log_ndtr(y)
    cdf=np.logaddexp(log_ndtr(x),second)
    sf=logdiff(log_ndtr(-x),second)
    return np.where(positive,np.minimum(cdf,0.),-np.inf),np.where(positive,np.minimum(sf,0.),0.)


def logmass(a,b,d,v):
    left,left_s=ig_logs(a,d,v)
    right,right_s=ig_logs(b,d,v)
    with np.errstate(invalid="ignore"):
        return np.where(right<LOG_HALF,logdiff(right,left),logdiff(left_s,right_s))


def marks(spikes):
    out=[]
    for tau in (10.,100.):
        prior=np.zeros(len(spikes))
        decay=np.exp(-np.diff(spikes)*.2/tau)
        for j,w in enumerate(decay,1):
            prior[j]=w*(1.+prior[j-1])
        out.append(np.log1p(prior))
    return np.column_stack(out)


def get_data(archive, groups=None):
    assert hashlib.sha256(Path(archive).read_bytes()).hexdigest()==ARCHIVE
    data={}
    with zipfile.ZipFile(archive) as z:
        for stim in (STIM if groups is None else groups):
            data[stim]=[]
            for repeat in range(4):
                base=f"ChallengeA/training/{stim}-{repeat}"
                v=np.loadtxt(io.BytesIO(z.read(base+".voltage")))
                s=np.loadtxt(io.BytesIO(z.read(base+".spiketimes")),ndmin=2)[:,0].astype(int)
                n=len(v)
                trial={"stim":stim,"repeat":repeat,"spikes":s}
                current=v[:,1]
                clock=[np.ones(n)]
                for tau in [1.,5.,30.]:
                    w=np.exp(-.2/tau)
                    smooth=lfilter([1-w],[1.,-w],current)
                    clock.append(np.exp(np.clip(smooth/100.,-5.,5.)))
                clock=np.cumsum(.02*np.column_stack(clock),axis=0)
                m=marks(s)
                trial["events"]=(clock[s[1:]-1]-clock[s[:-1]],clock[s[1:]]-clock[s[:-1]],m[:-1])
                trial["terminal"]=(clock[-1]-clock[s[-1]],m[-1])
                t=np.arange(2500,n-9,10)
                idx=np.searchsorted(s,t)-1
                valid=idx>=0
                safe=np.maximum(idx,0)
                age=t-s[safe]
                a0=clock[t-1]-clock[s[safe]]
                a1=clock[t+9]-clock[s[safe]]
                # Before the first spike these dummy bounds are never included in a score.
                a0[~valid]=0
                a1[~valid]=clock[t[~valid]+9]-clock[t[~valid]-1]
                hit=(np.searchsorted(s,t+10)>np.searchsorted(s,t))
                age_ms=np.maximum(.2,.2*age)
                glm=np.column_stack([np.exp(-age_ms/tau) for tau in (2.,5.,20.,100.)]
                                    +[np.log(age_ms)]+[(a1[:,k]-a0[:,k])/.2 for k in (1,2,3)]
                                    +[m[safe,0],m[safe,1]])
                trial["windows"]={"t":t,"idx":idx,"valid":valid,"age":age,"m":m[safe],
                                  "a0":a0,"a1":a1,"hit":hit,"glm":glm}
                data[stim].append(trial)
    return data


def parameterization(model,theta):
    clock=softmax(np.r_[0.,theta[2:5]])
    h=np.array(theta[5:7]) if model in ["history","combined"] else np.zeros(2)
    offsets=np.array([-theta[-1],theta[-1]]) if model in ["frailty","combined"] else np.zeros(1)
    return np.exp(theta[0]),np.exp(theta[1]),clock,h,offsets


def pack(trials):
    cols=[np.concatenate([t["events"][k] for t in trials]) for k in range(3)]
    term=[np.stack([t["terminal"][k] for t in trials]) for k in range(2)]
    starts=np.cumsum([0]+[len(t["events"][0]) for t in trials])[:-1]
    assert all(len(t["events"][0])>0 for t in trials)
    return (*cols,*term,starts)


def sequence_loss(theta,model,data):
    lo,hi,m,tail,tail_m,starts=data
    d,v,w,h,offsets=parameterization(model,theta)
    a,b=lo@w,hi@w
    terminal=tail@w
    gaps=d*np.exp(m@h)
    tail_gap=d*np.exp(tail_m@h)
    trials=[]
    for delta in offsets:
        scale=np.exp(delta)
        mass=logmass(a,b,gaps*scale,v)
        _,survivor=ig_logs(terminal,tail_gap*scale,v)
        trials.append(np.add.reduceat(mass,starts)+survivor)
    ll=logsumexp(np.array(trials),axis=0)-np.log(len(offsets))
    return (-ll.sum()+.5*np.dot(theta,theta))/len(a)


def optimize(mechanism,model,starts):
    bounds=[(-3.,3.)]*2+[(-7.,7.)]*3
    if model in ["history","combined"]:
        bounds += [(-1.5,1.5)]*2
    if model in ["frailty","combined"]:
        bounds += [(0.,1.5)]
    best=None
    runs=[]
    for start in starts:
        res=minimize(sequence_loss,start,args=(model,mechanism),method="L-BFGS-B",bounds=bounds,
                     options={"ftol":1e-12,"gtol":3e-6,"maxiter":180,"maxls":45,"eps":1e-6})
        runs.append({"success":bool(res.success),"message":res.message,"iterations":int(res.nit),"loss":float(res.fun)})
        if best is None or res.fun<best.fun:
            best=res
    return {"theta":best.x.tolist(),"penalized_nll_per_source_event":float(best.fun),"starts":runs,
            "bounds":bounds}


def glm_fit(trials):
    xs,ys=[],[]
    for t in trials:
        w=t["windows"]
        keep=w["valid"]
        xs.append(w["glm"][keep])
        ys.append(w["hit"][keep])
    x=np.vstack(xs); y=np.concatenate(ys).astype(float)
    mean=x.mean(0); sd=np.maximum(x.std(0),1e-8)
    design=np.column_stack([np.ones(len(y)),(x-mean)/sd])
    def criterion(w):
        l=design@w
        g=design.T@(expit(l)-y)
        g[1:]+=w[1:]
        return (np.logaddexp(0.,(1-2*y)*l).sum()+.5*np.sum(w[1:]**2))/len(y),g/len(y)
    opt=minimize(criterion,np.zeros(design.shape[1]),jac=True,method="L-BFGS-B",
                 options={"ftol":1e-13,"gtol":1e-7,"maxiter":300})
    return {"theta":opt.x.tolist(),"mean":mean.tolist(),"sd":sd.tolist(),"success":bool(opt.success),
            "source_windows":len(y),"penalized_nll_per_source_window":float(opt.fun),"iterations":int(opt.nit)}


def forecast(trial,model,trained):
    window=trial["windows"]
    theta=np.array(trained["theta"])
    if model=="glm":
        return theta[0]+((window["glm"]-trained["mean"])/trained["sd"])@theta[1:]
    d,v,w,h,offsets=parameterization(model,theta)
    elo,ehi,em=trial["events"]
    ea,eb=elo@w,ehi@w
    eg=d*np.exp(em@h)
    a,b=window["a0"]@w,window["a1"]@w
    g=d*np.exp(window["m"]@h)
    safe=np.maximum(window["idx"],0)
    numerator=[]
    denominator=[]
    for delta in offsets:
        scale=np.exp(delta)
        completed=np.r_[0.,np.cumsum(logmass(ea,eb,eg*scale,v))]
        # Both numerator and denominator share the observed event-prefix likelihood.
        # Survival to the forecast start is already implicit in the interval masses.
        after=ig_logs(b,g*scale,v)[1]
        numerator.append(completed[safe]+logmass(a,b,g*scale,v))
        denominator.append(completed[safe]+after)
    return logsumexp(numerator,axis=0)-logsumexp(denominator,axis=0)


def binary(logits,outcomes):
    n=len(outcomes)
    if n==0:
        return {"n":0}
    y=outcomes.astype(float)
    p=expit(logits)
    bins=np.minimum(np.searchsorted(CAL,p,side="right")-1,len(CAL)-2)
    return {"n":n,"hits":int(y.sum()),"nll":float(np.logaddexp(0.,(1.-2*y)*logits).mean()),
            "brier":float(np.mean((p-y)**2)),"forecast":float(p.mean()),"observed":float(y.mean()),
            "accuracy":float(np.mean(np.where(logits==0,.5,(logits>0)==y))),
            "calibration":[[int((bins==i).sum()),float(p[bins==i].sum()),int(y[bins==i].sum())]
                           for i in range(len(CAL)-1)]}


def held_score(trials,model,trained):
    predicted=[forecast(t,model,trained) for t in trials]
    ws=[t["windows"] for t in trials]
    scores={"absolute":binary(np.concatenate([p[w["valid"]] for p,w in zip(predicted,ws)]),
                              np.concatenate([w["hit"][w["valid"]] for w in ws]))}
    choices,ys,exact=[],[],[]
    for a,b in itertools.combinations(range(4),2):
        clean=np.ones(len(ws[a]["t"]),dtype=bool)
        for w in ws:
            clean &= w["idx"]>=1
        age_a,age_b=ws[a]["age"],ws[b]["age"]
        clean &= (np.minimum(age_a,age_b)>=20)&(np.maximum(age_a,age_b)<=1250)
        clean &= (abs(age_a-age_b)<=10)&(ws[a]["hit"]!=ws[b]["hit"])
        choices.append((predicted[a]-predicted[b])[clean])
        ys.append(ws[a]["hit"][clean])
        exact.append((age_a==age_b)[clean])
    logits=np.concatenate(choices); y=np.concatenate(ys); mask=np.concatenate(exact)
    scores["paired"]=binary(logits,y)
    scores["exact"]=binary(logits[mask],y[mask])
    return scores


def train_fold(data,held):
    source=[t for s,traces in data.items() if s!=held for t in traces]
    packed=pack(source)
    out={"source_events":len(packed[0]),"source_trials":len(source),"models":{}}
    fitted={}
    for model in MODELS:
        tick=time.perf_counter()
        if model=="glm":
            trained=glm_fit(source)
        else:
            if model=="fixed":
                starts=[np.zeros(5)]
            elif model=="history":
                starts=[np.r_[fitted["fixed"],0.,0.]]
            elif model=="frailty":
                starts=[np.r_[fitted["fixed"],a] for a in (.18,.75)]
            else:
                starts=[np.r_[fitted["history"],.25],np.r_[fitted["frailty"][:-1],0.,0.,fitted["frailty"][-1]]]
            trained=optimize(packed,model,starts)
            fitted[model]=trained["theta"]
        seconds=time.perf_counter()-tick
        out["models"][model]={"fit":trained,"fit_seconds":seconds,"held":held_score(data[held],model,trained)}
    return out


def summary(folds):
    report={}
    for model in MODELS:
        report[model]={}
        for metric in ["absolute","paired","exact"]:
            ss=[f["models"][model]["held"][metric] for f in folds.values()]
            n=np.array([s["n"] for s in ss])
            scores={"n":int(n.sum()),"hits":sum(s["hits"] for s in ss)}
            for key in ["nll","brier","observed","forecast","accuracy"]:
                scores[key+"_macro"]=float(np.mean([s[key] for s in ss]))
                scores[key+"_pooled"]=float(np.average([s[key] for s in ss],weights=n))
            bins=np.array([s["calibration"] for s in ss]).sum(0)
            scores["pooled_calibration"]=[[int(x[0]),float(x[1]),int(x[2])] for x in bins]
            report[model][metric]=scores
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive");p.add_argument("outdir",type=Path);p.add_argument("--hold",choices=STIM)
    p.add_argument("--aggregate",action="store_true",help="Assemble the eight existing held folds without fitting")
    args=p.parse_args()
    args.outdir.mkdir(parents=True,exist_ok=True)
    data=None if args.aggregate else get_data(args.archive)
    for held in ([] if args.aggregate else [args.hold] if args.hold else STIM):
        result=train_fold(data,held)
        (args.outdir/(held+".json")).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        print(held, {m:round(t["held"]["absolute"]["nll"],6) for m,t in result["models"].items()},flush=True)
    if args.hold is None or args.aggregate:
        folds={s:json.loads((args.outdir/(s+".json")).read_text()) for s in STIM}
        payload={"archive_sha256":ARCHIVE,"settings":STIM,"calibration_edges":CAL.tolist(),
                 "folds":folds,"aggregate":summary(folds)}
        (args.outdir/"results.json").write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")
