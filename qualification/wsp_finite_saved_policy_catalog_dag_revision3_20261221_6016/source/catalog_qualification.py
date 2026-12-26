"""Whole-axis qualification against the independently saved exact value arrays."""
from catalog_contracts import need


def check_bound_against_saved(catalog, law_name, bound, parent, budget):
    """Keep every comparison, including failures. No new original-policy DP."""
    n = catalog.identity.states
    need(len(bound.lower) == len(bound.upper) == n, "complete computed bound")
    rows, failures = [], []
    for state in range(n):
        item = {"state": state, "member_enclosures": []}
        for arm in bound.envelope.members:
            saved = catalog.saved_values[(arm, law_name)][state]
            budget.add("saved_value_enclosure_comparisons", 2)
            low_ok, high_ok = bound.lower[state] <= saved, saved <= bound.upper[state]
            check = {"arm": arm, "lower_le_saved": low_ok, "saved_le_upper": high_ok}
            if not (low_ok and high_ok):
                check.update(lower_exact=str(bound.lower[state]), saved_exact=str(saved),
                             upper_exact=str(bound.upper[state]))
                failures.append({"kind": "saved_value_enclosure", "state": state,
                                 "arm": arm, **check})
            item["member_enclosures"].append(check)
        if len(bound.envelope.members) == 1:
            arm = bound.envelope.members[0]
            saved = catalog.saved_values[(arm, law_name)][state]
            budget.add("singleton_gold_equality_checks", 2)
            exact = {"lower_equals_gold": bound.lower[state] == saved,
                     "upper_equals_gold": bound.upper[state] == saved}
            item["singleton_gold"] = exact
            if not all(exact.values()):
                failures.append({"kind": "singleton_gold", "state": state, "arm": arm,
                                 "lower_exact": str(bound.lower[state]),
                                 "gold_exact": str(saved), "upper_exact": str(bound.upper[state])})
        if parent is not None:
            budget.add("child_monotonicity_comparisons", 2)
            monotone = {
                "parent_lower_le_child_lower": parent.lower[state] <= bound.lower[state],
                "child_upper_le_parent_upper": bound.upper[state] <= parent.upper[state],
            }
            item["nested_bounds"] = monotone
            if not all(monotone.values()):
                failures.append({"kind": "child_monotonicity", "state": state,
                                 "parent_lower": str(parent.lower[state]),
                                 "child_lower": str(bound.lower[state]),
                                 "child_upper": str(bound.upper[state]),
                                 "parent_upper": str(parent.upper[state])})
        rows.append(item)
    return {"law": law_name, "law_identity": bound.law_identity,
            "node_id": bound.envelope.node_id, "parent_node_id": bound.parent_node_id,
            "rows": rows, "failure_count": len(failures), "failures": failures,
            "passed": not failures, "gold_source": "original complete saved VALUES",
            "original_evaluate_called": False}
