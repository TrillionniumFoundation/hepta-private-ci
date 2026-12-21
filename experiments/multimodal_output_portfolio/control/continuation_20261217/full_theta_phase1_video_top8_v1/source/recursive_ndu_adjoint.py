"""Finite-event recursive utility and its adjoint, in double precision.

This differentiable reference uses a fixed observable graph. It does not
differentiate a quantizer, compile a policy, or invoke a model. Costs already
included at a leaf must not be charged again at an interior node.
"""
from dataclasses import dataclass
from math import exp, frexp, fsum, isfinite, ldexp, nextafter, inf
from typing import Mapping


@dataclass(frozen=True)
class Profile:
    alpha: float = 0.0
    beta: float = 0.0
    cubic: float = 0.0
    dt: float = 0.125

    def validate(self):
        if not isfinite(self.alpha) or not 0 <= self.alpha <= 0.5:
            raise ValueError("alpha must lie in [0, 1/2]")
        for x in (self.beta, self.cubic, self.dt):
            if not isfinite(x) or not 0 <= x <= 1e6:
                raise ValueError("bounded nonnegative numeric profile required")


@dataclass(frozen=True)
class LocalValue:
    value: float
    probabilities: tuple[float, ...]
    child_gradient: tuple[float, ...]
    weight_gradient: tuple[float, ...]
    logit_gradient: tuple[float, ...]
    profile_gradient: Mapping[str, float]
    mean: float
    variance: float
    implicit_residual: float


def softmax(logits):
    logits = tuple(float(x) for x in logits)
    if not logits or len(logits) > 512 or not all(isfinite(x) for x in logits):
        raise ValueError("one to 512 finite logits required")
    top = max(logits)
    unnormalized = tuple(exp(x - top) for x in logits)
    total = fsum(unnormalized)
    return tuple(x / total for x in unnormalized)


def _divide_by_product(numerator, left, right):
    if numerator == 0:
        return 0.0
    m, e = frexp(numerator)
    lm, le = frexp(left)
    rm, re = frexp(right)
    try:
        value = ldexp(m / (lm * rm), e - le - re)
    except OverflowError as error:
        raise ArithmeticError("weight derivative exceeds binary64 range") from error
    if not isfinite(value):
        raise ArithmeticError("nonfinite weight derivative")
    return value


def local_value(children, weights, profile=Profile()):
    """Return R and derivatives, including changes in the probability law.

    weights are normalized internally. weight_gradient differentiates these
    unnormalized nonnegative weights. logit_gradient differentiates logits
    whose softmax equals the returned probabilities. At zero weight the
    weight derivative denotes the one-sided feasible extension.
    """
    profile.validate()
    x, w = tuple(map(float, children)), tuple(map(float, weights))
    if not x or len(x) > 512 or len(x) != len(w):
        raise ValueError("matching one to 512 children and weights required")
    if not all(isfinite(v) and 0 <= v <= 1 for v in x):
        raise ValueError("child utilities must lie in [0, 1]")
    if not all(isfinite(v) and v >= 0 for v in w):
        raise ValueError("finite nonnegative weights required")
    try:
        total = fsum(w)
    except OverflowError as error:
        raise ValueError("weight mass exceeds binary64 range") from error
    if not isfinite(total) or total <= 0:
        raise ValueError("positive finite weight mass required")
    q = tuple(v / total for v in w)
    mean = fsum(p * v for p, v in zip(q, x))
    variance = fsum(p * (v - mean) ** 2 for p, v in zip(q, x))
    rhs = mean - profile.alpha * variance
    if not isfinite(rhs) or rhs < 0:
        raise ArithmeticError("invalid bounded mean-variance calculation")
    a, b = 1 + profile.dt * profile.beta, profile.dt * profile.cubic
    if rhs == 0:
        y = 0.0
    elif b == 0:
        y = rhs / a
    else:
        low, high = 0.0, rhs / a
        if high == 0:
            raise ArithmeticError("positive implicit root below binary64 range")
        def polynomial(point):
            return point * (a + b * point * point)
        if polynomial(high) < rhs:
            high = nextafter(high, inf)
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
        y = min((low, high), key=lambda point: abs(polynomial(point) - rhs))
        if y == 0:
            raise ArithmeticError("positive implicit root not resolved in binary64")
    if rhs > 0 and y == 0:
        raise ArithmeticError("positive utility below binary64 range")
    slope = a + 3 * b * y * y
    child = tuple(p * (1 - 2 * profile.alpha * (v - mean)) / slope
                  for p, v in zip(q, x))
    influence = tuple(v - profile.alpha * v * v +
                      2 * profile.alpha * mean * v for v in x)
    center = fsum(p * v for p, v in zip(q, influence))
    normalized_weights = tuple(_divide_by_product(v - center, total, slope) for v in influence)
    logits = tuple(p * (v - center) / slope for p, v in zip(q, influence))
    parameters = {
        "alpha": -variance / slope,
        "beta": -profile.dt * y / slope,
        "cubic": -profile.dt * y ** 3 / slope,
        "dt": -(profile.beta * y + profile.cubic * y ** 3) / slope,
    }
    if not all(isfinite(v) for v in (y, *child, *normalized_weights, *logits, *parameters.values())):
        raise ArithmeticError("nonfinite utility derivative")
    return LocalValue(y, q, child, normalized_weights, logits, parameters,
                      mean, variance, a * y + b * y ** 3 - rhs)


