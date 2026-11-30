"""Frozen donor-weighted, within-trial renewal-interval permutation test."""
import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ENDPOINTS = ("primary","burn2","early","late")
B = 19999
TIE = 1e-13
FROZEN = "6379aaef199dd47773b6052961dca99099c58c07c42bc6360884952d909c8124"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plateau(current):
    baseline = np.median(current[:50])
    amplitude = float(np.percentile(current-baseline,98))
    near = np.flatnonzero(np.abs(current-baseline-amplitude) <= max(1.,.01*amplitude))
    info = {"baseline_pA":float(baseline),"amplitude_pA":amplitude}
    if amplitude < 10 or not len(near):
        return info|{"excluded":"small amplitude"}
    longest = max(np.split(near,np.flatnonzero(np.diff(near)!=1)+1),key=len)
    if len(longest)<80:
        return info|{"excluded":"short plateau"}
    lo,hi = int(longest[0])+2,int(longest[-1])-1
    spread = float(np.ptp(current[lo:hi]))
    info.update(raw_plateau_bins=len(longest),start_bin=lo,stop_bin_exclusive=hi,current_range_pA=spread)
    return info if spread <= 1e-4 else info|{"excluded":"varying current"}


def trial_contribution(spikes, number, donor, sweep):
    d = np.diff(spikes)
    m = len(d)
    k = m//2
    assert len(spikes)>=6 and d.min()>2
    mean = np.mean(d)
    obs = float((d[-k:].sum()-d[:k].sum())/(k*mean))
    # The sum of all ISIs telescopes in physical time for every ordering.
    observed_error = float((4/k+abs(obs)*2/m)/(mean-2/m))
    permutation_error = float((4+2/k)/(mean-2/m))
    rng = np.random.default_rng(np.random.SeedSequence([20261130,610,number,int(donor),sweep]))
    shuffled = rng.permuted(np.broadcast_to(d,(B,m)),axis=1)
    null = (shuffled[:,-k:].sum(axis=1)-shuffled[:,:k].sum(axis=1))/(k*mean)
    return {"first_tick":int(spikes[0]),"last_tick":int(spikes[-1]),"isis":m,"k":k,
            "score":obs,"observed_guard":observed_error,"permuted_guard":permutation_error,
            "early_mean_ticks":float(d[:k].mean()),"late_mean_ticks":float(d[-k:].mean())}, null


def evaluate(rows, fold, choices, cache):
    number = ENDPOINTS.index(fold)
    per = {}
    nullsum = {}
    for trial in rows:
        if "excluded" in trial:
            continue
        donor,sw = trial["donor"], trial["sweep"]
        ident = (donor,sw)
        box = trial["windows"][fold]
        grid = np.asarray(trial["ticks"],dtype=np.int64)
        ok = (grid>=box[0])&(grid<box[1])
        for i in trial["near_edges"][fold]:
            if (donor,sw,i) in choices:
                ok[i] = choices[(donor,sw,i)]
        events = grid[ok]
        if fold=="burn2":
            events = events[2:]
        if len(events)<6:
            continue
        key = ident+tuple(events)
        if key not in cache:
            cache[key] = trial_contribution(events,number,donor,sw)
        vals,null = cache[key]
        per[ident] = vals
        if donor not in nullsum:
            nullsum[donor] = np.zeros(B)
        nullsum[donor]+=null
    if not per:
        return {"donors":0,"sweeps":0,"nominal_p":1.,"guard_p":1.},[]
    counts = Counter(d for d,s in per)
    donors = sorted(counts)
    def avg(column):
        return {d:sum(row[column] for (donor,s),row in per.items() if donor==d)/counts[d] for d in donors}
    donor_scores = avg("score")
    scores = np.array(list(donor_scores.values()))
    obs = float(scores.mean())
    E = float(np.mean(list(avg("observed_guard").values())))
    G = float(np.mean(list(avg("permuted_guard").values())))
    sample = np.mean([nullsum[d]/counts[d] for d in donors],axis=0)
    nominal = int(np.count_nonzero(np.abs(sample)>=abs(obs)-TIE))
    guarded = int(np.count_nonzero(np.abs(sample)>=max(0,abs(obs)-E-G)-TIE))
    case = {"sweeps":len(per),"donors":len(donors),"spikes":sum(r["isis"]+1 for r in per.values()),
            "intervals":sum(r["isis"] for r in per.values()),"donor_equal_contrast":obs,
            "donor_positive":int(np.sum(scores>0)),"sweep_positive":sum(r["score"]>0 for r in per.values()),
            "donor_summaries":{d:{"sweeps":counts[d],"contrast":donor_scores[d]} for d in donors},
            "observed_clock_error_bound":E,"permutation_clock_error_bound":G,
            "permutation_null_range":[float(sample.min()),float(sample.max())],
            "permutation_null_sd":float(np.std(sample,ddof=1)),
            "null_extreme":nominal,"nominal_p":(nominal+1)/(B+1),
            "guard_extreme":guarded,"guard_p":(guarded+1)/(B+1)}
    if fold=="primary":
        signs = np.array(list(itertools.product((-1,1),repeat=len(scores))))
        flipped = np.abs(signs@scores/len(scores))
        case["donor_reversal"] = {"assignments":len(signs),
            "extreme":int(np.sum(flipped>=abs(obs)-TIE)), "exact_p":float(np.mean(flipped>=abs(obs)-TIE)),
            "clock_guarded_p":float(np.mean(flipped>=max(0,abs(obs)-2*E)-TIE))}
        case["leave_one_donor_out_range"] = [float(f((scores.sum()-scores)/(len(scores)-1))) for f in (min,max)]
    return case,[{"donor":d,"sweep":s,**vals} for (d,s),vals in per.items()]


