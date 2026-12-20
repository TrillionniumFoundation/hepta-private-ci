"""Fixed-profile first-order NDU with conditionally deterministic node reward rates.

Profiles, topology and observability semantics are fixed. The rate at a node is
independent of that node's branch outcome conditional on its current state.
This binary64 reference is not a strict-real interval certificate and does not
implement random edge rewards, learned profiles, Torch or a training loop.
"""
from dataclasses import dataclass
from math import fsum, inf, isfinite, nextafter

import recursive_ndu_adjoint as core
from neural_ndu_bridge import BranchSpec, GraphSpec


@dataclass(frozen=True)
class RewardBoundValue:
    value: float
    terminal_gradient: tuple[float, ...]
    edge_weight_gradient: tuple[float, ...]
    reward_rate_gradient: tuple[float, ...]
    max_implicit_residual: float


@dataclass(frozen=True)
class _RewardLocal:
    value: float
    child_gradient: tuple[float, ...]
    weight_gradient: tuple[float, ...]
    rate_gradient: float
    implicit_residual: float


def _finite_product(left, right, label):
    value = left * right
    if not isfinite(value):
        raise ArithmeticError(label + " exceeds binary64 range")
    return value


def _finite_sum(values, label):
    terms = tuple(values)
    if not all(isfinite(value) for value in terms):
        raise ArithmeticError(label + " has a nonfinite term")
    try:
        value = fsum(terms)
    except (OverflowError, ValueError) as error:
        raise ArithmeticError(label + " exceeds binary64 range") from error
    if not isfinite(value):
        raise ArithmeticError(label + " is nonfinite")
    return value


def _as_floats(values, label):
    try:
        return tuple(float(value) for value in values)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(label + " must be scalar numbers representable in binary64") from error


def _positive_mass(weights):
    if not weights or not all(isfinite(value) and value >= 0 for value in weights):
        raise ValueError("finite nonnegative branch weights required")
    try:
        mass = fsum(weights)
    except (OverflowError, ValueError) as error:
        raise ValueError("branch weight mass must be finite") from error
    if not isfinite(mass) or mass <= 0:
        raise ValueError("each branch requires positive finite weight mass")
    return mass


def _inverse_on_unit_interval(rhs, a, b, upper_rhs):
    """Solve only after the actual reward-adjusted RHS has passed its domain."""
    if not all(isfinite(value) for value in (rhs, a, b, upper_rhs)):
        raise ArithmeticError("nonfinite implicit coefficient or RHS")
    if rhs < 0 or rhs > upper_rhs:
        raise ValueError("reward-adjusted RHS outside [0,F(1)] in binary64")
    if rhs == 0:
        return 0.0
    if rhs == upper_rhs:
        return 1.0
    if b == 0:
        value = rhs / a
    else:
        # F(y)>=a*y supplies a small bracket for small positive utilities.
        low, high = 0.0, min(1.0, rhs / a)
        if high == 0:
            raise ArithmeticError("positive implicit root below binary64 resolution")

        def polynomial(point):
            return _finite_product(
                point,
                _finite_sum((a, _finite_product(b, point * point, "cubic bracket term")), "implicit bracket coefficient"),
                "implicit bracket polynomial",
            )

        if polynomial(high) < rhs:
            if high >= 1.0:
                raise ArithmeticError("unit-interval bracket not resolved in binary64")
            high = nextafter(high, inf)
        if not 0 < high <= 1 or polynomial(high) < rhs:
            raise ArithmeticError("implicit upper bracket not established in binary64")
        for _ in range(96):
            middle = low + (high - low) / 2
            if middle == low or middle == high:
                break
            observed = polynomial(middle)
            if observed == rhs:
                low = high = middle
                break
            if observed < rhs:
                low = middle
            else:
                high = middle
        value = min((low, high), key=lambda point: abs(polynomial(point) - rhs))
    if not isfinite(value) or not 0 <= value <= 1:
        raise ArithmeticError("implicit inverse left its validated unit interval")
    if rhs > 0 and value == 0:
        raise ArithmeticError("positive implicit root not resolved in binary64")
    return value


