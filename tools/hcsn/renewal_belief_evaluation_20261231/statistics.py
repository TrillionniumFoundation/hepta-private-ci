"""One-sided empirical Bernstein bounds; mirrors are already collapsed units.

Maurer and Pontil, COLT 2009, Theorem 11, applies to independent bounded
variables without requiring identical distributions. Affine scaling and
reflection give this lower bound. Three fixed looks use a union bound.
"""
import math


def lower_bound(values, lower, upper, delta):
    values=tuple(float(x) for x in values)
    n=len(values)
    if (n < 2 or not all(math.isfinite(v) for v in (*values,lower,upper,delta))
            or not lower < upper or not 0 < delta < 1
            or any(not lower <= x <= upper for x in values)):
        raise ValueError("independent bounded units and valid confidence allocation required")
    mean=math.fsum(values)/n
    variance=math.fsum((x-mean)**2 for x in values)/(n-1)
    log_term=math.log(2/delta)
    stochastic=math.sqrt(2*variance*log_term/n)
    finite_sample=7*(upper-lower)*log_term/(3*(n-1))
    raw=mean-stochastic-finite_sample
    return dict(n=n,mean=mean,sample_variance=variance,delta=delta,
        support_lower=lower,support_upper=upper,support_range=upper-lower,
        stochastic_term=stochastic,finite_sample_term=finite_sample,
        raw_lower=raw,lower=max(lower,raw))


def decision(finite_checks, statistical_checks, look, looks):
    if len(finite_checks) != 13 or set(finite_checks) != set(statistical_checks):
        raise ValueError("exactly the thirteen prespecified comparisons required")
    if look not in looks:raise ValueError("undeclared look")
    finite=all(finite_checks.values())
    statistical=finite and all(statistical_checks.values())
    action=("stop_finite_failure" if not finite else "stop_quality_pass" if statistical
            else "stop_inconclusive" if look == looks[-1] else "escalate")
    return dict(all_finite_gates=finite,all_statistical_gates=statistical,next_action=action,
        next_pairs_per_family=looks[looks.index(look)+1] if action == "escalate" else None)