def holm(vals):
    order = np.argsort(vals,kind="stable")
    raw = np.asarray(vals)[order]*(len(vals)-np.arange(len(vals)))
    adj = np.empty(len(vals))
    adj[order] = np.minimum(1.,np.maximum.accumulate(raw))
    return adj.tolist()


def analyze(panel, compressed, out):
    assert sha(HERE/"PROTOCOL.md")==FROZEN
    currents = json.loads(compressed.read_text())
    assert sha(panel)==currents["trial_panel_sha256"]
    trials = json.loads(panel.read_text())["trials"]
    public = {(t["donor"],t["sweep"]):t for t in trials if t["stimulus"]=="Long Square"}
    rows=[]
    for rec in currents["currents"]:
        d,sw=rec["donor"],rec["sweep"]
        orig=public.pop((d,sw))
        fs=rec["fs"]
        assert fs==orig["fs"] and fs%200==0 and orig["n"]==rec["bins"]
        dt=fs//200
        current = np.concatenate([np.repeat(v,n) for n,v in rec["current_pA_runs"]])
        assert len(current)==rec["bins"] and hashlib.sha256(current.astype("<f8").tobytes()).hexdigest()==rec["raw_current_float64_le_sha256"]
        grid=np.array(orig["grid"],dtype=np.int64)
        assert np.max(np.abs(np.asarray(orig["true"])*fs-grid),initial=0)<1e-7
        marks=plateau(current)
        row={"donor":d,"sweep":sw,"fs":fs,**marks}
        if "excluded" not in marks:
            a,b=marks["start_bin"]*dt,marks["stop_bin_exclusive"]*dt
            assert (a+b)%2==0
            mid=(a+b)//2
            windows={"primary":[a,b],"burn2":[a,b],"early":[a,mid],"late":[mid,b]}
            row.update(ticks=grid.tolist(),windows=windows,near_edges={},spike_counts={})
            for name,(lo,hi) in windows.items():
                ix = np.flatnonzero((np.abs(grid-lo)<=1)|(np.abs(grid-hi)<=1))
                row["near_edges"][name]=ix.tolist()
                row["spike_counts"][name]=int(((grid>=lo)&(grid<hi)).sum())
        rows.append(row)
    assert len(rows)==82 and not public
    scores={}
    for fold in ENDPOINTS:
        cache={}
        base,per=evaluate(rows,fold,{},cache)
        ambiguous=[(r["donor"],r["sweep"],i) for r in rows if "excluded" not in r for i in r["near_edges"][fold]]
        edge_docs=[{"donor":donor,"sweep":sw,"index":i,"tick":
                    next(r["ticks"][i] for r in rows if r["donor"]==donor and r["sweep"]==sw)} for donor,sw,i in ambiguous]
        branches=[]
        if len(ambiguous)<=8:
            if not ambiguous:
                branches=[{"include":[],"guard_p":base["guard_p"]}]
            else:
                for sign in itertools.product((False,True),repeat=len(ambiguous)):
                    val,_=evaluate(rows,fold,dict(zip(ambiguous,sign)),cache)
                    branches.append({"include":list(sign),"guard_p":val["guard_p"]})
            bound=max(v["guard_p"] for v in branches)
        else:
            stable=[r for r in rows if "excluded" not in r and not r["near_edges"][fold]]
            val,_=evaluate(stable,fold,{},cache)
            branches=[{"unambiguous_only":True,"guard_p":val["guard_p"]}]
            bound=1.
        scores[fold]={**base,"boundary_ambiguities":edge_docs,"membership_assignments":branches,
                      "membership_and_clock_guard_p":bound,"trial_results":per}
    a=holm([scores[k]["nominal_p"] for k in ENDPOINTS])
    b=holm([scores[k]["membership_and_clock_guard_p"] for k in ENDPOINTS])
    for i,k in enumerate(ENDPOINTS):
        scores[k].update(holm_nominal_p=a[i],holm_guard_p=b[i])
    stripped=[{k:v for k,v in row.items() if k!="ticks"} for row in rows]
    result={"protocol_sha256":FROZEN,"panel_sha256":sha(panel),"current_replay_sha256":sha(compressed),
            "permutations":B,"numpy_version":np.__version__,"source_candidates":len(rows),
            "acquisition_rates_hz":dict(Counter(r["fs"] for r in rows)),
            "plateau_criteria_counts":dict(Counter(r.get("excluded","passed") for r in rows)),"endpoints":scores,
            "candidate_rows":stripped}
    out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel",type=Path)
    parser.add_argument("--current",type=Path,default=HERE/"current_panel.json")
    parser.add_argument("--out",type=Path,default=HERE/"results.json")
    args=parser.parse_args()
    analyze(args.panel,args.current,args.out)