def _local_with_rate(children, weights, mass, profile, rate):
    if not children or len(children) != len(weights):
        raise ValueError("matching children and raw weights required")
    if not all(isfinite(value) and 0 <= value <= 1 for value in children):
        raise ValueError("continuation values must lie in [0,1]")
    probabilities = tuple(weight / mass for weight in weights)
    mean = _finite_sum((p * value for p, value in zip(probabilities, children)), "conditional mean")
    variance = _finite_sum((p * (value - mean) ** 2 for p, value in zip(probabilities, children)), "conditional centered variance")
    if variance < 0:
        raise ArithmeticError("negative numerical centered variance")
    risk = _finite_product(profile.alpha, variance, "variance penalty")
    integrated_reward = _finite_product(profile.dt, rate, "integrated node reward")
    rhs = _finite_sum((integrated_reward, mean, -risk), "reward-adjusted RHS")
    a = _finite_sum((1.0, _finite_product(profile.dt, profile.beta, "linear profile coefficient")), "linear inverse coefficient")
    b = _finite_product(profile.dt, profile.cubic, "cubic inverse coefficient")
    upper_rhs = _finite_sum((a, b), "F(1)")
    if rhs < 0 or rhs > upper_rhs:
        raise ValueError("reward-adjusted RHS outside [0,F(1)] in binary64")
    value = _inverse_on_unit_interval(rhs, a, b, upper_rhs)
    slope = _finite_sum((a, 3 * b * value * value), "implicit inverse slope")
    if slope <= 0:
        raise ArithmeticError("nonpositive implicit slope")
    child_gradient = tuple(
        p * (1 - 2 * profile.alpha * (child - mean)) / slope
        for p, child in zip(probabilities, children)
    )
    centered_influence = tuple(
        (child - mean) - profile.alpha * ((child - mean) ** 2 - variance)
        for child in children
    )
    # Preserve the original stable division helper without modifying its bytes.
    weight_gradient = tuple(
        core._divide_by_product(influence, mass, slope)
        for influence in centered_influence
    )
    rate_gradient = profile.dt / slope
    polynomial_value = _finite_sum((a * value, b * value ** 3), "inverse residual polynomial")
    residual = _finite_sum((polynomial_value, -rhs), "implicit residual")
    if not all(isfinite(x) for x in (value, *child_gradient, *weight_gradient, rate_gradient, residual)):
        raise ArithmeticError("nonfinite local reward-aware derivative")
    return _RewardLocal(value, child_gradient, weight_gradient, rate_gradient, residual)


def _reachable_order(spec, branch_by_name):
    known = set(spec.terminals) | set(branch_by_name)
    marked, order = {}, []
    stack = [(spec.root, False)]
    while stack:
        name, expanded = stack.pop()
        if name not in known:
            raise ValueError("missing child in continuation graph")
        if expanded:
            marked[name] = 2
            order.append(name)
            continue
        state = marked.get(name, 0)
        if state == 2:
            continue
        if state == 1:
            raise ValueError("cycle in reachable continuation graph")
        marked[name] = 1
        stack.append((name, True))
        branch = branch_by_name.get(name)
        if branch is not None:
            stack.extend((child, False) for child in reversed(branch.children))
    return order


