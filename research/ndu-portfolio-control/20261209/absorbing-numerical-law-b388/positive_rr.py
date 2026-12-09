"""Positive complement-geometric estimator of recursive harmonic continuation.

The executable v1 uses a fixed finite cap and time-only, parameter-independent
preferences. Auxiliary shape draws are independent of every generator draw.
There is no neural implementation or optimizer in this module.
"""

from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def harmonic(z, c, beta):
    return z / (beta + c * z)


@dataclass(frozen=True)
class Profile:
    income: tuple
    beta: tuple
    terminal_bounds: tuple
    cap: int

    def __post_init__(self):
        require(type(self.income) is tuple and type(self.beta) is tuple
                and type(self.terminal_bounds) is tuple, "Preference containers must be immutable tuples")
        require(self.income and len(self.income) == len(self.beta), "Horizon mismatch")
        require(all(isinstance(v, F) and v >= 0 for v in self.income)
                and all(isinstance(v, F) and v > 0 for v in self.beta), "Fixed positive preference domain")
        require(len(self.terminal_bounds) == 2 and all(isinstance(v, F) for v in self.terminal_bounds)
                and 0 < self.terminal_bounds[0] <= self.terminal_bounds[1], "Known terminal positive bounds required")
        require(type(self.cap) is int and self.cap >= 0, "Cap L must be a fixed nonnegative integer")

    @property
    def horizon(self):
        return len(self.income)

    def specification(self):
        return {"schema": "hepta.positive-complement-rr.profile.v1",
                "income": list(map(str, self.income)), "beta": list(map(str, self.beta)),
                "terminal_bounds": list(map(str, self.terminal_bounds)), "cap_L": self.cap,
                "max_children_each_node": self.cap + 1,
                "shape_independent_of_generator_parameters_and_innovations": True}

    def constants(self):
        upper = [None] * (self.horizon + 1)
        upper[-1] = self.terminal_bounds[1]
        continuation_probability = [None] * self.horizon
        for t in range(self.horizon - 1, -1, -1):
            c, beta, M = self.income[t], self.beta[t], upper[t + 1]
            upper[t] = harmonic(M, c, beta)
            continuation_probability[t] = c * M / (beta + c * M)
        a = self.terminal_bounds[0] / self.terminal_bounds[1]
        sample_lower = [a * M for M in upper]
        true_lower = [None] * (self.horizon + 1)
        true_lower[-1] = self.terminal_bounds[0]
        for t in range(self.horizon - 1, -1, -1):
            true_lower[t] = harmonic(true_lower[t + 1], self.income[t], self.beta[t])
        return upper, continuation_probability, a, sample_lower, true_lower

    def bounds(self):
        upper, r, a, lower, true_lower = self.constants()
        B = [F(0)] * (self.horizon + 1)
        L, tail = [None] * self.horizon, [None] * self.horizon
        for t in range(self.horizon - 1, -1, -1):
            L[t] = self.beta[t] / (self.beta[t] + self.income[t] * lower[t + 1]) ** 2
            tail[t] = upper[t] * (r[t] * (1 - a)) ** (self.cap + 1)
            B[t] = L[t] * B[t + 1] + tail[t]
        return {"upper": list(map(str, upper)), "sample_lower": list(map(str, lower)),
                "true_population_lower": list(map(str, true_lower)),
                "continuation_coin_probability": list(map(str, r)),
                "relative_terminal_lower": str(a), "lipschitz": list(map(str, L)),
                "local_truncation_tail": list(map(str, tail)),
                "population_minus_capped_expectation_bound": list(map(str, B)),
                "root_bias_bound": str(B[0])}

    def child_count_law(self, depth):
        r = self.constants()[1][depth]
        # N=min(positive geometric, L+1). The final mass includes its full tail.
        return tuple((n, (1 - r) * r ** (n - 1)) for n in range(1, self.cap + 1)) + (
            (self.cap + 1, r ** self.cap),)

    def expected_cost(self):
        _, r, _, _, _ = self.constants()
        means = [(1 - value ** (self.cap + 1)) / (1 - value) for value in r]
        uncapped = [1 / (1 - value) for value in r]
        product_cap = product_uncapped = F(1)
        cores_cap = cores_uncapped = F(0)
        maximum_product = 1
        maximum_cores = 0
        for a, b in zip(means, uncapped, strict=True):
            product_cap *= a
            product_uncapped *= b
            cores_cap += product_cap
            cores_uncapped += product_uncapped
            maximum_product *= self.cap + 1
            maximum_cores += maximum_product
        p = 1 / product_uncapped
        return {"expected_capped_children_each_depth": list(map(str, means)),
                "expected_capped_leaves": str(product_cap), "expected_capped_core_callbacks": str(cores_cap),
                "expected_uncapped_leaves": str(product_uncapped), "expected_uncapped_core_callbacks": str(cores_uncapped),
                "uncapped_total_leaf_positive_geometric_success": str(p),
                "maximum_capped_leaves": maximum_product, "maximum_capped_core_callbacks": maximum_cores,
                "uncapped_has_fixed_total_work_bound": False,
                "unit_costs_do_not_include_artifact_IO_or_wall_time": True}