@dataclass(frozen=True)
class Leaf:
    value: float


@dataclass(frozen=True)
class Branch:
    children: tuple[str, ...]
    weights: tuple[float, ...]
    profile: Profile = Profile()


@dataclass(frozen=True)
class TreeValue:
    value: float
    values: Mapping[str, float]
    node_adjoint: Mapping[str, float]
    terminal_gradient: Mapping[str, float]
    weight_gradient: Mapping[str, tuple[float, ...]]
    logit_gradient: Mapping[str, tuple[float, ...]]
    profile_gradient: Mapping[str, Mapping[str, float]]
    max_implicit_residual: float


def evaluate(nodes: Mapping[str, Leaf | Branch], root: str):
    """Accumulate all uses in one fixed finite DAG.

    A reused node must denote the same observable continuation problem. This
    routine cannot prove that information equivalence for its caller. Shared
    neural parameters require a further Jacobian contraction.
    """
    if not 0 < len(nodes) <= 4096 or root not in nodes:
        raise ValueError("bounded nonempty graph and existing root required")
    marked, order, edges = {}, [], 0
    stack = [(root, False)]
    while stack:
        name, expanded = stack.pop()
        if name not in nodes:
            raise ValueError("missing child")
        if expanded:
            marked[name] = 2
            order.append(name)
            continue
        mark = marked.get(name, 0)
        if mark == 2:
            continue
        if mark == 1:
            raise ValueError("cycle in continuation graph")
        node = nodes[name]
        marked[name] = 1
        stack.append((name, True))
        if isinstance(node, Branch):
            if len(node.children) != len(node.weights) or not 0 < len(node.children) <= 512:
                raise ValueError("branch shape")
            edges += len(node.children)
            if edges > 131072:
                raise ValueError("edge bound")
            stack.extend((child, False) for child in reversed(node.children))
        elif not isinstance(node, Leaf):
            raise TypeError("Leaf or Branch required")
    values, locals_ = {}, {}
    for name in order:
        node = nodes[name]
        if isinstance(node, Leaf):
            value = float(node.value)
            if not isfinite(value) or not 0 <= value <= 1:
                raise ValueError("terminal utility domain")
            values[name] = value
        else:
            local = local_value([values[c] for c in node.children], node.weights, node.profile)
            values[name], locals_[name] = local.value, local
    adjoint = dict.fromkeys(order, 0.0)
    adjoint[root] = 1.0
    weights, logits, parameters = {}, {}, {}
    for name in reversed(order):
        node = nodes[name]
        if isinstance(node, Branch):
            scale, local = adjoint[name], locals_[name]
            for child, derivative in zip(node.children, local.child_gradient):
                adjoint[child] += scale * derivative
            weights[name] = tuple(scale * v for v in local.weight_gradient)
            logits[name] = tuple(scale * v for v in local.logit_gradient)
            parameters[name] = {k: scale * v for k, v in local.profile_gradient.items()}
    terminals = {n: adjoint[n] for n in order if isinstance(nodes[n], Leaf)}
    residual = max((abs(v.implicit_residual) for v in locals_.values()), default=0.0)
    return TreeValue(values[root], values, adjoint, terminals, weights, logits,
                     parameters, residual)
