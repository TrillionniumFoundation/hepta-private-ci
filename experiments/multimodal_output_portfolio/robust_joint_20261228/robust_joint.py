"""Research reference: anytime finite joint-law sets and exact TV entropic bounds.

Real-arithmetic guarantees require the complete finite support and a frozen
conditional kernel. Floating-point results are diagnostics, not interval arithmetic.
"""

from dataclasses import dataclass
import math


def anytime_tv_radius(n, support_size, row_count, alpha):
    """Union-bound confidence sequence; TV is one half of the l1 distance."""
    for name, value in [("n", n), ("support_size", support_size),
                        ("row_count", row_count)]:
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    if not math.isfinite(alpha) or not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be in (0, 1)")
    if support_size == 1:
        return 0.0
    log_subsets = (support_size * math.log(2.0)
                   + math.log1p(-math.exp((1 - support_size) * math.log(2.0))))
    log_union = (log_subsets + math.log(row_count) + 2 * math.log(n)
                 + math.log(math.pi**2 / 6.0) - math.log(alpha))
    return min(1.0, math.sqrt(log_union / (2.0 * n)))


def _validated_distribution(probabilities, payoffs, eta):
    p, x = tuple(map(float, probabilities)), tuple(map(float, payoffs))
    if not p or len(p) != len(x):
        raise ValueError("nonempty matching probability and payoff vectors required")
    if any(not math.isfinite(v) for v in p + x):
        raise ValueError("all probabilities and payoffs must be finite")
    if min(p) < 0.0 or abs(math.fsum(p) - 1.0) > 1e-12:
        raise ValueError("probabilities must be nonnegative and normalized")
    if not math.isfinite(eta) or eta <= 0.0:
        raise ValueError("eta must be positive and finite")
    total = math.fsum(p)
    return tuple(v / total for v in p), x


def entropic_value(probabilities, payoffs, eta):
    """Stable positive-risk certainty equivalent, including zero-mass atoms."""
    p, x = _validated_distribution(probabilities, payoffs, eta)
    anchor = min(value for mass, value in zip(p, x) if mass > 0.0)
    active = [(mass, -eta * (value - anchor))
              for mass, value in zip(p, x) if mass > 0.0]
    moment = math.fsum(mass * math.exp(arg) for mass, arg in active)
    # expm1/log1p preserve the risk-neutral limit; ordinary log handles large spread.
    log_moment = (math.log1p(math.fsum(mass * math.expm1(arg)
                                      for mass, arg in active))
                  if moment > 0.5 else math.log(moment))
    value = anchor - log_moment / eta
    if not math.isfinite(value):
        raise ArithmeticError("certainty equivalent is not finite")
    return value


@dataclass(frozen=True)
class TvBounds:
    nominal: float
    lower: float
    upper: float
    radius: float
    lower_law: tuple
    upper_law: tuple


def tv_entropic_bounds(probabilities, payoffs, eta, radius):
    """Exact real-arithmetic extrema over the declared finite-support TV ball.

    To minimize CE, move mass from highest payoff atoms to a lowest payoff atom.
    The opposite transfer maximizes CE. Sorting is independent of eta > 0.
    """
    p, x = _validated_distribution(probabilities, payoffs, eta)
    if not math.isfinite(radius) or not 0.0 <= radius <= 1.0:
        raise ValueError("TV radius must be in [0, 1]")
    laws = []
    for lower in (True, False):
        target = (min if lower else max)(range(len(x)), key=x.__getitem__)
        sources = sorted(range(len(x)), key=x.__getitem__, reverse=lower)
        q, remaining = list(p), radius
        for source in sources:
            if source == target:
                continue
            transfer = min(q[source], remaining)
            q[source] -= transfer
            q[target] += transfer
            remaining -= transfer
            if remaining <= 0.0:
                break
        laws.append(tuple(q))
    return TvBounds(entropic_value(p, x, eta),
                    entropic_value(laws[0], x, eta),
                    entropic_value(laws[1], x, eta), radius, laws[0], laws[1])


@dataclass(frozen=True)
class JointAtom:
    reward: float
    successor: str


@dataclass(frozen=True)
class FrozenJointSupport:
    """A declaration, not a data-derived proof of complete support or stationarity."""

    kernel_revision: str
    row_id: str
    atoms: tuple

    def __post_init__(self):
        if not self.kernel_revision or not self.row_id or not self.atoms:
            raise ValueError("kernel revision, row and nonempty support required")
        if not isinstance(self.atoms, tuple) or len(set(self.atoms)) != len(self.atoms):
            raise ValueError("support must be an immutable tuple of distinct atoms")
        if any(not isinstance(a, JointAtom) or not math.isfinite(a.reward)
               or not a.successor for a in self.atoms):
            raise ValueError("invalid joint support atom")

    def count(self, observations, *, kernel_revision):
        if kernel_revision != self.kernel_revision:
            raise ValueError("kernel changed: start a new declared epoch")
        indices = {atom: i for i, atom in enumerate(self.atoms)}
        counts = [0] * len(self.atoms)
        for atom in observations:
            if atom not in indices:
                raise ValueError("observation outside declared complete support")
            counts[indices[atom]] += 1
        return tuple(counts)

    def interval(self, counts, continuation, *, eta, row_count, alpha,
                 kernel_revision):
        if kernel_revision != self.kernel_revision:
            raise ValueError("kernel changed: old confidence set is inapplicable")
        if len(counts) != len(self.atoms) or any(
            isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in counts
        ):
            raise ValueError("one nonnegative integer count per declared atom required")
        n = sum(counts)
        if n == 0:
            raise ValueError("unobserved row has no empirical law; use a declared fallback")
        if any(a.successor not in continuation for a in self.atoms):
            raise ValueError("continuation must include every declared successor")
        payoffs = [a.reward + continuation[a.successor] for a in self.atoms]
        radius = anytime_tv_radius(n, len(self.atoms), row_count, alpha)
        return tv_entropic_bounds([v / n for v in counts], payoffs, eta, radius)
