"""Run the fixed numerical protocol and write immutable result JSON."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import time

import numpy as np
import scipy
from scipy.integrate import quad

from operators import (Law, discounted_event_count, edit_drift, identify_pair,
                       log_finite_hit, log_hit_density, log_resolvent)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rejected(call):
    try:
        call()
    except ValueError as exc:
        return str(exc)
    raise AssertionError("invalid observation unexpectedly accepted")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    start = time.perf_counter()
    rng = np.random.default_rng(20261205)
    laws = [(Law(float(rng.uniform(-2,2)), float(rng.uniform(.05,1.5))),
             float(rng.uniform(.05,3)), float(rng.uniform(.001,1)),
             float(rng.uniform(1.2,10))) for _ in range(10_000)]
    errors, single_errors, conditions, rejected_count = [], [], [], 0
    recovered = []
    for law, x, r1, ratio in laws:
        r2 = ratio*r1
        l1, l2 = log_resolvent(law,x,r1), log_resolvent(law,x,r2)
        single_errors.append(abs(edit_drift(l1,x,r1,law.sigma).mu-law.mu))
        try:
            found, condition = identify_pair(l1,l2,x,r1,r2)
        except ValueError:
            rejected_count += 1
            continue
        errors.append([abs(found.mu-law.mu), abs(found.sigma**2-law.sigma**2)])
        conditions.append(condition)
        recovered.append((law,found,x,r1,r2))
    inverse_time = time.perf_counter()-start
    assert recovered, "no valid laws recovered"
    integration_errors, holdout_errors, survival_errors, renewal_errors = [], [], [], []
    for index in np.linspace(0,len(recovered)-1,48,dtype=int):
        law, found, x, r1, r2 = recovered[index]
        holdout_errors.append(abs(log_resolvent(law,1.3*x,1.7*r2)
                                  -log_resolvent(found,1.3*x,1.7*r2)))
        for horizon in (.15,.8,3.):
            for rate in (0.,r1):
                value = math.exp(log_finite_hit(found,x,horizon,rate))
                # Independent integral of the density, not the CDF formula.
                integral, _ = quad(lambda t: math.exp(log_hit_density(law,x,t)-rate*t),
                                   0,horizon,epsabs=1e-11,epsrel=1e-11,limit=300)
                integration_errors.append(abs(value-integral))
            survival = -math.expm1(log_finite_hit(found,x,horizon))
            survival_errors.append(abs(survival-(1-math.exp(log_finite_hit(law,x,horizon)))))
        count = discounted_event_count(found,x,1.1*x,.3,r1)
        first = math.exp(log_resolvent(law,x,r1))
        cycle = math.exp(-r1*.3+log_resolvent(law,1.1*x,r1))
        renewal_errors.append(abs(count-first-cycle*count))
    reference = Law(-.3,.7)
    l1,l2 = log_resolvent(reference,.8,.2),log_resolvent(reference,.8,.8)
    invalid = {
        "equal_discounts": lambda: identify_pair(l1,l2,.8,.2,.2),
        "reversed_transform": lambda: identify_pair(l2,l1,.8,.2,.8),
        "negative_variance": lambda: identify_pair(-.5,-2.,1.,.2,.4),
        "ill_conditioned": lambda: identify_pair(l1,log_resolvent(reference,.8,.2*(1+1e-12)),.8,.2,.2*(1+1e-12)),
        "finite_horizon_pair": lambda: identify_pair(l1,l2,.8,.2,.8,observation_horizon=.5),
        "finite_horizon_single": lambda: edit_drift(l1,.8,.2,.7,observation_horizon=.5),
        "unit_probability": lambda: edit_drift(0.,.8,.2,.7),
        "nonfinite_log": lambda: edit_drift(-math.inf,.8,.2,.7),
    }
    rejections = {name:rejected(call) for name,call in invalid.items()}
    alias = [edit_drift(math.log(.4),1.,.3,s) for s in (.3,.9)]
    alias_result = [{"mu":a.mu,"sigma":a.sigma,"resolvent":math.exp(log_resolvent(a,1.,.3)),
                     "hit_by_1":math.exp(log_finite_hit(a,1.,1.))} for a in alias]
    censored = [log_finite_hit(reference,.8,.5,r) for r in (.2,.8)]
    try:
        wrong, condition = identify_pair(*censored,.8,.2,.8)
        truncation = {"bypassed_provenance":"accepted_wrong_law", "mu":wrong.mu,
                      "sigma":wrong.sigma,"condition":condition}
    except ValueError as exc:
        truncation = {"bypassed_provenance":"rejected", "reason":str(exc)}
    truncation.update({"true_mu":reference.mu,"true_sigma":reference.sigma,
                       "truncated_log_transforms":censored})
    # Finite q can underflow; log observations must retain information.
    extreme = Law(2.,.05)
    extreme_logs = [log_resolvent(extreme,3.,r) for r in (.2,.8)]
    extreme_found, extreme_condition = identify_pair(*extreme_logs,3.,.2,.8)
    rng = np.random.default_rng(20261206)
    empirical = []
    for seed in range(20):
        times = rng.wald(1.2/.4,1.2**2/.8**2,50_000)
        logs = [math.log(float(np.mean(np.exp(-r*times)))) for r in (.2,.8)]
        try:
            found,condition = identify_pair(*logs,1.2,.2,.8)
            empirical.append({"replicate":seed,"mu":found.mu,"sigma":found.sigma,
                              "condition":condition})
        except ValueError as exc:
            empirical.append({"replicate":seed,"rejected":str(exc)})
    errors = np.array(errors)
    result = {
        "schema":"hepta.resolvent-inverse-verification.v1",
        "base_commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        "source_sha256":{name:digest(Path(__file__).parent/name) for name in ("operators.py","verify.py","PROTOCOL.md")},
        "versions":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__},
        "random_laws":{"count":len(laws),"accepted":len(errors),"rejected":rejected_count,
                       "max_mu_error":float(errors[:,0].max()),"max_variance_error":float(errors[:,1].max()),
                       "max_single_drift_error":max(single_errors),"max_condition":max(conditions)},
        "independent_checks":{"law_count":48,"density_integrals":len(integration_errors),
                              "max_finite_hit_error":max(integration_errors),
                              "max_holdout_log_transform_error":max(holdout_errors),
                              "max_survival_error":max(survival_errors),
                              "max_renewal_identity_residual":max(renewal_errors)},
        "rejection_cases":rejections,"single_transform_alias":alias_result,
        "truncation":truncation,
        "underflow":{"log_transforms":extreme_logs,"ordinary_transforms":[math.exp(v) for v in extreme_logs],
                     "recovered_mu":extreme_found.mu,"recovered_sigma":extreme_found.sigma,
                     "condition":extreme_condition},
        "empirical_uncensored":{"events_per_replicate":50_000,"true_mu":-.4,"true_sigma":.8,"rows":empirical},
        "wall_seconds":{"generation_and_10000_inverse_checks":inverse_time,"complete":time.perf_counter()-start},
        "scope":"local generator identification; no task accuracy or end-to-end training claim",
    }
    assert errors[:,0].max() < 1e-7 and errors[:,1].max() < 1e-7
    assert max(integration_errors) < 1e-8 and max(holdout_errors) < 1e-6
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ("random_laws","independent_checks","truncation","wall_seconds")},indent=2))


if __name__ == "__main__":
    main()
