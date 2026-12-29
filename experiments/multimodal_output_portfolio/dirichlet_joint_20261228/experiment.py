"""Predeclared synthetic adaptive coverage and multi-atom risk comparisons."""

import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy
from scipy.special import gammaln, xlogy

from dirichlet_joint import dirichlet_joint_bounds, entropic_value, reverse_kl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "robust_joint_20261228"))
from robust_joint import anytime_tv_radius, tv_entropic_bounds


def adaptive_coverage():
    rng=np.random.default_rng(721010)
    trials,steps,alpha,row_count=256,4096,.05,4
    size=np.array([2,3,4,5])
    truth=np.array([[.001,.999,0,0,0],[0,.02,.98,0,0],
                    [.0001,.0099,.09,.9,0],[.0001,.0009,.009,.09,.9]])
    active=np.arange(5)[None,:]<size[:,None]
    cumulative=np.cumsum(truth,axis=1)
    cumulative[:,-1]=1
    rewards=np.zeros((4,5))
    for row,k in enumerate(size):
        rewards[row,:k]=np.linspace(-1,1,k)
    counts=np.zeros((trials,4,5),dtype=np.int64)
    visits=np.zeros((trials,4),dtype=np.int64)
    maximum=np.zeros(trials)
    ids=np.arange(trials)
    threshold=np.log(row_count/alpha)
    for step in range(steps):
        if step<row_count:
            row=np.full(trials,step)
        else:
            score=(counts*rewards[None,:,:]).sum(-1)/np.maximum(1,visits)
            row=np.argmax(score,axis=1)
            row=np.where(rng.random(trials)<.25,rng.integers(row_count,size=trials),row)
        # Row choice is complete before this outcome random draw.
        observed=(rng.random(trials)[:,None]>cumulative[row]).sum(-1)
        counts[ids,row,observed]+=1
        visits[ids,row]+=1
        current=counts[ids,row]
        n=visits[ids,row]
        normalizer=((gammaln(current+.5)-gammaln(.5))*active[row]).sum(-1)
        normalizer+=gammaln(size[row]*.5)-gammaln(n+size[row]*.5)
        log_e=normalizer-xlogy(current,truth[row]).sum(-1)
        maximum=np.maximum(maximum,log_e)
    failed=maximum>threshold+1e-10
    return {"trials":trials,"visits_per_trial":steps,"row_support_sizes":size.tolist(),
            "alpha_per_whole_trial":alpha,"anytime_family_failures":int(failed.sum()),
            "failed_trial_indices":np.flatnonzero(failed).tolist(),
            "largest_log_e":float(maximum.max()),"threshold_log_e":float(threshold),
            "final_min_row_visits":int(visits.min()),"final_max_row_visits":int(visits.max()),
            "still_unseen_declared_atoms":int(((counts==0)&active[None,:,:]).sum()),
            "interpretation":"finite simulation of a time-uniform theorem; not proof of nominal coverage"}


def risk_comparisons():
    rng=np.random.default_rng(721011)
    repeats,alpha,eta,safe=64,.05,1.,.4
    rows=[]
    for size in (3,4,5):
        payoff=np.r_[-8.,np.linspace(.8,1.5,size-1)]
        good=np.arange(1,size,dtype=float)
        good/=good.sum()
        for n in (256,16384,262144,1048576):
            tv_radius=anytime_tv_radius(n,size,1,alpha)
            for bad_probability in (0.,.0001,.0005):
                truth=np.r_[bad_probability,(1-bad_probability)*good]
                sampled=rng.multinomial(n,truth,size=repeats)
                choices=np.empty((repeats,3),dtype=bool)
                misses=0
                for index,counts in enumerate(sampled):
                    bounds=dirichlet_joint_bounds(counts,payoff,eta=eta,row_count=1,alpha=alpha)
                    tv=tv_entropic_bounds(counts/n,payoff,eta,tv_radius)
                    choices[index]=bounds.nominal>safe,tv.lower>safe,bounds.lower>safe
                    misses+=reverse_kl(counts/n,truth)>bounds.radius+1e-10
                true_ce=entropic_value(truth,payoff,eta)
                row={"support_size":size,"n":n,"p_bad":bad_probability,
                     "payoffs":payoff.tolist(),"true_law":truth.tolist(),
                     "repeats":repeats,"true_continue_ce":true_ce,
                     "zero_bad_count_samples":int((sampled[:,0]==0).sum()),
                     "dirichlet_law_interval_misses":int(misses)}
                for column,name in enumerate(("empirical","tv","dirichlet")):
                    rate=float(choices[:,column].mean())
                    chosen=np.where(choices[:,column],true_ce,safe)
                    row[name]={"continue_rate":rate,
                               "mean_conditional_regret":float((max(safe,true_ce)-chosen).mean()),
                               "empirical_training_mixture_root_ce":entropic_value(
                                   np.r_[1-rate,rate*truth],np.r_[safe,payoff],eta)}
                rows.append(row)
    return rows


def main():
    started=time.perf_counter()
    folder=Path(__file__).resolve().parent
    sources=["dirichlet_joint.py","test_dirichlet_joint.py","experiment.py"]
    baseline=folder.parent/"robust_joint_20261228"/"robust_joint.py"
    result={"version":"dirichlet-joint-v1","base_commit":"dcf21de7635ae7f295f87748bee040bc49f62bd5",
            "seeds":{"adaptive":721010,"comparisons":721011},
            "runtime":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__},
            "source_sha256":{name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in sources},
            "tv_baseline_sha256":hashlib.sha256(baseline.read_bytes()).hexdigest(),
            "adaptive_coverage":adaptive_coverage(),"comparisons":risk_comparisons(),
            "limitations":["externally fixed complete finite joint support and conditional kernel required",
                           "fixed positive Dirichlet prior and predeclared row family",
                           "synthetic multinomial sufficient statistics, no natural generation",
                           "64 training repetitions estimate policy-mixture root CE, not all training datasets",
                           "nominal alpha applies separately to each row experiment / whole adaptive trial",
                           "F64 values have no directed-rounding statistical guarantee"]}
    result["elapsed_seconds"]=time.perf_counter()-started
    (folder/"results.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"adaptive_coverage":result["adaptive_coverage"],
                      "comparisons":len(result["comparisons"]),"elapsed_seconds":result["elapsed_seconds"]}))


if __name__=="__main__":
    main()
