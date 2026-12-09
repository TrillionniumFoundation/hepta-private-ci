"""Deterministic algebra, coverage and state checks; no neural experiment."""

from fractions import Fraction as F
import itertools
import json
import math
from pathlib import Path
import tempfile

from admission import (BoundedDifferences, GatePlan, Proposal, ceil_log2,
                       reserve_alpha, sqrt_upper, verify_current_incumbent)
from proper_kernel import Interval, PairedBlock, evaluate_paired_block


def kernel(left, right):
    return Interval.point(int(left == right))


def block(old, new, role="fit_qualification"):
    return PairedBlock(tuple(old), tuple(new), (0,1), (F(3,4),F(1,4)),
                       "a"*64, "a"*64, "b"*64, "c"*64, "d"*64,"e"*64,role,{"fixture":True})


def coupled_risk_algebra():
    total = F()
    extrema = []
    for innovations in itertools.product(range(4), repeat=4):
        old = [int(u < 2) for u in innovations]
        new = [int(u < 3) for u in innovations]
        difference, _ = evaluate_paired_block(block(old,new), kernel)
        assert difference.lower == difference.upper
        total += difference.lower / 256
        extrema.append(difference.lower)
    # Delta-kernel MMD between Bernoulli p and Bernoulli q is 2(p-q)^2.
    expected = 2*(F(3,4)-F(1,4))**2-2*(F(1,2)-F(1,4))**2
    assert total == expected == F(3,8)
    return {"exact_coupled_worlds": 256, "expected_difference": str(total),
            "analytic_difference": str(expected), "observed_extrema": [str(min(extrema)),str(max(extrema))]}


def interval_variance_enclosure():
    intervals = [Interval(F(-4,5),F(-3,5)), Interval(F(1,10),F(1,5)),
                 Interval(F(2,5),F(7,10)), Interval(F(-1,2),F(-1,10))]
    stats = BoundedDifferences()
    for value in intervals:
        stats.add(value)
    upper = stats.sample_variance_upper()
    maximum = F()
    for endpoints in itertools.product(*[(v.lower,v.upper) for v in intervals]):
        mean = sum(endpoints)/len(endpoints)
        variance = sum((v-mean)**2 for v in endpoints)/(len(endpoints)-1)
        maximum = max(maximum,variance)
        assert variance <= upper
    # A convex quadratic reaches its maximum over this box at some vertex.
    return {"box_vertices": 16, "exact_maximum_variance": str(maximum),
            "certified_upper": str(upper)}


def binary_stats(n, positives):
    stats = BoundedDifferences()
    stats.count = n
    stats.sum_midpoint = F(6*positives-3*n)
    stats.sum_midpoint_squared = F(9*n)
    return stats


def fixed_coverage():
    rows = []
    alpha = F(1,20)
    for method in ("hoeffding", "empirical_bernstein"):
        for n in (2,8,32,128):
            for p in (F(1,100),F(1,5),F(1,2),F(4,5),F(99,100)):
                mean = 6*p-3
                missed = F()
                for k in range(n+1):
                    interval, _ = binary_stats(n,k).interval(method,alpha)
                    if not interval.lower <= mean <= interval.upper:
                        missed += math.comb(n,k)*p**k*(1-p)**(n-k)
                assert missed <= alpha
                rows.append({"method":method,"n":n,"p":str(p),"failure_probability":str(missed)})
    return {"exact_fixed_look_cases":len(rows), "alpha":str(alpha),
            "maximum_failure_probability": str(max(F(r["failure_probability"]) for r in rows))}