def capped_mean(z, profile, depth):
    upper, r, _, _, _ = profile.constants()
    # For arbitrary scalar z supporting arithmetic (including first-order duals).
    q = r[depth] * (1 - z / upper[depth + 1])
    return harmonic(z, profile.income[depth], profile.beta[depth]) * (1 - q ** (profile.cap + 1))


def draw_shape(profile, coin):
    """coin(address, trial, probability) -> (bool, retained audit receipt).

    The caller owns a separate auxiliary stream. This routine runs no model.
    Every node has at least one child; reaching the cap is ordinary declared
    estimator behavior, never a generation failure or a replacement output.
    """
    upper, probabilities, _, _, _ = profile.constants()
    profile_hash = digest(profile.specification())

    def visit(address):
        depth = len(address)
        node = {"address": list(address), "depth": depth, "profile_sha256": profile_hash}
        if depth == profile.horizon:
            node["terminal"] = True
            return node
        count, coins = 1, []
        r = probabilities[depth]
        if r:
            for trial in range(profile.cap):
                outcome, receipt = coin(address, trial, r)
                require(type(outcome) is bool and isinstance(receipt, dict), "Malformed auxiliary coin receipt")
                coins.append({"trial": trial, "probability": str(r), "continue": outcome, "receipt": receipt})
                if not outcome:
                    break
                count += 1
        node["auxiliary_coins"] = coins
        node["children"] = [visit(address + (j,)) for j in range(count)]
        return node
    return visit(())


def validate_shape(shape, profile):
    profile_hash = digest(profile.specification())
    counts = {"core_callbacks": 0, "leaf_callbacks": 0, "auxiliary_coin_draws": 0}
    probabilities = profile.constants()[1]

    def visit(node, address):
        depth = len(address)
        require(node["address"] == list(address) and node["depth"] == depth
                and node["profile_sha256"] == profile_hash, "Shape/profile identity changed")
        if depth == profile.horizon:
            require(node["terminal"] is True and "children" not in node, "Incomplete terminal shape")
            counts["leaf_callbacks"] += 1
            return
        coins = node["auxiliary_coins"]
        require(len(coins) <= profile.cap, "Unregistered auxiliary tail")
        require(all(row["trial"] == j and row["probability"] == str(probabilities[depth])
                    and type(row["continue"]) is bool for j, row in enumerate(coins)), "Changed coin law")
        if probabilities[depth] == 0:
            require(not coins, "Zero-probability shape consumed an auxiliary coin")
        elif len(coins) < profile.cap:
            require(coins and coins[-1]["continue"] is False, "Unrecorded shape termination")
        require(all(row["continue"] for row in coins[:-1]), "A shape continued after its stopping coin")
        expected = 1 + sum(row["continue"] for row in coins)
        require(len(node["children"]) == expected and 1 <= expected <= profile.cap + 1, "Wrong child population")
        counts["core_callbacks"] += expected
        counts["auxiliary_coin_draws"] += len(coins)
        for j, child in enumerate(node["children"]):
            visit(child, address + (j,))
    visit(shape, ())
    return counts


