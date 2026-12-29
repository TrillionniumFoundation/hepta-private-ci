"""Risk profile threshold; adds no change to either frozen scientific runner."""

import hashlib
import json
import math
from pathlib import Path

from binary_mixture import binary_joint_bounds


def main():
    bad, good, safe, eta, alpha, rows, beta = -8.0, 1.5, .4, 1.0, .05, 1, .5
    p_star = ((math.exp(-eta*safe) - math.exp(-eta*good))
              / (math.exp(-eta*bad) - math.exp(-eta*good)))
    necessary_real = math.log(alpha) / math.log1p(-p_star)
    necessary_integer = math.ceil(necessary_real)

    def allowed(n):
        return binary_joint_bounds((0,n), [bad,good], eta=eta,
                                   row_count=rows, alpha=alpha, beta=beta).lower > safe

    lo, hi = 0, 1
    while not allowed(hi):
        lo, hi = hi, hi*2
    while hi-lo > 1:
        mid=(lo+hi)//2
        if allowed(mid):
            hi=mid
        else:
            lo=mid
    first=hi

    def independent_log_e(n):
        return math.fsum(math.log1p(-.5/i) for i in range(1,n+1)) - n*math.log1p(-p_star)

    neighbors=[]
    for n in (first-1,first):
        bounds=binary_joint_bounds((0,n), [bad,good], eta=eta,
                                  row_count=rows, alpha=alpha, beta=beta)
        independent=independent_log_e(n)
        neighbors.append({"n":n, "probability_upper":bounds.probability_upper,
                          "robust_lower_ce":bounds.lower, "allows_continue":bounds.lower>safe,
                          "independent_log_e_at_switch":independent,
                          "independent_log_e_minus_threshold":independent-math.log(rows/alpha)})
    if neighbors[0]["independent_log_e_minus_threshold"] >= 0:
        raise AssertionError("previous sample size already reaches crossing")
    if neighbors[1]["independent_log_e_minus_threshold"] <= 0:
        raise AssertionError("candidate sample size misses crossing")
    if first <= math.ceil(beta/p_star)-1:
        raise AssertionError("crossing precedes provably increasing regime")
    result={
        "profile":{"bad":bad,"good":good,"safe":safe,"eta":eta,
                   "alpha":alpha,"rows":rows,"mixture_beta":beta},
        "utility_switch_probability":p_star,
        "fixed_time_deterministic_zero_failure_necessary_n_real":necessary_real,
        "fixed_time_deterministic_zero_failure_necessary_n_integer":necessary_integer,
        "fixed_time_error_at_previous_integer":math.exp((necessary_integer-1)*math.log1p(-p_star)),
        "fixed_time_error_at_necessary_integer":math.exp(necessary_integer*math.log1p(-p_star)),
        "current_all_time_mixture_first_zero_failure_continue_n":first,
        "mixture_to_fixed_time_necessary_n_ratio":first/necessary_integer,
        "neighbors":neighbors,
        "limitations":[
            "The necessary lower bound assumes a fixed sample count and deterministic CONTINUE on every all-good sample.",
            "It is not a lower bound for arbitrary randomized or all-time stopping rules.",
            "The mixture threshold is specific to one row, Beta(1/2,1/2), eta=1 and the stated two payoffs.",
            "These are count-based computations, not physical generation experiments.",
            "F64 direct-gamma endpoints and an independent sum-of-log-ratios crosscheck have no directed-rounding certificate."
        ]
    }
    folder=Path(__file__).resolve().parent
    result["source_sha256"]={name:hashlib.sha256((folder/name).read_bytes()).hexdigest()
                             for name in ["robust_joint.py","binary_mixture.py","risk_threshold.py"]}
    out=folder/"risk_threshold_results.json"
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
