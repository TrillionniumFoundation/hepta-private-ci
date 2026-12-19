#!/usr/bin/env python3
"""Independent simplex enumeration and Decimal checks; no model/data training."""
from decimal import Decimal, localcontext
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import time

import belief_robustness as subject


def compositions(total, size):
    if size == 1:
        yield (total,)
        return
    for first in range(total + 1):
        for tail in compositions(total-first, size-1):
            yield (first,) + tail


def reference_ce(values, probability, eta):
    with localcontext() as context:
        context.prec = 90
        x = [Decimal(str(v)) for v in values]
        p = [Decimal(str(v)) for v in probability]
        total = sum(p)
        p = [v/total for v in p]
        e = Decimal(str(eta))
        if e == 0:
            return float(sum(a*b for a,b in zip(x,p)))
        moment = sum(w * (-e*v).exp() for v,w in zip(x,p))
        return float(-moment.ln()/e)


def main():
    start = time.perf_counter()
    maximum = {"decimal": 0., "enumerated_lower": 0., "enumerated_upper": 0.,
               "tv_bound_excess": 0., "common_hidden_static_variation": 0.}
    checks = {"decimal_cases": 0, "simplex_cases": 0, "simplex_distributions": 0,
              "sensitivity_pairs": 0, "invalid_inputs": 0}
    problems = [
        ([0., .1, .6, 1.], [0, 2, 3, 3], 8),
        ([1., 1., .2], [2, 4, 2], 8),
        ([-.5, 0., .5], [8, 0, 0], 8),
        ([.3], [8], 8),
    ]
    for values, counts, grid in problems:
        probability = [v/grid for v in counts]
        distributions = list(compositions(grid, len(values)))
        for radius_count in (0, 1, 4, 8):
            radius = radius_count/grid
            feasible = [tuple(v/grid for v in q) for q in distributions
                        if sum(abs(a-b) for a,b in zip(q,counts)) <= 2*radius_count]
            for eta in (0., 1e-12, .5, 4., 1000.):
                actual = subject.robust_interval(values, probability, eta, radius)
                reference = [reference_ce(values,q,eta) for q in feasible]
                for field, expected in (("lower",min(reference)),("upper",max(reference))):
                    error = abs(actual[field]-expected)
                    maximum["enumerated_"+field] = max(maximum["enumerated_"+field],error)
                    if error > 2e-12:
                        raise AssertionError(("simplex extrema",values,probability,eta,radius,field,error))
                if actual["worst_tv"] > radius+1e-12 or actual["best_tv"] > radius+1e-12:
                    raise AssertionError("TV feasibility")
                if not actual["lower"]-2e-12 <= actual["nominal"] <= actual["upper"]+2e-12:
                    raise AssertionError("nominal containment")
                expected = reference_ce(values,probability,eta)
                error = abs(actual["nominal"]-expected)
                maximum["decimal"] = max(maximum["decimal"],error)
                if error > 2e-12:
                    raise AssertionError("Decimal CE reference")
                checks["decimal_cases"] += 1
                checks["simplex_cases"] += 1
                checks["simplex_distributions"] += len(feasible)
    rng = random.Random(980121)
    for iteration in range(200):
        n = rng.randint(2,6)
        p0,q0 = [rng.randint(0,20) for _ in range(n)], [rng.randint(0,20) for _ in range(n)]
        if sum(p0)==0: p0[0]=1
        if sum(q0)==0: q0[0]=1
        p,q = [x/sum(p0) for x in p0],[x/sum(q0) for x in q0]
        values = [rng.randint(-5,5)/5 for _ in range(n)]
        radius = subject.tv_distance(p,q)
        for eta in (0.,1e-12,.5,4.,1000.):
            error = abs(reference_ce(values,p,eta)-reference_ce(values,q,eta))
            bound = subject.sensitivity_bound(max(values)-min(values),eta,radius)
            maximum["tv_bound_excess"] = max(maximum["tv_bound_excess"],error-bound)
            if error > bound+2e-12:
                raise AssertionError("TV sensitivity inequality")
            checks["sensitivity_pairs"] += 1
    invalid = [
        lambda: subject.certainty_equivalent([0,1],[.2,.2],1),
        lambda: subject.certainty_equivalent([0,1],[-.1,1.1],1),
        lambda: subject.certainty_equivalent([0,float("nan")],[.5,.5],1),
        lambda: subject.certainty_equivalent([0,1],[.5,.5],-1),
        lambda: subject.extremal_belief([0,1],[.5,.5],1.01),
        lambda: subject.sensitivity_bound(1,1,float("nan")),
    ]
    for call in invalid:
        try:
            call()
        except ValueError:
            checks["invalid_inputs"] += 1
        else:
            raise AssertionError("invalid input accepted")
    rectangle = []
    for eta in (0.,4.):
        # H is one hidden target, K is independent fair future noise.
        # U=1{H=K}; a single q(H) chosen before K leaves U Bernoulli(1/2).
        values = [1.,0.,0.,1.]  # (H,K)=(0,0),(0,1),(1,0),(1,1)
        static = [reference_ce(values,[q/20/2,q/20/2,(1-q/20)/2,(1-q/20)/2],eta)
                  for q in range(21)]
        max_variation = max(static)-min(static)
        maximum["common_hidden_static_variation"] = max(
            maximum["common_hidden_static_variation"],max_variation)
        if max_variation > 2e-12:
            raise AssertionError("hidden-target independence")
        # A rectangular adversary picks H != K separately after each K.
        nodewise = 0.
        if min(static) <= nodewise:
            raise AssertionError("strict rectangular conservatism witness")
        rectangle.append({"eta":eta,"single_prior_worst_value":min(static),
                          "nodewise_reselected_prior_worst_value":nodewise,
                          "same_hidden_target_and_independent_noise_required":True})
    table = [{"eta":eta,"radius":radius,"unit_range_bound":subject.sensitivity_bound(1,eta,radius)}
             for eta in (0.,2.,4.,8.) for radius in (.01,.05,.10)]
    files = [Path(subject.__file__),Path(__file__)]
    result = {
        "schema":"conditional-belief-tv-reference-witness-v1","complete":True,
        "python":platform.python_version(),"seconds":time.perf_counter()-start,
        "checks":checks,"maximum_errors":maximum,
        "rectangularity_counterexample":rectangle,"unit_range_sensitivity":table,
        "source_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        "limits":[
            "Finite-support ambiguity reference; no learned belief or neural experiment.",
            "A true conditional TV radius and population utility range are assumptions.",
            "Floating-point extrema are not outward-rounded numerical certificates.",
            "Nodewise robustification may be a rectangular conservative relaxation, not a single static posterior model.",
            "Grid enumeration checks exact grid-aligned vertices; the general argument is a sorted linear-moment transport proof."
        ]
    }
    path=Path("belief_robustness_witness.json")
    path.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
