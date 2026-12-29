"""Fixed support, rare-tail, shared-target and nominal-ranking counterexamples."""
from dataclasses import replace
from fractions import Fraction as F
from frozen_reference import driver
from moment_kernel import upper_backup
from qualification_fixtures import EXTENSION
from robust_contracts import Continue, MomentInterval, Node, ProbabilityBand, Stop, Tree
from robust_promise import compile_tree, decision_record, follow_visible


def two_leaf(band, moments, utilities=(.6, .8), work=(1, 1), factors=(F(1), F(1)), baseline=None):
    children = tuple("leaf"+str(bit) if possible else None
                     for bit, possible in enumerate(band.possible))
    leaves = [Node(name, (Stop("emit", interval, utility, units),))
              for name, interval, utility, units in zip(children, moments, utilities, work) if name is not None]
    query = Continue("query", children, band, factors, (0.,)*8, .02)
    actions = (query,) if baseline is None else (baseline, query)
    return Tree((Node("root", actions), *leaves), "root", "semantic-law", EXTENSION)


def point(value):
    return MomentInterval(value, value)


def run(emit):
    rows = {}
    band = ProbabilityBand.from_tv(F(9, 10), F(1, 5))
    result = upper_backup(band, (F(1), F(4)))
    row = {"lower": str(band.lower), "upper": str(band.upper),
           "exact_upper": str(result.moment), "unclipped_symmetric_expression": "43/10"}
    emit({"kind": "tv_clipping", **row})
    assert (band.lower, band.upper, result.moment, result.worst_probability_plus) == (F(7, 10), F(1), F(4), F(1))
    assert F(43, 10) > result.moment
    rows["tv_clipping"] = row

    baseline = Stop("baseline", point(F(1, 5)), .3)
    tree = two_leaf(ProbabilityBand(F(0), F(0), F(1, 4)), (point(F(1, 10)), point(F(1))), baseline=baseline)
    compiled = compile_tree(tree, 2)
    query = next(r for r in compiled.decisions if r.children)
    selected = compiled.select(F(1, 5))
    altered = replace(tree, nodes=tuple(replace(n, actions=(replace(n.actions[0], nominal_utility=.1),))
                      if n.node_id == "leaf1" else n for n in tree.nodes))
    other = next(r for r in compile_tree(altered, 2).decisions if r.children)
    row = {"query": decision_record(query), "selected": decision_record(selected),
           "incorrect_dropped_branch_moment": "1/10", "changed_zero_branch_root_utility": other.nominal_utility}
    emit({"kind": "nominal_zero_support", **row})
    assert query.upper_moment == F(13, 40) > F(1, 5) and selected.action_id == "baseline"
    assert follow_visible(query, 1).node_id == "leaf1"
    assert other.nominal_utility == query.nominal_utility and other.upper_moment == query.upper_moment
    rows["nominal_zero_support"] = row

    tree = two_leaf(ProbabilityBand(F(1, 4), F(0), F(1, 2)),
                    (point(F(1)), point(F(1, 10))), work=(1, 2))
    query = compile_tree(tree, 3).decisions[0]
    too_short = compile_tree(tree, 2)
    row = {"query": decision_record(query), "cap2_candidates": len(too_short.decisions),
           "worst_moment_endpoint_ignores_a_possible_long_branch": True}
    emit({"kind": "possible_support_work", **row})
    assert query.worst_probability_plus == 0 and query.max_work == 3
    assert follow_visible(query, 1).max_work == 2 and not too_short.decisions
    rows["possible_support_work"] = row

    epsilon = F(1, 2**1200)
    tree = two_leaf(ProbabilityBand(F(0), F(0), epsilon), (point(F(1, 4)), point(F(3, 4))))
    compiled = compile_tree(tree, 2)
    query = compiled.decisions[0]
    budget = F(1, 4)+epsilon/4
    row = {"upper": str(query.upper_moment), "budget": str(budget),
           "float_upper": float(query.upper_moment), "float_budget": float(budget),
           "positive_possible_event_underflows_float": float(epsilon) == 0.}
    emit({"kind": "exact_rare_support", **row})
    assert query.upper_moment == F(1, 4)+epsilon/2 > budget
    assert float(query.upper_moment) == float(budget) == .25 and float(epsilon) == 0.
    assert compiled.select(budget) is None and compiled.select(query.upper_moment) is query
    assert follow_visible(query, 1) is query.children[1]
    rows["exact_rare_support"] = row

    compatible = []
    for prior in (F(1, 4), F(1, 2), F(3, 4)):
        joint = {(target, event): (prior if target else 1-prior)
                 *(F(3, 4) if event == target else F(1, 4))
                 for target in (0, 1) for event in (0, 1)}
        moment = sum(mass*(F(1, 4) if target == event else 1)
                     for (target, event), mass in joint.items())
        marginals = tuple(sum(joint[target, event] for target in (0, 1)) for event in (0, 1))
        conditionals = tuple(sum(joint[target, event]*(F(1, 4) if target == event else 1)
                                 for target in (0, 1))/marginals[event] for event in (0, 1))
        row = {"prior": str(prior), "moment": str(moment),
               "atoms": [{"target": target, "event": event, "mass": str(mass),
                          "external_factor": str(F(1, 4) if target == event else F(1))}
                         for (target, event), mass in joint.items()],
               "marginals": [str(x) for x in marginals],
               "conditional_moments": [str(x) for x in conditionals]}
        compatible.append(row)
        emit({"kind": "compatible_atom_case", **row})
        assert moment == F(7, 16)
    tree = two_leaf(ProbabilityBand(F(1, 2), F(3, 8), F(5, 8)),
        (MomentInterval(F(13, 40), F(5, 8)),)*2,
        utilities=(driver.terminal_unknown_target(F(1, 4), 0),
                   driver.terminal_unknown_target(F(3, 4), 1)))
    compiled = compile_tree(tree, 2)
    query = compiled.decisions[0]
    row = {"compatible_atoms": compatible, "rectangular_witness": decision_record(query),
           "compatible_value_all_priors_proved": "7/16", "budget": "1/2"}
    emit({"kind": "same_target_compatibility", **row})
    assert query.upper_moment == F(5, 8) > F(1, 2) > F(7, 16)
    assert compiled.select(F(1, 2)) is None
    rows["same_target_compatibility"] = row

    candidate, baseline = (F(1, 2), F(1, 2)), (F(1, 5), F(4, 5))
    row = {"candidate_by_law": [str(x) for x in candidate],
           "baseline_by_law": [str(x) for x in baseline]}
    emit({"kind": "baseline_scope", **row})
    assert max(candidate) <= max(baseline) and candidate[0] > baseline[0]
    rows["baseline_scope"] = row

    band = ProbabilityBand(F(9, 10), F(1, 10), F(9, 10))
    leaves, actions = [], []
    for name, utility in (("A", (.2, .8)), ("B", (.8, .2))):
        children = tuple(name+str(bit) for bit in (0, 1))
        leaves.extend(Node(child, (Stop("emit", point(F(1, 2)), u),))
                      for child, u in zip(children, utility))
        actions.append(Continue(name, children, band, (F(1), F(1)), (0.,)*8, .02))
    tree = Tree((Node("root", tuple(actions)), *leaves), "root", "nominal-ranking-law", EXTENSION)
    compiled = compile_tree(tree, 2)
    selected = compiled.select(F(1, 2))
    true_values = [driver.implicit_bernoulli(values, F(1, 10),
                   driver.coefficients_from_features((0.,)*8), driver.REFERENCE_BOX).value-.02
                   for values in ((.2, .8), (.8, .2))]
    row = {"selected": selected.action_id, "all_robust_moments": [str(r.upper_moment) for r in compiled.decisions],
           "true_law_values_A_B": true_values}
    emit({"kind": "nominal_rank_is_not_true_optimum", **row})
    assert selected.action_id == "A" and true_values[0] < true_values[1]
    rows["nominal_rank_is_not_true_optimum"] = row
    return rows
