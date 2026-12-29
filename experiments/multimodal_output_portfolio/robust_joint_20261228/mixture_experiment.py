"""Compare empirical, TV, and Beta-mixture choices on identical synthetic counts."""

import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.special import betaln, xlogy, xlog1py

from binary_mixture import binary_joint_bounds
from robust_joint import anytime_tv_radius, entropic_value, tv_entropic_bounds


def coverage():
    rng = np.random.default_rng(721006)
    probabilities = np.tile([0,.0001,.0005,.002,.02,.3,.8,1],32)
    n = np.arange(1,4097)[None,:]
    counts = np.cumsum(rng.random((256,4096)) < probabilities[:,None],axis=1)
    p = probabilities[:,None]
    log_e = (betaln(counts+.5,n-counts+.5)-betaln(.5,.5)
             -xlogy(counts,p)-xlog1py(n-counts,-p))
    failures = np.any(log_e > np.log(1/.05)+1e-10,axis=1)
    return {"trials":256,"visits_per_trial":4096,"alpha_per_trial":.05,
            "anytime_failures":int(failures.sum()),
            "largest_log_e":float(log_e.max()),"threshold_log_e":float(np.log(20)),
            "scope":"finite-horizon coverage diagnostic; theorem is time-uniform"}


def main():
    started = time.perf_counter()
    rng = np.random.default_rng(721007)
    repeats, eta, safe, payoffs = 512,1.0,.4,[-8.0,1.5]
    rows=[]
    for n in [256,2048,16384,65536,262144,1048576]:
        radius=anytime_tv_radius(n,2,1,.05)
        for p in [0,.0001,.0005,.002,.01]:
            bad=rng.binomial(n,p,size=repeats)
            cache={}
            true_ce=entropic_value([p,1-p],payoffs,eta)
            for k in set(map(int,bad)):
                empirical=[k/n,1-k/n]
                tv=tv_entropic_bounds(empirical,payoffs,eta,radius)
                mixture=binary_joint_bounds((k,n-k),payoffs,eta=eta,row_count=1,alpha=.05)
                cache[k]=(tv.nominal>safe,tv.lower>safe,mixture.lower>safe,
                          mixture.probability_lower<=p<=mixture.probability_upper)
            choices=np.array([cache[int(k)] for k in bad],dtype=bool)
            row={"n":n,"p_bad":p,"repeats":repeats,"true_continue_ce":true_ce,
                 "zero_bad_count_samples":int((bad==0).sum()),
                 "mixture_interval_misses":int((~choices[:,3]).sum())}
            for i,name in enumerate(["empirical","tv","mixture"]):
                rate=float(choices[:,i].mean())
                values=np.where(choices[:,i],true_ce,safe)
                row[name]={"continue_rate":rate,
                           "mean_conditional_regret":float((max(safe,true_ce)-values).mean()),
                           "empirical_training_mixture_root_ce":entropic_value(
                               [1-rate,rate*p,rate*(1-p)],[safe]+payoffs,eta)}
            rows.append(row)
    folder=Path(__file__).resolve().parent
    names=["robust_joint.py","binary_mixture.py","test_binary_mixture.py","mixture_experiment.py"]
    result={"version":"binary-mixture-v1","seeds":[721006,721007],
            "source_sha256":{name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in names},
            "runtime":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__},
            "coverage":coverage(),"comparisons":rows,
            "sampling":"binomial sufficient statistics; no claim to execute n physical generations",
            "limitations":["exactly two externally declared complete atoms and fixed conditional kernel",
                           "numerical root finding has no directed-rounding guarantee",
                           "root CE uses empirical mixture over 512 training count repetitions",
                           "better uncertainty treatment does not prove natural generator efficacy"]}
    result["elapsed_seconds"]=time.perf_counter()-started
    (folder/"mixture_results.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"coverage":result["coverage"],"elapsed_seconds":result["elapsed_seconds"],
                      "comparisons":len(rows)}))


if __name__=="__main__":
    main()
