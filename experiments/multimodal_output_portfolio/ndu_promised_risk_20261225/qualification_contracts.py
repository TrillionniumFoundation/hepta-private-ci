"""Invalid histories and budgets are rejected before the implicit kernel."""
from dataclasses import replace
from fractions import Fraction as F
from unittest.mock import patch
from frozen_driver import driver
from promised_risk import compile_tree, follow_visible
from qualification_laws import CASES, build_tree
from risk_contracts import Continue, Node, Stop, Tree


def run(emit):
    stop = Stop("stop", F(1, 2), .5)
    leaf = Node("leaf", (stop,))
    base = build_tree(CASES[0])
    query = lambda: Continue("query", ("left", "right"), (F(1, 2), F(1, 2)),
                              (F(2), F(2)), (0.,)*8, .02)
    tree = lambda nodes, root="root": Tree(tuple(nodes), root, "fixed-law",
                                           "same_static_target_complete_net_return")
    deep = [Node("n4", (stop,))]
    for i in range(3, -2, -1):
        deep.append(Node("n"+str(i), (Continue("query", ("n"+str(i+1), None),
                       (F(1), F(0)), (F(1), F(1)), (0.,)*8, .02),)))
    checks = [
        ("float_external_moment", lambda: Stop("s", .5, .5)),
        ("zero_external_moment", lambda: Stop("s", F(0), .5)),
        ("negative_terminal_utility", lambda: Stop("s", F(1), -.1)),
        ("nonfinite_terminal_utility", lambda: Stop("s", F(1), float("nan"))),
        ("boolean_work", lambda: Stop("s", F(1), .5, True)),
        ("duplicate_actions", lambda: Node("n", (stop, stop))),
        ("float_probability", lambda: replace(query(), probabilities=(.5, .5))),
        ("unnormalized_probability", lambda: replace(query(), probabilities=(F(1, 3), F(1, 3)))),
        ("negative_probability", lambda: replace(query(), probabilities=(F(-1), F(2)))),
        ("zero_probability_ghost", lambda: replace(query(), probabilities=(F(1), F(0)))),
        ("missing_positive_child", lambda: replace(query(), children=(None, "right"))),
        ("negative_fee_factor", lambda: replace(query(), cost_factors=(F(-1), F(2)))),
        ("unregistered_fee_factor", lambda: replace(query(), cost_factors=(F(5), F(2)))),
        ("wrong_visible_feature_extent", lambda: replace(query(), features=(0.,)*7)),
        ("unbounded_visible_feature", lambda: replace(query(), features=(9.,)*8)),
        ("negative_current_ndu_fee", lambda: replace(query(), current_ndu_fee=-.02)),
        ("duplicate_history", lambda: tree((leaf, leaf), "leaf")),
        ("missing_root", lambda: tree((leaf,))),
        ("missing_child", lambda: tree((Node("root", (query(),)),))),
        ("cycle", lambda: tree((Node("root", (replace(query(), children=("root", None),
                       probabilities=(F(1), F(0))),)),))),
        ("shared_visible_history", lambda: tree((Node("root", (replace(query(),
                       children=("leaf", "leaf")),)), leaf))),
        ("unreachable_history", lambda: tree((Node("root", (stop,)), leaf))),
        ("excessive_depth", lambda: tree(deep, "n-1")),
        ("wrong_target_semantics", lambda: replace(base, moment_semantics="resample_target_each_step")),
        ("empty_law_identity", lambda: replace(base, law_identity="")),
        ("boolean_cap", lambda: compile_tree(base, True)),
        ("zero_cap", lambda: compile_tree(base, 0)),
        ("excessive_cap", lambda: compile_tree(base, 17)),
    ]
    refused = []
    with patch.object(driver, "implicit_bernoulli", side_effect=AssertionError("kernel ran before refusal")):
        for name, call in checks:
            emit({"kind": "contract_attempt", "name": name, "before_kernel": True})
            try:
                call()
            except (ValueError, TypeError) as error:
                refused.append(name)
                emit({"kind": "contract_refused", "name": name,
                      "error_type": type(error).__name__, "error": str(error)})
            else:
                raise AssertionError("invalid contract accepted: "+name)
    compiled = compile_tree(build_tree(CASES[4]), 3)
    selected_query = next(r for r in compiled.decisions if r.children)
    terminal = next(r for r in compiled.decisions if not r.children)
    later = [
        ("float_remaining_moment", lambda: compiled.select(.5)),
        ("negative_remaining_moment", lambda: compiled.select(F(-1))),
        ("boolean_observation", lambda: follow_visible(selected_query, True)),
        ("impossible_observation", lambda: follow_visible(selected_query, 0)),
        ("follow_terminal", lambda: follow_visible(terminal, 1)),
    ]
    for name, call in later:
        emit({"kind": "contract_attempt", "name": name, "before_kernel": False})
        try:
            call()
        except (ValueError, TypeError) as error:
            refused.append(name)
            emit({"kind": "contract_refused", "name": name,
                  "error_type": type(error).__name__, "error": str(error)})
        else:
            raise AssertionError("invalid continuation accepted: "+name)
    return {"pre_kernel_refusals": len(checks), "total_refusals": len(refused), "names": refused}