def evaluate_exact(shape, profile, initial_state, clone, transition, delivered_leaf, state_identity):
    """Reference rational-value callback API, never silently retries a failure.

    transition must execute exactly one registered model transition, preserving
    the original parent; delivered_leaf must consume a genuine complete output
    before returning its registered full-Q inverse payoff. This routine cannot
    independently prove those callback semantics.
    """
    counts = validate_shape(shape, profile)
    upper, _, a, _, _ = profile.constants()
    values = {}

    def visit(node, state):
        address, depth = tuple(node["address"]), node["depth"]
        if depth == profile.horizon:
            value = delivered_leaf(state, address)
            require(isinstance(value, F) and profile.terminal_bounds[0] <= value <= profile.terminal_bounds[1],
                    "Delivered terminal inverse is outside the frozen bounds")
        else:
            parent_pin, complement = state_identity(state), F(1)
            for child in node["children"]:
                following = transition(clone(state), tuple(child["address"]))
                require(state_identity(state) == parent_pin, "A child mutated the true original prefix")
                z = visit(child, following)
                complement *= 1 - z / upper[depth + 1]
            value = upper[depth] * (1 - complement)
        require(a * upper[depth] <= value <= upper[depth], "Positive RR estimator envelope violated")
        values[address] = value
        return value
    root = visit(shape, initial_state)
    return root, values, counts


def product_value(child_values, current_upper, next_upper):
    """Algebra for a tensor adapter; constants must be fixed, not trained.

    The caller supplies numeric/tensor coefficients compatible with its scalar
    type. Automatic differentiation retains the whole live parent graph.
    """
    require(child_values, "A positive RR node cannot have zero children")
    product = 1
    for value in child_values:
        product = product * (1 - value / next_upper)
    return current_upper * (1 - product)


def factor_bindings(shape, profile, terminal_score_families=("text", "raw_media")):
    """One aggregate core-H factor per true transition, plus declared emissions."""
    validate_shape(shape, profile)
    require(len(set(terminal_score_families)) == len(terminal_score_families)
            and set(terminal_score_families) <= {"text", "raw_media"}, "Unknown terminal representation")
    result = {}
    def visit(node):
        address = tuple(node["address"])
        label = ".".join(map(str, address))
        if address:
            result["core_H:" + label] = ("core_H", address)
        if node["depth"] == profile.horizon:
            for family in terminal_score_families:
                result[family + ":" + label] = family, address
        else:
            for child in node["children"]:
                visit(child)
    visit(shape)
    return result


def retained_tree_value(shape, profile, leaf_values, constant=lambda value: value, replacement=None):
    """Recompute the entire RR root from retained leaf scalars or tensors.

    replacement=(nonroot subtree address, fixed scalar) gives a whole-subtree
    baseline. The replaced subtree's leaf values are not read by this recursion.
    constant converts frozen rational coefficients to the caller's scalar type.
    """
    validate_shape(shape, profile)
    upper = profile.constants()[0]
    leaves, addresses = set(), set()
    def inventory(node):
        address = tuple(node["address"])
        addresses.add(address)
        if node["depth"] == profile.horizon:
            leaves.add(address)
        else:
            for child in node["children"]:
                inventory(child)
    inventory(shape)
    require(set(leaf_values) == leaves, "Incomplete or extraneous delivered leaf population")
    if replacement is not None:
        require(replacement[0] in addresses and replacement[0] != (), "Unknown affected subtree")
    def visit(node):
        address, depth = tuple(node["address"]), node["depth"]
        if replacement is not None and address == replacement[0]:
            return replacement[1]
        if depth == profile.horizon:
            return leaf_values[address]
        return product_value([visit(child) for child in node["children"]],
                             constant(upper[depth]), constant(upper[depth + 1]))
    return visit(shape)


def whole_tree_score_surrogate(primal, factors, expected_edges):
    """First-order score assembly; no auxiliary-coin score is admissible in v1."""
    require(len({row["edge_id"] for row in factors}) == len(factors)
            and {row["edge_id"] for row in factors} == set(expected_edges), "Missing/duplicate stochastic factor")
    result = primal
    for row in factors:
        require(row["family"] in {"core_H", "actor", "text", "raw_media"}
                and expected_edges[row["edge_id"]] == (row["family"], row["subtree"]),
                "Invalid, misbound or parameter-dependent auxiliary score")
        log_factor = row["log_factor"]
        coefficient = (primal - row["outside_subtree_baseline"]).detach()
        result = result + coefficient * (log_factor - log_factor.detach())
    return result