def evaluate_with_reward_rates(spec, terminal_values, edge_weights, node_reward_rates):
    """Evaluate fixed profiles, actual RHS domains and all uses of a finite DAG.

    Rates follow spec.branches order, including finite unreachable placeholders.
    Weights follow branches then children. Every supplied scalar domain and
    branch mass is checked, but only the root-reachable graph is evaluated.
    Boundary gradients are derivatives of the smooth extension, restricted to
    feasible directions. No RHS or output clipping is performed.
    """
    spec.validate()
    terminals = _as_floats(terminal_values, "terminal values")
    weights = _as_floats(edge_weights, "edge weights")
    rates = _as_floats(node_reward_rates, "node reward rates")
    if len(terminals) != len(spec.terminals) or len(weights) != spec.edge_count:
        raise ValueError("terminal or flattened edge shape mismatch")
    if len(rates) != len(spec.branches):
        raise ValueError("one node reward rate per declared branch required")
    if not all(isfinite(value) and 0 <= value <= 1 for value in terminals):
        raise ValueError("all terminal utilities must be finite in [0,1]")
    if not all(isfinite(weight) and weight >= 0 for weight in weights):
        raise ValueError("all raw weights must be finite and nonnegative")
    if not all(isfinite(rate) for rate in rates):
        raise ValueError("all node reward rates must be finite")
    terminal_by_name = dict(zip(spec.terminals, terminals))
    branch_by_name = {branch.name: branch for branch in spec.branches}
    local_weights, masses, rate_by_name = {}, {}, {}
    cursor = 0
    for branch, rate in zip(spec.branches, rates):
        end = cursor + len(branch.children)
        local = weights[cursor:end]
        local_weights[branch.name] = local
        masses[branch.name] = _positive_mass(local)
        rate_by_name[branch.name] = rate
        cursor = end
    order = _reachable_order(spec, branch_by_name)
    values, locals_ = {}, {}
    for name in order:
        branch = branch_by_name.get(name)
        if branch is None:
            values[name] = terminal_by_name[name]
        else:
            local = _local_with_rate(
                tuple(values[child] for child in branch.children),
                local_weights[name], masses[name], branch.profile, rate_by_name[name],
            )
            values[name], locals_[name] = local.value, local
    adjoint = dict.fromkeys(order, 0.0)
    adjoint[spec.root] = 1.0
    weight_cotangents, rate_cotangents = {}, {}
    for name in reversed(order):
        branch = branch_by_name.get(name)
        if branch is None:
            continue
        local, scale = locals_[name], adjoint[name]
        for child, derivative in zip(branch.children, local.child_gradient):
            contribution = _finite_product(scale, derivative, "child adjoint product")
            adjoint[child] = _finite_sum((adjoint[child], contribution), "reused-child adjoint accumulation")
        weight_cotangents[name] = tuple(
            _finite_product(scale, value, "raw-weight cotangent") for value in local.weight_gradient
        )
        rate_cotangents[name] = _finite_product(scale, local.rate_gradient, "reward-rate cotangent")
    terminal_gradient = tuple(adjoint.get(name, 0.0) for name in spec.terminals)
    edge_gradient = tuple(
        value for branch in spec.branches
        for value in weight_cotangents.get(branch.name, (0.0,) * len(branch.children))
    )
    rate_gradient = tuple(rate_cotangents.get(branch.name, 0.0) for branch in spec.branches)
    residual = max((abs(local.implicit_residual) for local in locals_.values()), default=0.0)
    if not all(isfinite(x) for x in (values[spec.root], *terminal_gradient, *edge_gradient, *rate_gradient, residual)):
        raise ArithmeticError("nonfinite graph reward-aware adjoint")
    return RewardBoundValue(values[spec.root], terminal_gradient, edge_gradient, rate_gradient, residual)


def contract_shared_parameters_with_reward_rates(
    result, terminal_jacobian, edge_weight_jacobian, reward_rate_jacobian
):
    """Contract all three output families in the same ordered shared theta.

    Profiles have no Jacobian input. This small dense diagnostic rejects
    nonfinite cotangents, Jacobian entries, products, fsum results and final
    outputs. An intermediate overflow can reject a mathematically cancelling
    finite result; this is not a claim that its exact gradient is infinite.
    """
    terminal = tuple(_as_floats(row, "terminal Jacobian row") for row in terminal_jacobian)
    weights = tuple(_as_floats(row, "raw-weight Jacobian row") for row in edge_weight_jacobian)
    rates = tuple(_as_floats(row, "reward-rate Jacobian row") for row in reward_rate_jacobian)
    if len(terminal) != len(result.terminal_gradient) or len(weights) != len(result.edge_weight_gradient) or len(rates) != len(result.reward_rate_gradient):
        raise ValueError("all three Jacobian row counts must match the bound outputs")
    rows = terminal + weights + rates
    width = len(rows[0]) if rows else 0
    if not all(len(row) == width and all(isfinite(x) for x in row) for row in rows):
        raise ValueError("finite Jacobian rows with one shared parameter order required")
    multipliers = result.terminal_gradient + result.edge_weight_gradient + result.reward_rate_gradient
    if not all(isfinite(scale) for scale in multipliers):
        raise ArithmeticError("nonfinite output cotangent")
    contracted = []
    for column in range(width):
        terms = tuple(
            _finite_product(scale, row[column], "shared-parameter product")
            for scale, row in zip(multipliers, rows)
        )
        contracted.append(_finite_sum(terms, "shared-parameter derivative"))
    return tuple(contracted)
