"""Predeclared finite exact-arithmetic checks. No model training or timing."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path

from cost_model import (Episode, direct_costs, expanded_savings,
                        homogeneous_delta, critical_acceptance,
                        first_strict_positive_reuse, cell_overhead,
                        max_affordable_cells, minimum_zero_failure_trials,
                        eligible_minimum)

ROOT = Path(__file__).resolve().parent
PROTOCOL_SHA = "d8af70f4ad56160262cf5a9aa935e00c9f082f826fa41a38979e21cdb73f6d6e"

def rational(x):
    x = F(x)
    return {"numerator":x.numerator, "denominator":x.denominator}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run():
    assert sha(ROOT/"PROTOCOL.md") == PROTOCOL_SHA
    counts = {}
    fixtures = []
    for profile in range(2):
        rows = []
        for j in range(8):
            if profile == 0:
                rows.append((F(j+1,2), F(j,7), F(j%3,3),
                             F(j%2,5), F(j+1,2)))
            else:
                rows.append((F(j+2,3), F(8-j,11), F(j+1,5),
                             F(j%3,7), F(2*j+1,4)))
        fixtures.append([[rational(v) for v in row] for row in rows])
        for mask in itertools.product((False,True), repeat=8):
            episodes = [Episode(a,*row) for a,row in zip(mask,rows)]
            bf, ef = ((F(0),F(0)) if profile == 0 else (F(1,3),F(7,3)))
            b,e = direct_costs(episodes,bf,ef)
            assert b-e == expanded_savings(episodes,bf,ef)
    counts["eight_episode_acceptance_paths"] = 2*(2**8)

    threshold_cases, reuse_cases = 0,0
    for b,e,h,r in itertools.product(range(4),repeat=4):
        for p in (F(0),F(1,4),F(1,2),F(3,4),F(1)):
            delta = homogeneous_delta(b,e,h,r,p)
            # Independent expected direct ledger, two possible outcomes.
            edit_expected = F(e)+p*h+(1-p)*(r+b)
            assert delta == b-edit_expected
            threshold = critical_acceptance(b,e,h,r)
            if threshold is None:
                assert delta <= 0
            else:
                assert (delta > 0) == (p > threshold)
            assert homogeneous_delta(b,e,h,r,F(1)) == b-h-e
            threshold_cases += 1
            for fixed in (F(0),F(1),F(2),F(7,3)):
                n = first_strict_positive_reuse(fixed,delta)
                if delta <= 0:
                    assert n is None
                    assert all(k*delta <= fixed for k in range(1,33))
                else:
                    assert type(n) is int and n >= 1
                    assert n*delta > fixed
                    assert (n-1)*delta <= fixed
                    # Tiny declared grid admits an independent direct search.
                    brute = next(k for k in range(1,33) if k*delta > fixed)
                    assert n == brute
                reuse_cases += 1
    counts["homogeneous_threshold_cases"] = threshold_cases
    counts["strict_reuse_boundary_cases"] = reuse_cases

    coupling = []
    for accepted in ((True,False),(False,True)):
        episodes = [Episode(a,b,1,0,0,b)
                    for a,b in zip(accepted,(1,9))]
        b,e = direct_costs(episodes)
        coupling.append({"acceptance":list(accepted),
                         "p":rational(F(sum(accepted),2)),
                         "mean_baseline":rational(b/2),
                         "mean_edit":rational(e/2),
                         "mean_savings":rational((b-e)/2)})
    assert coupling[0]["mean_savings"] == rational(F(-1,2))
    assert coupling[1]["mean_savings"] == rational(F(7,2))
    counts["couplings_with_same_marginals"] = 2

    cell_cases = 0
    cell_examples = []
    for fixed,per_cell,per_edge,budget in itertools.product(
            (F(0),F(1),F(3)), (F(0),F(1),F(2)),
            (F(0),F(1,2),F(2)), (F(-1),F(0),F(1),F(2),F(5),F(17,2))):
        k = max_affordable_cells(budget,fixed,per_cell,per_edge)
        # Deliberately inline arithmetic rather than call the search predicate.
        allowed = [j for j in range(1,101)
                   if fixed+per_cell*j+per_edge*F(j*(j-1),2) < budget]
        if k is None:
            assert per_cell == per_edge == 0 and len(allowed) == 100
        elif k == 0:
            assert not allowed
        else:
            assert k == max(allowed)
            assert cell_overhead(k,fixed,per_cell,per_edge) < budget
            assert cell_overhead(k+1,fixed,per_cell,per_edge) >= budget
        cell_cases += 1
        cell_examples.append({"fixed":rational(fixed),"per_cell":rational(per_cell),
                              "per_edge":rational(per_edge),"budget":rational(budget),
                              "maximum_cells":k,
                              "unbounded":k is None})
    counts["cell_bound_cases"] = cell_cases

    risk = []
    for epsilon,attempts in itertools.product((F(1,10),F(1,20)),(1,2,16,256)):
        alpha=F(1,20)
        m=minimum_zero_failure_trials(epsilon,alpha,attempts)
        # Independent integer-power cross multiplication.
        a,b = epsilon.numerator,epsilon.denominator
        def bound_holds(j):
            return attempts*(b-a)**j*alpha.denominator <= b**j*alpha.numerator
        assert m >= 1 and bound_holds(m) and not bound_holds(m-1)
        risk.append({"epsilon":rational(epsilon),"alpha_fixture":rational(alpha),
                     "attempts":attempts,"minimum_trials":m,
                     "at_m_holds":True,"at_previous_fails":True})
    counts["zero_failure_policy_cases"] = len(risk)

    version = []
    for users in (1,2,4,8,16):
        queries = 2*users
        rows=[]
        for global_versions,replicas in ((1,1),(users,1),(users,users)):
            reused = F(replicas*global_versions,queries)
            rows.append({"global_versions":global_versions,"replicas":replicas,
                         "installation_instances":replicas*global_versions,
                         "installations_per_query":rational(reused)})
        assert rows[0]["installations_per_query"] == rational(F(1,2*users))
        assert rows[1]["installations_per_query"] == rational(F(1,2))
        assert rows[2]["installations_per_query"] == rational(F(users,2))
        version.append({"users_fixture":users,"queries":queries,"cases":rows})
    counts["version_count_cases"] = 15

    assert eligible_minimum([]) is None
    assert eligible_minimum([2]) == 2
    assert eligible_minimum([2,1]) == 1
    counts["empty_and_nonempty_eligible_sets"] = 3

    # These APIs refuse binary floats or booleans used as exact cost data.
    for wrong in (0.5, True):
        try:
            homogeneous_delta(wrong,0,0,0,F(1))
        except TypeError:
            pass
        else:
            raise AssertionError("non-exact cost admitted")
    counts["non_exact_input_refusals"] = 2

    return {
        "schema":"hepta-r19-exact-cost-identities-v1",
        "scope":"finite arithmetic fixtures only; no training, performance, quality estimate or Chain risk allocation",
        "protocol_sha256":PROTOCOL_SHA,
        "source_sha256":{name:sha(ROOT/name) for name in ("cost_model.py","validate.py")},
        "all_checks_passed":True,
        "counts":counts,
        "path_profiles":fixtures,
        "same_marginals_opposite_signs":coupling,
        "cell_bounds":cell_examples,
        "fresh_iid_zero_failure_policy":risk,
        "version_count_counterexamples":version,
        "whole_task_bp_break_even_identified":False
    }

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=run()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,sort_keys=True,indent=2)
        f.write("\n")
    print(json.dumps({"output":str(args.output),"sha256":sha(args.output),
                      "counts":result["counts"],"all_checks_passed":True},
                     ensure_ascii=False,sort_keys=True))

if __name__=="__main__":
    main()