def sequential_false_admission():
    looks=(2,4,8,16,32,64)
    rows=[]
    for method in ("hoeffding", "empirical_bernstein"):
        plan=GatePlan(F(1,20),F(0),method,looks,maximum_candidates=1)
        live={0:F(1)}
        false_accept=F()
        for n in range(1,65):
            following={}
            for k,probability in live.items():
                for j in (k,k+1):
                    following[j]=following.get(j,F())+probability/2
            live={}
            for k,probability in following.items():
                if n in looks:
                    interval,_=binary_stats(n,k).interval(method,plan.alpha_at(1,n))
                    if interval.upper < 0:
                        false_accept += probability
                        continue
                    if interval.lower >= 0:
                        continue
                live[k]=probability
        assert false_accept <= F(1,20)
        rows.append({"method":method,"exact_false_admission_probability":str(false_accept),
                     "true_mean_difference":"0"})
    return rows


def state_and_arithmetic():
    for value in (F(0),F(1,7),F(2),F(4),F(1,2**200),F(2**150+1,3)):
        root=sqrt_upper(value)
        assert root**2 >= value
    for value in (F(1),F(3,2),F(17,8),F(32000),F(10**80,7)):
        exponent=ceil_log2(value)
        assert 2**exponent >= value and (exponent==0 or 2**(exponent-1)<value)
    finite=GatePlan(F(1,100),F(0),"hoeffding",(2,4,8),maximum_candidates=7)
    assert sum(finite.alpha_at(j,n) for j in range(1,8) for n in finite.looks)==F(1,100)
    anytime=GatePlan(F(1,100),F(0),"hoeffding",tuple(range(2,101)),look_spending="all_sample_sizes")
    spent=sum(anytime.alpha_at(j,n) for j in range(1,101) for n in range(2,101))
    assert spent==F(1,100)*F(100,101)*F(99,100) < F(1,100)
    proposal=Proposal(1,"a"*64,"b"*64,"c"*64,"d"*64,"e"*64)
    with tempfile.TemporaryDirectory() as directory:
        reserve_alpha(directory,finite,proposal)
        try:
            reserve_alpha(directory,finite,proposal)
        except FileExistsError:
            duplicate_rejected=True
        else:
            raise AssertionError("Duplicate alpha slot reused")
    try:
        evaluate_paired_block(block([0]*4,[1]*4,role="test"),kernel)
    except ValueError:
        test_role_rejected=True
    else:
        raise AssertionError("TEST role admitted")
    receipt={"incumbent_model_sha256":"a"*64,"selected_model_sha256":"b"*64,
             "population_sha256":"c"*64,"objective_sha256":"d"*64}
    try:
        verify_current_incumbent(receipt,"c"*64,"c"*64,"d"*64)
    except ValueError:
        stale_rejected=True
    else:
        raise AssertionError("Stale comparison applied")
    try:
        verify_current_incumbent(receipt,"a"*64,"c"*64,"e"*64)
    except ValueError:
        changed_objective_rejected=True
    else:
        raise AssertionError("Changed objective applied to a stale receipt")
    return {"duplicate_alpha_slot_rejected":duplicate_rejected,"test_role_rejected":test_role_rejected,
            "stale_incumbent_rejected":stale_rejected,"finite_spending":"1/100",
            "changed_objective_rejected":changed_objective_rejected,
            "anytime_prefix_spending":str(spent),"outward_rational_arithmetic_checked":True}


def verify():
    return {"status":"passed_deterministic_components", "neural_calls":0,"optimizer_updates":0,
            "scientific_random_draws":0,"new_candidate_quality_result":False,
            "paired_risk":coupled_risk_algebra(),"interval_variance":interval_variance_enclosure(),
            "fixed_coverage":fixed_coverage(),"sequential_false_admission":sequential_false_admission(),
            "state_and_arithmetic":state_and_arithmetic(),
            "interpretation":"Exact finite fixtures and arithmetic checks; no universal empirical coverage claim"}


if __name__=="__main__":
    import sys
    result=verify()
    with Path(sys.argv[1]).open("x") as handle:
        json.dump(result,handle,indent=2,sort_keys=True)
        handle.write("\n")
    print(json.dumps(result,indent=2))
