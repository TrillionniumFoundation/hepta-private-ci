"""Compare every finite policy, its full adversarial witness and all breakpoints."""
from fractions import Fraction as F
from qualification_fixtures import CASES, build, public, specification
from qualification_oracle import endpoint_oracle, nominal_utility, plans
from robust_promise import compile_tree, decision_record, follow_visible


def check_witness(value):
    if not value.children:
        assert value.upper_moment == value.terminal_interval.upper
        return value.upper_moment, value.local_work, 1
    branch = [None if c is None else check_witness(c) for c in value.children]
    for bit, possible in enumerate(value.probability.possible):
        assert (branch[bit] is not None) == possible
        if possible:
            assert follow_visible(value, bit) is value.children[bit]
    p = value.worst_probability_plus
    assert value.probability.lower <= p <= value.probability.upper
    moment = sum((weight*cost*child[0] for weight, cost, child in
                  zip((1-p, p), value.cost_factors, branch) if child is not None), F(0))
    assert moment == value.upper_moment
    for endpoint in value.probability.endpoints:
        assert sum((weight*cost*child[0] for weight, cost, child in
                    zip((1-endpoint, endpoint), value.cost_factors, branch) if child is not None), F(0)) <= moment
    work = value.local_work+max(child[1] for child in branch if child is not None)
    assert work == value.max_work
    return moment, work, 1+sum(child[2] for child in branch if child is not None)


def run(emit):
    records, policies, thresholds, witness_nodes, endpoint_count, error_max = [], 0, 0, 0, 0, 0.
    for case in CASES:
        spec = specification(case)
        oracle = []
        for plan in plans(spec):
            emit({"kind": "oracle_attempt", "phase": "endpoint_atoms", "case": case.name, "plan": plan})
            law = endpoint_oracle(spec, plan)
            emit({"kind": "oracle_attempt", "phase": "nominal_utility", "case": case.name, "plan": plan})
            score = nominal_utility(spec, plan)
            endpoint_count += law["endpoint_assignments"]
            oracle.append((plan, law, score))
            emit({"kind": "oracle", "case": case.name, "plan": plan,
                  "law": public(law), "nominal_utility": score})
        tree = build(spec)
        for cap in (1, 2, 3):
            compiled = compile_tree(tree, cap)
            expected = [item for item in oracle if item[1]["max_work"] <= cap]
            emit({"kind": "syntax", "case": case.name, "cap": cap,
                  "actual": [x.plan for x in compiled.decisions], "expected": [x[0] for x in expected]})
            assert [x.plan for x in compiled.decisions] == [x[0] for x in expected]
            comparisons = []
            for actual, (plan, law, score) in zip(compiled.decisions, expected):
                row = {"actual": decision_record(actual), "oracle": public(law),
                       "oracle_nominal_utility": score, "nominal_error": abs(actual.nominal_utility-score)}
                emit({"kind": "policy", "case": case.name, "cap": cap, **row})
                assert actual.plan == plan and actual.upper_moment == law["upper"]
                assert actual.max_work == law["max_work"] and row["nominal_error"] <= 4e-14
                error_max = max(error_max, row["nominal_error"])
                witness_nodes += check_witness(actual)[2]
                comparisons.append(row)
                policies += 1
            points = sorted({item[1]["upper"] for item in expected})
            budgets = sorted({F(0), *points, *((a+b)/2 for a, b in zip(points, points[1:])), points[-1]+1})
            selections = []
            for budget in budgets:
                actual = compiled.select(budget)
                feasible = [x for x in expected if x[1]["upper"] <= budget]
                wanted = max(feasible, key=lambda x: x[2]) if feasible else None
                row = {"budget": str(budget), "actual": decision_record(actual),
                       "expected_plan": None if wanted is None else wanted[0]}
                emit({"kind": "budget", "case": case.name, "cap": cap, **row})
                assert (actual is None) == (wanted is None)
                if wanted is not None:
                    assert actual.plan == wanted[0] and actual.upper_moment <= budget
                selections.append(row)
            baseline = compiled.decisions[0]
            selected = compiled.select(baseline.upper_moment)
            assert selected.upper_moment <= baseline.upper_moment
            assert selected.nominal_utility >= baseline.nominal_utility
            thresholds += len(budgets)
            records.append({"case": case.name, "cap": cap, "compilation_counts": compiled.counts,
                            "comparisons": comparisons, "selections": selections})
    return {"case_cap_pairs": len(records), "policy_comparisons": policies,
            "threshold_comparisons": thresholds, "witness_nodes_checked": witness_nodes,
            "independent_endpoint_assignments": endpoint_count,
            "maximum_nominal_ndu_error": error_max, "records": records}
