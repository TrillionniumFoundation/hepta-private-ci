"""Paired, same-time conditional prediction across EPFL 2007 Challenge A repeats."""
import argparse
import hashlib
import itertools
import json
import zipfile
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import expit

STIMULI = ["00", "04", "05", "06", "08", "09", "11", "12"]
AGE = [2, 5, 20, 100]
CURRENT = [1, 5, 20, 100]
HISTORY = [10, 50, 200]
MODELS = {
    "baseline": list(range(13)),
    "history": list(range(17)),
    "sham": list(range(13)) + list(range(17,21)),
    "voltage": list(range(13)) + [21,22],
    "voltage_history": list(range(17)) + [21,22],
}
FEATURES = (["contrast_r0", "contrast_r1", "contrast_r2"]
            + [f"latest_age_decay_{t}ms" for t in AGE] + ["log_latest_age_ms"]
            + ["window_current_mean"] + [f"recent_current_{t}ms" for t in CURRENT]
            + ["log_previous_ISI_ms"] + [f"own_history_{t}ms" for t in HISTORY]
            + ["sham_log_previous_ISI_ms"] + [f"sham_history_{t}ms" for t in HISTORY]
            + ["last_voltage_mV", "last_dVdt_mV_per_ms"])
ARCHIVE = "fe228e9794bb9825f5e8e914d48eae9a3f4fdbad8023e00fe45f1d6b248dd95d"


def event_state(spikes, time):
    """Query history at time-, excluding the latest spike from its own reset history."""
    ix = np.searchsorted(spikes, time, side="left") - 1
    last = np.maximum(ix, 0)
    prior = np.maximum(ix - 1, 0)
    gaps = (spikes[last]-spikes[prior]) * .2
    features = [np.log(np.clip(gaps, .2, 250))]
    for tau in HISTORY:
        before = np.zeros(len(spikes))
        decay = np.exp(-np.diff(spikes)*.2/tau)
        for k, weight in enumerate(decay, 1):
            before[k] = (1 + before[k-1])*weight
        features.append(before[last])
    return ix >= 1, time - spikes[last], np.column_stack(features)


def trace_features(v, spikes, rep):
    assert np.array_equal(v[:,0], np.arange(len(v)))
    assert np.all(np.diff(spikes) > 0) and np.all((spikes >= 0) & (spikes < len(v)))
    time = np.arange(2500, len(v)-9, 10)
    valid, age_samples, hist = event_state(spikes,time)
    age_ms = np.maximum(age_samples*.2, .2)
    e = np.searchsorted(spikes,time+10) > np.searchsorted(spikes,time)
    current = v[:,1]
    cs = np.r_[0., np.cumsum(current)]
    nuisance = [np.full(time.size, int(rep==j)) for j in range(3)]
    nuisance.extend(np.exp(-age_ms/t) for t in AGE)
    nuisance += [np.log(age_ms), (cs[time+10]-cs[time])/10]
    for tau in CURRENT:
        weight = np.exp(-.2/tau)
        causal = lfilter([1-weight], [1.,-weight], current)
        nuisance.append(causal[time-1])
    voltage = np.column_stack([v[time-1,2], (v[time-1,2] - v[time-6,2])])
    return {"time":time, "valid":valid, "age":age_samples, "hist":hist,
            "base":np.column_stack(nuisance),"voltage":voltage,"event":e}


