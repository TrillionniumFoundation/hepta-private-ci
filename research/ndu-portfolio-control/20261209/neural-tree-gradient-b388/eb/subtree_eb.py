"""IID first-level-subtree empirical-Bernstein value reader, with Q64 enclosures.

No neural calls occur here. Sampling, total-law and immutable-state assumptions
remain external execution contracts. Shared leaves are never treated as IID.
"""

from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
import hashlib
import json
import re

from certified_intervals import log_scalar


BITS = 64
SCALE = 1 << BITS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def floor_scaled(value):
    value = F(value) * SCALE
    return value.numerator // value.denominator


def ceil_scaled(value):
    value = F(value) * SCALE
    return -((-value.numerator) // value.denominator)


def enclose(lo, hi=None):
    hi = lo if hi is None else hi
    require(lo <= hi, "Reversed numerical interval")
    return floor_scaled(lo), ceil_scaled(hi)


def f(value, income, beta):
    require(value > 0 and income >= 0 and beta > 0, "Positive harmonic domain")
    return value / (income * value + beta)


def combine(children, income, beta):
    require(children, "Empty continuation average")
    # Take the exact mean of fixed-grid endpoint integers, then transform once.
    # No denominator products across siblings are formed.
    denominator = len(children) * SCALE
    lo = f(F(sum(pair[0] for pair in children), denominator), income, beta)
    hi = f(F(sum(pair[1] for pair in children), denominator), income, beta)
    return enclose(lo, hi)


def sqrt_up(value, bits=192):
    value = F(value)
    require(value >= 0, "Negative variance argument")
    scale = 1 << bits
    root = isqrt(value.numerator * scale * scale // value.denominator)
    if F(root * root, scale * scale) < value:
        root += 1
    return F(root, scale)


@lru_cache(maxsize=32)
def logarithm_upper(alpha):
    return log_scalar(4 / F(alpha)).hi


def empirical_mean_interval(intervals, bounds, alpha):
    """Two-sided MP2009 Theorem4, each tail alpha/2, for the true sample values."""
    n, alpha = len(intervals), F(alpha)
    a, b = map(F, bounds)
    require(n >= 2 and 0 < alpha < 1 and a <= b, "Invalid EB profile")
    clipped = [(max(F(lo, SCALE), a), min(F(hi, SCALE), b)) for lo, hi in intervals]
    require(all(lo <= hi for lo, hi in clipped), "Subtree numerical interval misses its true envelope")
    centers = [(lo + hi) / 2 for lo, hi in clipped]
    radii = [(hi - lo) / 2 for lo, hi in clipped]
    mean_lo = sum(lo for lo, _ in clipped) / n
    mean_hi = sum(hi for _, hi in clipped) / n
    center_mean = sum(centers) / n
    center_variance = sum((c - center_mean) ** 2 for c in centers) / (n - 1)
    error_variance = sum(r * r for r in radii) / (n - 1)
    # Orthogonal centering is a contraction in Euclidean norm. This encloses
    # the sample SD even though a numerical midpoint is not the true Z_i.
    variance_upper = (sqrt_up(center_variance) + sqrt_up(error_variance)) ** 2
    width = b - a
    variance_upper = min(variance_upper, width ** 2 * (n * n // 4) / (n * (n - 1)))
    logarithm = logarithm_upper(alpha)
    radius = sqrt_up(2 * variance_upper * logarithm / n) + 7 * width * logarithm / (3 * (n - 1))
    lower, upper = max(a, mean_lo - radius), min(b, mean_hi + radius)
    require(lower <= upper, "Empty EB mean interval")
    return {"mean_interval": (lower, upper), "sample_mean_interval": (mean_lo, mean_hi),
            "sample_variance_upper": variance_upper, "center_variance": center_variance,
            "numerical_radius_square_sum": sum(r * r for r in radii),
            "radius_upper": radius, "logarithm_upper": logarithm,
            "units": n, "alpha": alpha}


def preference_envelopes(branching, income, beta, terminal):
    ranges = [None] * (len(branching) + 1)
    ranges[-1] = terminal
    biases = [F(0)] * (len(branching) + 1)
    lipschitz = [None] * len(branching)
    rounding_width = [F(0)] * (len(branching) + 1)
    rounding_width[-1] = F(2, SCALE)
    for depth in range(len(branching) - 1, -1, -1):
        lo, hi = ranges[depth + 1]
        i, b, n = income[depth], beta[depth], branching[depth]
        L = b / (i * lo + b) ** 2
        A = i * b / (i * lo + b) ** 3
        ranges[depth] = f(lo, i, b), f(hi, i, b)
        biases[depth] = L * biases[depth + 1] + A * (hi - lo) ** 2 / (4 * n)
        lipschitz[depth] = L
        # Rounded endpoints may extend slightly outside the exact envelope.
        # The global positive-domain bound F'<=1/beta is safe there as well.
        rounding_width[depth] = rounding_width[depth + 1] / b + F(2, SCALE)
    return ranges, biases, lipschitz, rounding_width


def plan_alpha(plan, stratum, units):
    require(plan["schema"] == "hepta.harmonic-subtree-eb.plan.v1", "Unknown EB plan")
    require(plan["status"] == "frozen_before_new_sampling", "Plan must be fixed before the new outcomes")
    strata, looks = plan["strata"], plan["registered_looks"]
    require(strata and len(set(strata)) == len(strata) and stratum in strata, "Unregistered stratum")
    require(looks and looks == sorted(set(looks)) and all(type(n) is int and n >= 2 for n in looks)
            and units in looks, "Unregistered sample count or optional look")
    alpha = F(plan["family_alpha"])
    require(0 < alpha < 1, "Invalid family error budget")
    return alpha / (len(strata) * len(looks))


def qualify_forest(trees, specification, plan, stratum):
    """Pool independent first subtrees from SAME fixed input/root/model/profile.

    Each source tree keeps its original branching and may be a training-gradient
    qualification object. Pooling changes this value estimator only; it never
    relabels the gradient objective J_(8,4,4) as J_(64,4,4).
    """
    require(trees and specification["schema"] == "hepta.harmonic-prefix-tree.v1"
            and specification["role"] == "QUALIFICATION", "Unknown generator receipt contract")
    require(specification["last_step_includes_complete_emission"] is True
            and specification["total_bounded_kernel_is_an_assumption"] is True,
            "Full terminal emission and the total-law assumption must be explicit")
    branching = specification["branching"]
    require(branching and all(type(n) is int and n > 0 for n in branching), "Invalid branching")
    require(branching[1:] == plan["inner_branching"], "The common inner subtree law changed")
    if "source_trees_each" in plan:
        require(len(trees) == plan["source_trees_each"] and branching == plan["source_tree_branching"],
                "The registered source-tree count or shape changed")
    income, beta = [F(v) for v in specification["income"]], [F(v) for v in specification["beta"]]
    terminal = tuple(F(v) for v in specification["terminal_inverse_bounds"])
    require(len(income) == len(beta) == len(branching) and min(income) >= 0 and min(beta) > 0
            and len(terminal) == 2 and 0 < terminal[0] <= terminal[1], "Preference/positive envelope")
    require(specification["income"] == plan["income"] and specification["beta"] == plan["beta"]
            and specification["terminal_inverse_bounds"] == plan["terminal_inverse_bounds"], "Frozen value profile differs")
    bindings = specification["bindings"]
    require(set(bindings) == {"model", "encoder", "input", "target", "preference", "kernel", "policy"}
            and all(re.fullmatch(r"[0-9a-f]{64}", value) for value in bindings.values()), "Complete scientific bindings")
    units = len(trees) * branching[0]
    alpha = plan_alpha(plan, stratum, units)
    ranges, biases, lipschitz, rounding = preference_envelopes(branching, income, beta, terminal)
    addresses, collected, root_plugins = set(), [], []
    root_hash = trees[0]["state_sha256"]
    node_count, leaf_count = 0, 0

    def visit(node, depth, parent):
        nonlocal node_count, leaf_count
        node_count += 1
        require(node["bindings"] == bindings and node["depth"] == depth, "Changed node identity/depth")
        require(re.fullmatch(r"[0-9a-f]{64}", node["state_sha256"]), "Invalid complete-state identity")
        if depth:
            address = node["innovation_address"]
            require(node["parent_state_sha256"] == parent and isinstance(address, str)
                    and address and address not in addresses, "Duplicate innovation or false prefix link")
            addresses.add(address)
        if depth == len(branching):
            require(node["status"] == "delivered" and "children" not in node, "Incomplete delivery")
            media = node["complete_media_sha256"]
            require(set(media) == {"text", "image", "audio", "video"}
                    and all(re.fullmatch(r"[0-9a-f]{64}", value) for value in media.values()), "Missing joint media")
            interval = tuple(F(v) for v in node["inverse_interval"])
            require(len(interval) == 2 and terminal[0] <= interval[0] <= interval[1] <= terminal[1],
                    "Registered terminal payoff bounds changed")
            leaf_count += 1
            return enclose(*interval)
        require(node["status"] == "complete_prefix" and len(node["children"]) == branching[depth],
                "Partial or altered branching")
        children = [visit(child, depth + 1, node["state_sha256"]) for child in node["children"]]
        if depth == 0:
            collected.extend(children)
        return combine(children, income[depth], beta[depth])

    for tree in trees:
        require(tree["state_sha256"] == root_hash, "Different initial states cannot be pooled as IID units")
        root_plugins.append(visit(tree, 0, None))
    widths, product = [], 1
    for n in branching:
        product *= n
        widths.append(product)
    require(len(addresses) == len(trees) * sum(widths) and leaf_count == len(trees) * widths[-1]
            and len(collected) == units, "Incomplete independent unit population")
    statistic = empirical_mean_interval(collected, ranges[1], alpha)
    lo, hi = statistic["mean_interval"]
    # The population continuation is ABOVE the expected finite-inner-tree value.
    continuation = lo, min(ranges[1][1], hi + biases[1])
    value = tuple(f(v, income[0], beta[0]) for v in continuation)
    estimator = combine(collected, income[0], beta[0])
    serial_stat = {key: ([str(v) for v in val] if isinstance(val, tuple) else str(val)
                        if isinstance(val, F) else val) for key, val in statistic.items()}
    return {"schema": "hepta.harmonic-subtree-eb.certificate.v1", "complete": True,
            "bindings": bindings, "specification_sha256": identity(specification), "plan_sha256": identity(plan),
            "stratum": stratum, "family_alpha": plan["family_alpha"], "per_look_alpha": str(alpha),
            "each_tail_alpha": str(alpha / 2), "registered_looks": plan["registered_looks"],
            "independent_first_level_units": units, "source_tree_count": len(trees),
            "source_tree_branching": branching, "inner_downward_bias_bound": str(biases[1]),
            "continuation_mean_interval": list(map(str, continuation)),
            "root_inverse_interval": list(map(str, value)),
            "root_utility_interval": [str(1 / value[1]), str(1 / value[0])],
            "pooled_plugin_Q64_interval": [str(F(v, SCALE)) for v in estimator],
            "source_tree_plugin_Q64_intervals": [[str(F(v, SCALE)) for v in row] for row in root_plugins],
            "first_subtree_Q64_intervals": [[str(F(v, SCALE)) for v in row] for row in collected],
            "statistics": serial_stat,
            "first_subtree_added_rounding_width_bound_excluding_supplied_leaf_enclosures": str(rounding[1]),
            "core_transitions": len(addresses), "complete_outputs": leaf_count, "read_nodes": node_count,
            "conditional_iid_total_law_and_truthful_adapter_remain_assumptions": True,
            "new_population_origin_verified_by_reader": False,
            "caller_must_enforce_exclusion_of_old_parity_or_previously_observed_trees": True,
            "source_gradient_objective_changed": False, "neural_executions_by_reader": 0}
