"""Before-kernel support refusals and separately identified later failures."""
from dataclasses import replace
from fractions import Fraction as F
from unittest.mock import patch
from frozen_reference import driver
from moment_kernel import upper_backup
from qualification_fixtures import CASES, EXTENSION, build, specification
from qualification_semantics import point, two_leaf
from robust_contracts import Continue, MomentInterval, Node, ProbabilityBand, Stop, Tree
import robust_promise
from robust_promise import compile_tree, follow_visible


def run(emit):
    base = build(specification(CASES[0]))
    stop = Stop("emit", point(F(1, 2)), .5)
    band = ProbabilityBand(F(1, 2), F(1, 4), F(3, 4))
    zero = ProbabilityBand(F(0), F(0), F(0))
    query = Continue("query", ("left", "right"), band, (F(1), F(2)), (0.,)*8, .02)
    make = lambda nodes, root="root": Tree(tuple(nodes), root, "declared-law", EXTENSION)
    deep = [Node("n5", (stop,))]
    for i in range(4, -1, -1):
        deep.append(Node("n"+str(i), (Continue("q", ("n"+str(i+1), None), zero,
                    (F(1), F(1)), (0.,)*8, .02),)))
    checks = [
        ("float_nominal", lambda: ProbabilityBand(.5, F(0), F(1))),
        ("boolean_nominal", lambda: ProbabilityBand(True, F(0), F(1))),
        ("negative_lower", lambda: ProbabilityBand(F(0), F(-1), F(1))),
        ("upper_above_one", lambda: ProbabilityBand(F(0), F(0), F(2))),
        ("reversed_interval", lambda: ProbabilityBand(F(1, 2), F(3, 4), F(1, 4))),
        ("nominal_outside_interval", lambda: ProbabilityBand(F(0), F(1, 4), F(3, 4))),
        ("nonfinite_nominal", lambda: ProbabilityBand(float("nan"), F(0), F(1))),
        ("float_tv_radius", lambda: ProbabilityBand.from_tv(F(1, 2), .1)),
        ("negative_tv_radius", lambda: ProbabilityBand.from_tv(F(1, 2), F(-1))),
        ("excess_tv_radius", lambda: ProbabilityBand.from_tv(F(1, 2), F(2))),
        ("zero_terminal_lower", lambda: MomentInterval(F(0), F(1))),
        ("reversed_terminal_interval", lambda: MomentInterval(F(1), F(1, 2))),
        ("float_terminal_bound", lambda: MomentInterval(.5, F(1))),
        ("nonfinite_nominal_utility", lambda: replace(stop, nominal_utility=float("inf"))),
        ("negative_nominal_utility", lambda: replace(stop, nominal_utility=-.1)),
        ("boolean_work", lambda: replace(stop, work=True)),
        ("zero_work", lambda: replace(stop, work=0)),
        ("excess_work", lambda: replace(stop, work=17)),
        ("duplicate_actions", lambda: Node("root", (stop, stop))),
        ("missing_nominal_zero_plus_child", lambda: replace(query,
             probability=ProbabilityBand(F(0), F(0), F(1, 4)), children=("left", None))),
        ("missing_nominal_zero_minus_child", lambda: replace(query,
             probability=ProbabilityBand(F(1), F(3, 4), F(1)), children=(None, "right"))),
        ("universally_absent_ghost_child", lambda: replace(query, probability=zero)),
        ("unchecked_probability", lambda: replace(query, probability=(F(0), F(1)))),
        ("negative_external_factor", lambda: replace(query, cost_factors=(F(-1), F(1)))),
        ("excess_external_factor", lambda: replace(query, cost_factors=(F(5), F(1)))),
        ("float_external_factor", lambda: replace(query, cost_factors=(1., F(1)))),
        ("negative_ndu_fee", lambda: replace(query, current_ndu_fee=-.02)),
        ("missing_preference_coordinate", lambda: replace(query, features=(0.,)*7)),
        ("unbounded_preference", lambda: replace(query, features=(9.,)*8)),
        ("missing_bookkeeping_declaration", lambda: replace(base, nominal_extension="true-posterior-recovered")),
        ("missing_law_identity", lambda: replace(base, law_identity="")),
        ("resampled_hidden_target", lambda: replace(base, moment_semantics="new_target_each_query")),
        ("missing_root", lambda: make((Node("leaf", (stop,)),))),
        ("missing_possible_history", lambda: make((Node("root", (query,)),))),
        ("cycle", lambda: make((Node("root", (replace(query, probability=zero,
                                        children=("root", None)),)),))),
        ("merged_history", lambda: make((Node("root", (replace(query, children=("leaf", "leaf")),)),
                                        Node("leaf", (stop,))))),
        ("unreachable_history", lambda: make((Node("root", (stop,)), Node("leaf", (stop,))))),
        ("excessive_depth", lambda: make(deep, "n0")),
        ("unchecked_tree", lambda: compile_tree({}, 3)),
        ("boolean_cap", lambda: compile_tree(base, True)),
        ("zero_cap", lambda: compile_tree(base, 0)),
        ("excess_cap", lambda: compile_tree(base, 17)),
        ("backup_missing_possible_promise", lambda: upper_backup(
             ProbabilityBand(F(0), F(0), F(1, 4)), (F(1), None))),
        ("backup_universal_ghost_promise", lambda: upper_backup(zero, (F(1), F(1)))),
        ("backup_float_promise", lambda: upper_backup(band, (.5, F(1)))),
        ("backup_zero_promise", lambda: upper_backup(band, (F(0), F(1)))),
    ]
    rows = []

    def refuse(name, call, error_types, phase):
        emit({"kind": "refusal_attempt", "name": name, "phase": phase})
        try:
            call()
        except error_types as error:
            row = {"name": name, "phase": phase, "error_type": type(error).__name__, "error": str(error)}
            emit({"kind": "refused", **row})
            rows.append(row)
        else:
            raise AssertionError("Invalid contract accepted: "+name)

    with patch.object(driver, "implicit_bernoulli", side_effect=AssertionError("kernel ran before refusal")):
        for name, call in checks:
            refuse(name, call, (ValueError, TypeError), "before_kernel")
    compiled = compile_tree(build(specification(CASES[6])), 3)
    continuation = next(x for x in compiled.decisions if x.children)
    terminal = next(x for x in compiled.decisions if not x.children)
    later = [
        ("float_budget", lambda: compiled.select(.5)),
        ("negative_budget", lambda: compiled.select(F(-1))),
        ("boolean_observation", lambda: follow_visible(continuation, True)),
        ("universally_impossible_observation", lambda: follow_visible(continuation, 1)),
        ("follow_terminal", lambda: follow_visible(terminal, 0)),
    ]
    for name, call in later:
        refuse(name, call, (ValueError, TypeError), "after_compilation")
    tiny = F(1, 2**1200)
    tree = two_leaf(ProbabilityBand(tiny, F(0), tiny), (point(F(1, 4)), point(F(3, 4))))
    refuse("positive_nominal_tail_underflows_original_kernel", lambda: compile_tree(tree, 2),
           (FloatingPointError,), "inherited_nominal_numeric_domain")
    resource = [
        ("4097_bit_numerator", lambda: MomentInterval(F(2**4096), F(2**4096))),
        ("4097_bit_denominator", lambda: MomentInterval(F(1, 2**4096), F(1))),
        ("32_nodes", lambda: make(tuple(Node(str(i), (stop,)) for i in range(32)), "0")),
    ]
    with patch.object(driver, "implicit_bernoulli", side_effect=AssertionError("resource case reached kernel")):
        for name, call in resource:
            refuse(name, call, (ValueError, TypeError), "resource_before_kernel")
        tree = make((Node("root", (stop, replace(stop, action_id="other"))),))
        assert robust_promise.MAX_RECORDS == 20000
        with patch.object(robust_promise, "MAX_RECORDS", 1):
            refuse("record_limit_mock_one", lambda: compile_tree(tree, 1), (RuntimeError,), "resource_before_kernel")
        assert robust_promise.MAX_RECORDS == 20000
    return {"before_kernel_contract_refusals": len(checks), "later_contract_refusals": len(later),
            "inherited_numeric_refusals": 1, "resource_refusals": 4,
            "total_refusals": len(rows), "rows": rows}