def features(archive):
    data = {}
    with zipfile.ZipFile(archive) as z:
        for stim in STIMULI:
            trials, references = [], []
            for rep in range(4):
                base = f"ChallengeA/training/{stim}-{rep}"
                v = np.loadtxt(z.open(base+".voltage"))
                tags = np.loadtxt(z.open(base+".spiketimes"), ndmin=2)
                s = tags[:,0].astype(int)
                assert np.array_equal(s,tags[:,0])
                tr = trace_features(v,s,rep)
                trials.append(tr)
                references.append({"events":len(s), "samples":len(v)})
            records, ys, lags, meta = [], [], [], []
            for a,b in itertools.combinations(range(4),2):
                u,w = trials[a],trials[b]
                c,d = [trials[i] for i in range(4) if i not in (a,b)]
                lag = abs(u["age"]-w["age"])
                valid = u["valid"] & w["valid"] & c["valid"] & d["valid"]
                valid &= (np.minimum(u["age"],w["age"]) >= 20)
                valid &= (np.maximum(u["age"],w["age"]) <= 1250) & (lag <= 10)
                keep = valid & (u["event"] != w["event"])
                assert np.array_equal(u["time"],w["time"])
                row = np.column_stack((u["base"]-w["base"],u["hist"]-w["hist"],
                                       c["hist"]-d["hist"],u["voltage"]-w["voltage"]))
                records.append(row[keep])
                ys.append(u["event"][keep])
                lags.append(lag[keep])
                meta.append({"pair":[a,b],"eligible_windows":int(valid.sum()),
                             "discordant":int(keep.sum()),"exact_discordant":int((keep&(lag==0)).sum())})
            data[stim] = {"x":np.vstack(records),"y":np.concatenate(ys).astype(float),
                          "lags":np.concatenate(lags),"pairs":meta, "source":references}
    return data


def fit(x, y):
    scale = np.sqrt(np.mean(x*x,axis=0))
    scale[scale<1e-12] = 1.
    z = x/scale
    def obj(w):
        logit = z@w
        return (np.sum(np.logaddexp(0.,logit)-y*logit)+.5*(w@w),
                z.T@(expit(logit)-y)+w)
    opt = minimize(obj, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B",
                   options={"ftol":1e-14, "gtol":1e-8, "maxiter":1000,"maxls":60})
    if not opt.success:
        raise RuntimeError(opt.message)
    return opt.x/scale, float(np.max(abs(obj(opt.x)[1])))


def score(logit,y):
    return {"n":len(y),
        "nll":float(np.mean(np.logaddexp(0.,logit)-y*logit)) if len(y) else None,
        "acc":float(np.mean(np.where(logit==0.,.5,(logit>0)==y))) if len(y) else None}


def run(archive):
    sha = hashlib.sha256(Path(archive).read_bytes()).hexdigest()
    if sha != ARCHIVE:
        raise ValueError(f"Unregistered archive SHA-256 {sha}")
    data = features(archive)
    rows = {}
    for held, test in data.items():
        others = [tr for s,tr in data.items() if s!=held]
        x = np.vstack([tr["x"] for tr in others])
        y = np.concatenate([tr["y"] for tr in others])
        held_models = {}
        for label, ids in MODELS.items():
            w,max_gradient = fit(x[:,ids],y)
            logit = test["x"][:,ids]@w
            modes = {"all":np.ones(len(logit),bool), "exact":test["lags"]==0, "near":test["lags"]>0}
            held_models[label] = {"weight":w.tolist(), "max_fit_gradient":max_gradient,
                "scores":{k:score(logit[m],test["y"][m]) for k,m in modes.items()}}
        rows[held] = {"pair_counts":test["pairs"],"source":test["source"],"models":held_models}
    aggregate = {}
    for mode in ("all","exact","near"):
        aggregate[mode] = {}
        for label in MODELS:
            scores=[r["models"][label]["scores"][mode] for r in rows.values()]
            useful=[s for s in scores if s["n"]>0]
            if not useful:
                continue
            counts=np.array([s["n"] for s in useful])
            agg = {f"{key}_{how}":float(np.average([s[key] for s in useful],
                                                     weights=counts if how=="pooled" else None))
                   for key in ["nll","acc"] for how in ["macro","pooled"]}
            aggregate[mode][label] = {"settings":len(useful), "n":int(counts.sum()), **agg}
    return {"archive_sha256":sha,"features":FEATURES,"model_columns":MODELS,"folds":rows,"aggregate":aggregate}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("output")
    args=p.parse_args()
    result=run(args.archive)
    Path(args.output).write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps(result["aggregate"],indent=2))
