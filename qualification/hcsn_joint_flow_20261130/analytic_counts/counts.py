"""Exact capped-count distributions and a one-parameter proper-score editor."""
import argparse
import hashlib
import importlib.util
import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.special import gammainc, log_ndtr, ndtr
from scipy.stats import poisson

HERE = Path(__file__).resolve().parent
CAP = 128
RANK = np.arange(1, CAP + 1)
FAMILY = ("boundary", "gamma")
HORIZONS = (None, .1, .25, .5)
PROTOCOL = "0c69fa25870348477ee80ac9df5d035c096aa5042195f363f96b6cc95f85c4dc"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources(parent):
    spec = importlib.util.spec_from_file_location("upstream_count_paths", parent / "history_hit/paths.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Panel:
    def __init__(self, rows, horizon=None):
        self.ids = [(r["donor"], r["sweep"]) for r in rows]
        self.donors = np.array([d for d, _ in self.ids])
        per = Counter(self.donors)
        self.weights = np.array([1 / (len(per) * per[d]) for d in self.donors])
        times = [np.array(r["ticks"], dtype=float) / r["fs"] for r in rows]
        self.prefix = np.array([np.diff(t[:4]) for t in times])
        remaining = np.array([r["stop"] / r["fs"] - t[3] for r, t in zip(rows, times)])
        self.duration = remaining if horizon is None else np.minimum(remaining, horizon)
        # The right censoring time is excluded in both the data and target.
        self.counts = np.array([np.sum(t[4:] - t[3] < limit - 1e-12) for t, limit in zip(times, self.duration)])
        self.events = self.counts[:, None] >= RANK


def candidates():
    for a, tau, cv, recent in itertools.product((0., .5, 1.5, 3.), (1., 4., 12.), (.18, .3, .48, .75, 1.1), (0., .5, 1.)):
        if a != 0 or tau == 1:
            yield (a, tau, cv, recent)


def parameters(panel, params):
    a, tau, cv, recent = params
    age = np.arange(CAP + 3)
    gaps = 1. + a * (-np.expm1(-age / tau))
    base = np.maximum(.0025, panel.prefix.sum(axis=1) / gaps[:3].sum())
    last = np.maximum(.0025, panel.prefix[:, -1]) / gaps[2]
    scale = base ** (1. - recent) * last ** recent
    return np.cumsum(gaps[3:])[None, :], (panel.duration / scale)[:, None], cv


def tails(panel, params, family):
    distance, time, cv = parameters(panel, params)
    if family == "gamma":
        return gammainc(distance / cv**2, time / cv**2)
    sd = cv * np.sqrt(time)
    mirror = 2 * distance / cv**2 + log_ndtr(-(time + distance) / sd)
    prob = ndtr((time - distance) / sd) + np.exp(mirror)
    if prob.max() > 1 + 1e-10 or np.diff(prob, axis=1).max() > 1e-10:
        raise ArithmeticError("Invalid count survival")
    return np.clip(prob, 0., 1.)


def score(panel, probs):
    return float(panel.weights @ ((probs - panel.events) ** 2).sum(axis=1))


def mixing(panel, first, second):
    change = second - first
    denom = panel.weights @ (change * change).sum(axis=1)
    if denom == 0:
        return 0.
    cov = panel.weights @ ((panel.events - first) * change).sum(axis=1)
    return float(np.clip(cov / denom, 0., 1.))


def fit(panel, valid, family):
    rows = []
    for par in candidates():
        tr = tails(panel, par, family)
        rows.append((score(panel, tr), par, tr))
    groups = [sorted([r for r in rows if (r[1][0] == 0) == static], key=lambda r: (r[0], r[1]))[:3] for static in (True, False)]
    choices = {}
    for key, group in zip(("static", "adaptive"), groups):
        dev, train, par = min((score(valid, tails(valid, p, family)), s, p) for s, p, _ in group)
        choices[key] = {"first": par, "second": par, "alpha": 0., "training": train, "development": dev}
    pairs = []
    for (_, p, tr1), (_, q, tr2) in itertools.product(*groups):
        alpha = mixing(panel, tr1, tr2)
        train = score(panel, (1-alpha)*tr1 + alpha*tr2)
        dev = score(valid, (1-alpha)*tails(valid, p, family) + alpha*tails(valid, q, family))
        pairs.append((dev, train, p, q, alpha))
    dev, train, p, q, alpha = min(pairs)
    choices["mixture"] = {"first": p, "second": q, "alpha": alpha, "training": train, "development": dev}
    return choices


def summarize(panel, prob):
    crps = ((prob - panel.events)**2).sum(axis=1)
    pred = prob.sum(axis=1)
    brier = (prob[:, 0] - panel.events[:, 0])**2
    return {"mean_capped_count": float(panel.weights @ pred), "actual_capped": float(panel.weights @ np.minimum(CAP, panel.counts)),
            "rps": float(panel.weights @ crps), "first_event_brier": float(panel.weights @ brier),
            "max_tail_at_cap": float(prob[:, -1].max()), "by_sweep": [{"donor": str(d), "sweep": int(sw), "actual": int(y),
            "expected_capped": float(m), "rps": float(s), "brier": float(b)} for (d, sw), y, m, s, b in zip(panel.ids, panel.counts, pred, crps, brier)]}


def paired(first, second):
    a, b = first["by_sweep"], second["by_sweep"]
    assert [(r["donor"],r["sweep"]) for r in a] == [(r["donor"],r["sweep"]) for r in b]
    donors = np.array([r["donor"] for r in a])
    gaps = np.array([x["rps"] - y["rps"] for x, y in zip(a, b)])
    means = np.array([np.mean(gaps[donors == d]) for d in sorted(set(donors))])
    rng = np.random.default_rng(221130)
    samples = rng.choice(means, (20000, len(means)), replace=True).mean(axis=1)
    return {"mean":float(means.mean()), "ci95":np.quantile(samples,[.025,.975]).tolist(),"improved_donors":int((means<0).sum())}


def verify(panel, opt):
    # Independent Wald draws of individual successive passages, without sampling their sum in one shot.
    rng = np.random.default_rng(221130)
    gaps = np.array([1.0, 1.3, 1.6, 1.9, 2.2, 2.5])
    cv, t = .75, 6.
    sim = np.cumsum(rng.wald(gaps, gaps**2/cv**2, (250000, len(gaps))), axis=1)
    x = np.cumsum(gaps)
    truth = ndtr((t-x)/(cv*np.sqrt(t))) + np.exp(2*x/cv**2+log_ndtr(-(x+t)/(cv*np.sqrt(t))))
    mc = (sim<t).mean(axis=0)
    if np.max(abs(mc-truth))>.004: raise ArithmeticError("Wald simulation mismatch")
    p, q = opt["first"], opt["second"]
    x, t, cv = parameters(panel, q)
    deriv = -(x/(cv*np.sqrt(2*np.pi*t))*np.exp(-((x-t)**2)/(2*cv**2*t))).sum(axis=1)
    def by_scale(log_scale):
        tt = t*np.exp(-log_scale)
        sd = cv*np.sqrt(tt)
        return (ndtr((tt-x)/sd) + np.exp(2*x/cv**2 + log_ndtr(-(tt+x)/sd))).sum(axis=1)
    delta=1e-5
    fd=(by_scale(delta)-by_scale(-delta))/(2*delta)
    err=np.max(abs(fd-deriv)/(1+abs(deriv)))
    first, second=tails(panel,p,"boundary"),tails(panel,q,"boundary")
    alpha=mixing(panel,first,second)
    direction=second-first
    curv=2*(panel.weights @ (direction**2).sum(axis=1))
    # Projected gradient at the exact reciprocal Lipschitz constant solves this scalar quadratic in one step.
    grad=2*(panel.weights @ ((first-panel.events)*direction).sum(axis=1))
    alpha_gd=float(np.clip(-grad/curv,0,1)) if curv else 0.
    if err>1e-6 or abs(alpha-alpha_gd)>1e-10: raise ArithmeticError("Derivative verification failed")
    return {"draws":len(sim),"analytic_tail":truth.tolist(),"empirical_tail":mc.tolist(),"max_mc_error":float(np.max(abs(mc-truth))),
            "max_scaled_log_time_gradient_error":float(err),"analytic_alpha":alpha,"one_step_projected_gradient_alpha":alpha_gd}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("parent",type=Path)
    ap.add_argument("stage",choices=("train","score","verify"))
    args=ap.parse_args()
    parent=args.parent
    assert digest(HERE/"PROTOCOL.md")==PROTOCOL
    src=sources(parent)
    dev=src.development(parent/"forces/adaptation")
    trainrows=[r for r in dev if r["split"]=="train"]
    validrows=[r for r in dev if r["split"]=="dev"]
    train,valid=Panel(trainrows),Panel(validrows)
    seal_path=HERE/"choices.json"
    if args.stage=="train":
        seal={"protocol_sha256":PROTOCOL,"paths_sha256":digest(parent/"history_hit/paths.py"),
              "development_sha256":digest(parent/"forces/adaptation/dev-plateaus.json"),
              "donor_split_sha256":digest(parent/"forces/adaptation/donor-split.json"),
              "training":[len(trainrows),len(set(train.donors))],"development":[len(validrows),len(set(valid.donors))],
              "models":{f:fit(train,valid,f) for f in FAMILY}}
        seal_path.write_text(json.dumps(seal,indent=2)+"\n")
        return
    seal=json.loads(seal_path.read_text())
    expected_sources = {
        "protocol_sha256": PROTOCOL,
        "paths_sha256": digest(parent/"history_hit/paths.py"),
        "development_sha256": digest(parent/"forces/adaptation/dev-plateaus.json"),
        "donor_split_sha256": digest(parent/"forces/adaptation/donor-split.json"),
    }
    if any(seal.get(key) != value for key, value in expected_sources.items()):
        raise ValueError("Source records differ from the fitted choices")
    if args.stage=="verify":
        (HERE/"checks.json").write_text(json.dumps(verify(train,seal["models"]["boundary"]["mixture"]),indent=2)+"\n")
        return
    rows=src.external(parent/"spike_jitter/trial_panel.json",parent/"renewal_null/results.json",False,parent/"forces/allen.json")
    assert set(train.donors).isdisjoint(set(valid.donors))
    assert set(r["donor"] for r in rows).isdisjoint(set(train.donors)|set(valid.donors))
    report={"choices_sha256":digest(seal_path),"panel_sha256":digest(parent/"spike_jitter/trial_panel.json"),
            "window_sha256":digest(parent/"renewal_null/results.json"),"horizons":{}}
    for h in HORIZONS:
        test=Panel(rows,h)
        m={}
        for family in FAMILY:
            for arm, choice in seal["models"][family].items():
                alpha=choice["alpha"]
                prob=(1-alpha)*tails(test,choice["first"],family)+alpha*tails(test,choice["second"],family)
                m[family+"_"+arm]=summarize(test,prob)
        rate=test.duration/np.maximum(test.prefix[:,-1],.0025)
        m["poisson_last"]=summarize(test,poisson.sf(RANK[None,:]-1,rate[:,None]))
        period = np.maximum(test.prefix[:, -1], .0025)
        before_stop = RANK[None, :] * period[:, None] < test.duration[:, None] - 1e-12
        m["periodic_last"]=summarize(test,before_stop.astype(float))
        report["horizons"][str(h)]={"sweeps":len(rows),"donors":len(set(test.donors)),"sum_actual":int(test.counts.sum()),
            "max_actual":int(test.counts.max()),"zero":int((test.counts==0).sum()),"actual_over_cap":int((test.counts>CAP).sum()),
            "results":m,"paired":{k:paired(m["boundary_mixture"],v) for k,v in m.items() if k!="boundary_mixture"}}
    (HERE/"scores.json").write_text(json.dumps(report,indent=1)+"\n")


if __name__=="__main__":
    main()
