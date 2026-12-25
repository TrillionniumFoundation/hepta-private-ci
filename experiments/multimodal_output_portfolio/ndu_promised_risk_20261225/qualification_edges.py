"""Fixed branch-cost execution cases and bounded-resource refusal checks."""
from fractions import Fraction as F
from unittest.mock import patch

from frozen_driver import driver
import promised_risk
from promised_risk import compile_tree, decision_record
from risk_contracts import Continue, MAX_NODES, Node, Stop, Tree


def branch_costs(emit):
    """Exercise production composition, not only an algebraic counterexample.

These two declared-objective fixtures are separate from the ten correctness
laws. Their event-dependent external charges do not redefine the fixed .02
current NDU fee or any earlier benchmark tariff.
"""
    fixtures = (
        ("mean_fee_false_admission", (F(1, 2), F(1, 2)),
         (F(1, 2), F(1, 2)), (F(1), F(4)), (1, 1), F(5, 4), F(11, 10)),
        ("ordered_cost_and_worst_path", (F(1, 3), F(2, 3)),
         (F(1, 4), F(3, 4)), (F(4), F(1)), (1, 2), F(5, 6), F(5, 6)),
    )
    rows = []
    for name, probabilities, moments, factors, work, expected, budget in fixtures:
        leaves = tuple(Node(label, (Stop("emit", moment, utility, units),))
                       for label, moment, utility, units in
                       zip(("minus", "plus"), moments, (.4, .6), work))
        query = Continue("query", ("minus", "plus"), probabilities,
                         factors, (0.,)*8, .02)
        root = Node("root", (Stop("baseline", F(1), 0.), query))
        tree = Tree((root, *leaves), "root", "branch-cost-fixture:"+name,
                    "same_static_target_complete_net_return")
        cap = 1+max(work)
        compiled = compile_tree(tree, cap)
        continuation = next(r for r in compiled.decisions if r.children)
        selected = compiled.select(budget)
        row = {"fixture": name, "probabilities": [str(p) for p in probabilities],
               "cost_factors": [str(c) for c in factors], "hard_cap": cap,
               "expected_exact_moment": str(expected), "budget": str(budget),
               "continuation": decision_record(continuation),
               "selected": decision_record(selected)}
        emit({"kind": "branch_cost", **row})
        assert continuation.moment == expected
        assert continuation.max_work == cap
        assert selected.action_id == ("baseline" if expected > budget else "query")
        smaller = compile_tree(tree, cap-1)
        assert all(not r.children for r in smaller.decisions)
        row["smaller_cap_excludes_the_entire_continuation"] = True
        rows.append(row)
    return {"production_branch_cost_fixtures": len(rows), "fixtures": rows,
            "changes_to_the_ten_primary_laws_or_earlier_tariffs": False}


def resource_limits(emit):
    """Four bounded checks; the record-limit test uses a declared mock limit.

The mock proves that the real counter rejects instead of returning a prefix.
It does not execute 20,001 records or change the deployed MAX_RECORDS value.
"""
    rows = []
    calls = (
        ("rational_numerator_4097_bits", lambda: Stop("s", F(2**4096), .5),
         ValueError, "arithmetic resource bound"),
        ("rational_denominator_4097_bits", lambda: Stop("s", F(1, 2**4096), .5),
         ValueError, "arithmetic resource bound"),
        ("node_count_32", lambda: Tree(tuple(Node(str(i), (Stop("s", F(1), .5),))
                                          for i in range(MAX_NODES+1)), "0", "fixed-law",
                                      "same_static_target_complete_net_return"),
         ValueError, "bounded tuple"),
    )
    with patch.object(driver, "implicit_bernoulli",
                      side_effect=AssertionError("kernel ran during resource refusal")):
        for name, call, error_type, message in calls:
            emit({"kind": "resource_attempt", "name": name})
            try:
                call()
            except error_type as error:
                row = {"name": name, "error_type": type(error).__name__, "error": str(error)}
                emit({"kind": "resource_refused", **row})
                assert message in str(error)
                rows.append(row)
            else:
                raise AssertionError("resource contract accepted: "+name)
        tree = Tree((Node("root", (Stop("a", F(1), .1), Stop("b", F(1), .2))),),
                    "root", "record-limit-fixture", "same_static_target_complete_net_return")
        assert promised_risk.MAX_RECORDS == 20000
        name = "attainable_record_limit_mock_one"
        emit({"kind": "resource_attempt", "name": name, "mock_limit": 1})
        with patch.object(promised_risk, "MAX_RECORDS", 1):
            try:
                compile_tree(tree, 1)
            except RuntimeError as error:
                row = {"name": name, "error_type": type(error).__name__, "error": str(error),
                       "mock_limit": 1, "terminal_records_attempted": 2}
                emit({"kind": "resource_refused", **row})
                assert "attainable-set resource limit" in str(error)
                rows.append(row)
            else:
                raise AssertionError("record exhaustion returned a partial compiled tree")
        assert promised_risk.MAX_RECORDS == 20000
    return {"resource_refusals": len(rows), "before_implicit_kernel": True,
            "records": rows, "declared_production_record_limit": 20000,
            "production_limit_restored": True}
