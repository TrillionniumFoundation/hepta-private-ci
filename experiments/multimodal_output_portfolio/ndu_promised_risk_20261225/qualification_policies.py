"""Complete-policy and exact joint-atom comparisons for every risk threshold."""
from fractions import Fraction as F
from promised_risk import compile_tree, decision_record, follow_visible
from qualification_laws import CASES, build_tree, independent_plans, ndu_oracle, physical_oracle


def check_promises(decision):
    if not decision.children:
        assert decision.max_work == decision.local_work
        return 1
    moment = sum(p*c*child.moment for p, c, child in
                 zip(decision.probabilities, decision.cost_factors, decision.children) if child is not None)
    assert moment == decision.moment
    assert decision.max_work == decision.local_work+max(c.max_work for c in decision.children if c is not None)
    count = 1
    for bit, child in enumerate(decision.children):
        if child is not None:
            assert follow_visible(decision, bit) is child
            count += check_promises(child)
    return count


def run(emit):
    cases, total_policies, thresholds, maximum_error, promises = [], 0, 0, 0., 0
    for case in CASES:
        tree = build_tree(case)
        syntax = independent_plans(case)
        oracle = []
        for plan in syntax:
            moment, work = physical_oracle(case, plan)
            oracle.append((plan, moment, work, ndu_oracle(case, plan)))
        for cap in (1, 2, 3):
            compiled = compile_tree(tree, cap)
            admissible = [r for r in oracle if r[2] <= cap]
            emit({"kind": "policy_syntax", "case": case.name, "cap": cap,
                  "actual_plans": [r.plan for r in compiled.decisions],
                  "expected_plans": [r[0] for r in admissible]})
            assert [r.plan for r in compiled.decisions] == [r[0] for r in admissible]
            policy_rows = []
            for actual, expected in zip(compiled.decisions, admissible):
                error = abs(actual.utility-expected[3])
                comparison = {"actual": decision_record(actual),
                              "expected_moment": str(expected[1]), "expected_max_work": expected[2],
                              "expected_ndu": expected[3], "ndu_absolute_error": error}
                emit({"kind": "policy_comparison", "case": case.name, "cap": cap, **comparison})
                assert actual.moment == expected[1] and actual.max_work == expected[2]
                maximum_error = max(maximum_error, error)
                assert error <= 4e-14
                promises += check_promises(actual)
                total_policies += 1
                policy_rows.append(comparison)
            points = sorted({r[1] for r in admissible})
            budgets = sorted({F(0), *points, *( (a+b)/2 for a, b in zip(points, points[1:])), points[-1]+1})
            selections = []
            for budget in budgets:
                actual = compiled.select(budget)
                candidates = [r for r in admissible if r[1] <= budget]
                expected = max(candidates, key=lambda r: r[3]) if candidates else None
                emit({"kind": "risk_budget", "case": case.name, "cap": cap, "budget": str(budget),
                      "actual": decision_record(actual),
                      "expected_plan": None if expected is None else expected[0]})
                assert (actual is None) == (expected is None)
                if actual is not None:
                    assert actual.plan == expected[0]
                    assert actual.moment <= budget and actual.max_work <= cap
                selections.append({"budget": str(budget), "selected": decision_record(actual)})
            thresholds += len(budgets)
            baseline = compiled.decisions[0]
            selected = compiled.select(baseline.moment)
            assert selected.moment <= baseline.moment and selected.utility >= baseline.utility
            row = {"case": case.name, "hard_work_cap": cap, "policies": len(admissible),
                   "records_considered": compiled.records_considered,
                   "implicit_backup_calls": compiled.implicit_backup_calls,
                   "terminal_records": compiled.terminal_records,
                   "threshold_checks": len(budgets), "baseline": decision_record(baseline),
                   "selected_at_baseline": decision_record(selected), "all_selections": selections,
                   "all_policy_comparisons": policy_rows}
            cases.append(row)
            emit({"kind": "case_complete", "case": case.name, "cap": cap,
                  "policies": len(admissible), "thresholds": len(budgets)})
    return {"case_cap_pairs": len(cases), "policy_comparisons": total_policies,
            "threshold_comparisons": thresholds, "promise_nodes_checked": promises,
            "maximum_ndu_value_error": maximum_error, "cases": cases}


def algebraic_counterexamples():
    baseline, first, second = (F(1, 2),)*2, (F(1, 10), F(9, 10)), (F(9, 10), F(1, 10))
    mean = lambda row: sum(row)/2
    stitched = (second[0], first[1])
    assert mean(first) == mean(second) == mean(baseline) < mean(stitched)
    lawful_global = (F(7, 10), F(1, 10))
    assert mean(lawful_global) < mean(baseline) and lawful_global[0] > baseline[0]
    true_cost_moment = (1*F(1, 2)+4*F(1, 2))/2
    averaged_cost_moment, budget = F(1), F(11, 10)
    assert averaged_cost_moment < budget < true_cost_moment
    mixture_moment = (F(1, 10)+F(9, 10))/2
    lottery_utility = (F(0)+F(1))/2
    deterministic_utility = max(u for m, u in ((F(1, 10), F(0)), (F(9, 10), F(1)))
                                if m <= F(1, 2))
    assert mixture_moment == F(1, 2) and lottery_utility > deterministic_utility
    return {"unsafe_state_stitching": {"baseline": str(mean(baseline)),
                "first": str(mean(first)), "second": str(mean(second)), "stitched": str(mean(stitched))},
            "global_is_not_each_state_baseline": {"allocated": [str(x) for x in lawful_global],
                "root": str(mean(lawful_global)), "baseline": str(mean(baseline))},
            "branch_cost_cannot_use_mean_cost": {"actual_moment": str(true_cost_moment),
                "incorrect_mean_cost_moment": str(averaged_cost_moment), "budget": str(budget)},
            "randomized_policy_is_a_different_control_class": {"low": ["1/10", 0],
                "high": ["9/10", 1], "equal_lottery_moment": str(mixture_moment),
                "equal_lottery_affine_utility": str(lottery_utility),
                "deterministic_feasible_utility": str(deterministic_utility)}}
