"""Tighten the existing affine improvement bound without changing its policy.

The gain recursion keeps the same probability and discount in the immediate
baseline comparison and the continuation gain. All original hypotheses remain.
"""
from fractions import Fraction as Q

from affine_portfolio_improvement import admit, extremum, improve


def tighten(problem):
    original = improve(problem)
    baseline = original["baseline_value_bounds"]
    policy = original["selected_policy"]
    lower, rows = {}, {}
    for key in admit(problem):
        node = problem.histories[key]
        if node.terminal is not None:
            lower[key] = Q(0)
            rows[key] = {"terminal": True, "gain_lower": Q(0)}
            continue
        action = next(a for a in node.actions if a.label == policy[key])
        probabilities = tuple(e.probability for e in action.outcomes)
        continuation, p_cont = extremum(probabilities, tuple(
            e.discount.lo * lower[e.child] for e in action.outcomes), "minimum")
        separated = original["local_advantage_lower"][key] + continuation
        coefficients = []
        for edge in action.outcomes:
            future = baseline[edge.child].lo + lower[edge.child]
            # A lower continuation may be negative: discount.lo is then unsafe.
            discounted = min(edge.discount.lo * future, edge.discount.hi * future)
            coefficients.append(edge.net_flow.lo + discounted)
        joint_value, p_joint = extremum(probabilities, tuple(coefficients), "minimum")
        joint_gain = joint_value - baseline[key].hi
        lower[key] = max(separated, joint_gain)
        if lower[key] < original["gain_lower_by_history"][key] or lower[key] < 0:
            raise ArithmeticError("tightening lost a previously valid lower bound")
        rows[key] = {"terminal": False, "selected_action": policy[key],
                     "separated_gain_lower": separated,
                     "joint_value_lower": joint_value, "joint_gain_lower": joint_gain,
                     "joint_branch_coefficients": tuple(coefficients),
                     "joint_probability_witness": p_joint,
                     "continuation_probability_witness": p_cont,
                     "gain_lower": lower[key]}
    return {"schema": "hepta.finite-history.affine-joint-gain.v1",
            "scope": original["scope"], "objective_id": problem.objective_id,
            "selected_policy": policy, "policy_unchanged": True,
            "original_initial_gain_lower": original["initial_gain_lower"],
            "initial_gain_lower": lower[problem.root], "gain_lower_by_history": lower,
            "derivation_rows": rows, "actual_generator_admitted": False,
            "global_optimum_claimed": False, "unmodeled_selector_cost_supported": False}
