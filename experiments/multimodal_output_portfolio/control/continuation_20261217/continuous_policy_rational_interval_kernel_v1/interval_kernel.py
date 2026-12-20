"""Fixed-precision rational enclosures for the original three NDU profiles.

Import only initializes fixed constants. The caller must authenticate the
catalogue, final head words, shared features, and original kappa/delta/gamma
before using a result as a policy certificate. No Torch, NumPy, SciPy, libm
transcendental function, solver, or file I/O is used.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from math import factorial
import time

S128 = 1 << 128
Q80 = 1 << 80
MAX_BITS = 8192
TAIL_FACTORIAL = factorial(33)
EPS0 = F(132, S128) + F(3, TAIL_FACTORIAL)
RELATIVE_1 = 6 * EPS0 + F(4, S128)
RELATIVE_8 = 6**8 * EPS0 + F(4 * (6**8 - 1), 5 * S128)
PROFILES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
CAPS = {
    "head_evaluations": 3, "head_nodes": 216, "softmax_nodes": 216,
    "tanh_calls": 1080, "exp_menus": 3240, "taylor_terms": 103680,
    "squarings": 10800, "negative_reciprocals": 2160,
    "physical_contexts": 24, "physical_leaves": 1752,
    "quality_rows": 96, "guard_rows": 72,
    "recursive_contexts": 72, "profile_cohorts": 9,
    "local_aggregates": 576, "implicit_aggregates": 192,
    "inverse_endpoints": 384, "inverse_midpoints": 30720,
    "inverse_bracket_checks": 768,
}


class KernelRejected(ValueError):
    """A domain, algebra, or data invariant was not established."""


class KernelLimit(RuntimeError):
    """The fixed work or elapsed-resource allowance was exceeded."""


@dataclass(frozen=True, slots=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        if type(self.lo) is not F or type(self.hi) is not F:
            raise KernelRejected("interval endpoints must be exact Fractions")
        if self.lo > self.hi:
            raise KernelRejected("reversed interval")
        for endpoint in (self.lo, self.hi):
            if max(abs(endpoint.numerator).bit_length(),
                   endpoint.denominator.bit_length()) > MAX_BITS:
                raise KernelLimit("rational bit allowance")

    @property
    def width(self):
        return self.hi - self.lo


class Accounting:
    """Per-run ledger; the launcher must also bound whole-run admission.

    A fresh ledger never authorizes extending a run's CPU/wall allowance.
    The functional test contract has an additional whole-run resource guard.
    """
    def __init__(self):
        self.counts = {name: 0 for name in CAPS}
        self.checks = 0
        self.cpu_start = time.process_time()
        self.wall_start = time.monotonic()
        self.poll()
        self.check(TAIL_FACTORIAL > (1 << 120), "33! lower power")
        self.check(6**8 < (1 << 21), "eight-square multiplier")
        self.check(RELATIVE_8 < F(1, 1 << 97), "fixed R8")
        self.check(RELATIVE_1 < F(1, 1 << 115), "fixed R1")

    def poll(self):
        if time.process_time() - self.cpu_start > 25:
            raise KernelLimit("kernel CPU seconds")
        if time.monotonic() - self.wall_start > 40:
            raise KernelLimit("kernel wall seconds")

    def check(self, condition, label):
        self.checks += 1
        if not condition:
            raise KernelRejected(label)

    def tick(self, name, amount=1):
        self.check(type(amount) is int and amount > 0 and name in CAPS,
                   "known positive accounting increment")
        self.counts[name] += amount
        if self.counts[name] > CAPS[name]:
            raise KernelLimit("fixed count: " + name)

    def snapshot(self):
        return {
            "counts": dict(self.counts),
            "verification_checks": self.checks,
            "cpu_seconds": time.process_time() - self.cpu_start,
            "wall_seconds": time.monotonic() - self.wall_start,
        }


def exact(value):
    """Accept exact inputs only; bool and binary floats are rejected."""
    if type(value) is int:
        value = F(value)
    if type(value) is not F:
        raise KernelRejected("exact rational or integer required")
    if max(abs(value.numerator).bit_length(),
           value.denominator.bit_length()) > MAX_BITS:
        raise KernelLimit("rational bit allowance")
    return value


def point(value):
    value = exact(value)
    return Interval(value, value)


def require_interval(value, ledger, lower=None, upper=None):
    ledger.check(type(value) is Interval, "interval type")
    ledger.check(type(value.lo) is F and type(value.hi) is F and
                 value.lo <= value.hi, "ordered exact endpoints")
    exact(value.lo)
    exact(value.hi)
    if lower is not None:
        ledger.check(value.lo >= exact(lower), "interval lower domain")
    if upper is not None:
        ledger.check(value.hi <= exact(upper), "interval upper domain")
    return value


def ceil_ratio(numerator, denominator):
    if type(numerator) is not int or type(denominator) is not int or denominator <= 0:
        raise KernelRejected("integer ceiling domain")
    return -((-numerator) // denominator)


def outward128(value, ledger, lower=None, upper=None):
    value = require_interval(value, ledger)
    lo = F((value.lo.numerator * S128) // value.lo.denominator, S128)
    hi = F(ceil_ratio(value.hi.numerator * S128, value.hi.denominator), S128)
    if lower is not None:
        lo = max(lo, exact(lower))
    if upper is not None:
        hi = min(hi, exact(upper))
    ledger.check(lo <= hi, "nonempty outward support intersection")
    return Interval(lo, hi)


def positive_exp(value, mode, ledger):
    """A point exp enclosure: tanh uses 8 squares, softmax uses 1."""
    ledger.poll()
    value = exact(value)
    ledger.check(mode in ("tanh", "softmax"), "fixed exponent mode")
    limit, rounds = (F(176), 8) if mode == "tanh" else (F(3, 2), 1)
    ledger.check(0 <= value <= limit, "positive exponent domain")
    ledger.tick("exp_menus")
    reduced = value / (1 << rounds)
    ledger.check(0 <= reduced <= 1, "reduced exponent domain")
    ly = (reduced.numerator * S128) // reduced.denominator
    uy = ceil_ratio(reduced.numerator * S128, reduced.denominator)
    lower_term = upper_term = lower = upper = S128
    for k in range(1, 33):
        lower_term = (lower_term * ly) // (S128 * k)
        upper_term = ceil_ratio(upper_term * uy, S128 * k)
        lower += lower_term
        upper += upper_term
        ledger.tick("taylor_terms")
    upper += ceil_ratio(3 * S128, TAIL_FACTORIAL)
    for unused in range(rounds):
        lower = (lower * lower) // S128
        upper = ceil_ratio(upper * upper, S128)
        ledger.tick("squarings")
    ledger.check(S128 <= lower <= upper, "positive exponent ordered")
    relative = RELATIVE_8 if rounds == 8 else RELATIVE_1
    ledger.check(F(upper - lower, lower) <= relative,
                 "computed exponent relative enclosure allowance")
    return Interval(F(lower, S128), F(upper, S128))


def signed_softmax_exp(value, ledger):
    ledger.poll()
    value = exact(value)
    ledger.check(abs(value) <= F(3, 2), "softmax exponent point domain")
    result = positive_exp(abs(value), "softmax", ledger)
    if value < 0:
        ledger.check(result.hi < 8, "reciprocal unrounded lower exceeds 1/8")
        result = outward128(Interval(1 / result.hi, 1 / result.lo), ledger)
        ledger.tick("negative_reciprocals")
    ledger.check(result.lo > 0, "positive signed exponent lower")
    ledger.check(result.width / result.lo < F(1, 1 << 112),
                 "signed exponent relative width")
    return result


def tanh_point(value, ledger):
    ledger.poll()
    value = exact(value)
    ledger.check(abs(value) <= 88, "preactivation bound")
    ledger.tick("tanh_calls")
    exponent = positive_exp(2 * abs(value), "tanh", ledger)
    result = outward128(Interval(
        (exponent.lo - 1) / (exponent.lo + 1),
        (exponent.hi - 1) / (exponent.hi + 1)), ledger, 0, 1)
    if value < 0:
        result = Interval(-result.hi, -result.lo)
    ledger.check(result.width < F(1, 1 << 96), "tanh width")
    return result


@dataclass(frozen=True, slots=True)
class SoftmaxBounds:
    exponentials: tuple[Interval, ...]
    latent: tuple[Interval, ...]
    action: tuple[Interval, ...]


def softmax5(logits, ledger):
    """Five narrow logits, with the original action floor (1+11p)/16."""
    ledger.poll()
    ledger.check(len(logits) == 5, "five original action logits")
    for value in logits:
        require_interval(value, ledger, F(-3, 2), F(3, 2))
        ledger.check(value.width < F(1, 1 << 95), "logit width")
    ledger.tick("softmax_nodes")
    exponents = []
    for value in logits:
        low = signed_softmax_exp(value.lo, ledger)
        high = signed_softmax_exp(value.hi, ledger)
        enclosure = Interval(low.lo, high.hi)
        ledger.check(enclosure.lo > 0 and
                     enclosure.hi <= (1 + F(1, 1 << 90)) * enclosure.lo,
                     "complete exponential relative width")
        exponents.append(enclosure)
    latent, action = [], []
    for i, value in enumerate(exponents):
        other_upper = sum((exponents[j].hi for j in range(5) if j != i), F(0))
        other_lower = sum((exponents[j].lo for j in range(5) if j != i), F(0))
        p = Interval(value.lo / (value.lo + other_upper),
                     value.hi / (value.hi + other_lower))
        q = outward128(Interval((1 + 11 * p.lo) / 16,
                                (1 + 11 * p.hi) / 16), ledger, 0, 1)
        ledger.check(q.lo > 0 and q.width < F(1, 1 << 88),
                     "floored action enclosure width")
        latent.append(p)
        action.append(q)
    ledger.check(sum(p.lo for p in latent) <= 1 <= sum(p.hi for p in latent),
                 "latent normalization enclosed")
    ledger.check(sum(q.lo for q in action) <= 1 <= sum(q.hi for q in action),
                 "action normalization enclosed")
    return SoftmaxBounds(tuple(exponents), tuple(latent), tuple(action))


@dataclass(frozen=True, slots=True)
class NodeBounds:
    tanh: tuple[Interval, ...]
    logits: tuple[Interval, ...]
    softmax: SoftmaxBounds


def node_bounds(preactivations, ledger):
    ledger.poll()
    ledger.check(len(preactivations) == 5, "five preactivations")
    values = tuple(exact(value) for value in preactivations)
    ledger.check(all(abs(value) <= 88 for value in values), "all preactivation domains")
    ledger.tick("head_nodes")
    transformed = tuple(tanh_point(value, ledger) for value in values)
    logits = tuple(outward128(Interval(F(3, 2) * value.lo,
                                       F(3, 2) * value.hi),
                              ledger, F(-3, 2), F(3, 2)) for value in transformed)
    return NodeBounds(transformed, logits, softmax5(logits, ledger))


def physical_law(action_rows, ledger):
    """Original 9-node/73-leaf law, including the two original chance factors.

    Each row must enclose its actual normalized node law. Merely passing
    coordinate intervals to this function is not a shared-head certificate.
    """
    ledger.poll()
    ledger.check(len(action_rows) == 9, "nine physical nodes")
    for row in action_rows:
        ledger.check(len(row) == 5, "five physical node actions")
        for value in row:
            require_interval(value, ledger, 0, 1)
            ledger.check(value.lo > 0 and value.width < F(1, 1 << 88),
                         "physical action interval domain")
        ledger.check(sum(v.lo for v in row) <= 1 <= sum(v.hi for v in row),
                     "physical node normalization enclosure")
    ledger.tick("physical_contexts")
    leaves = [outward128(action_rows[0][4], ledger, 0, 1)]
    for i in range(1, 73):
        node, slot = 1 + (i - 1) // 9, (i - 1) % 9
        parent = (node - 1) // 2
        action = 4 if slot == 0 else (slot - 1) // 2
        chance = F(1, 2) if slot == 0 else F(1, 4)
        root, child = action_rows[0][parent], action_rows[node][action]
        leaves.append(outward128(Interval(chance * root.lo * child.lo,
                                          chance * root.hi * child.hi),
                                 ledger, 0, 1))
    for value in leaves:
        ledger.tick("physical_leaves")
        ledger.check(value.lo > 0 and value.width < F(1, 1 << 87),
                     "physical leaf width")
    ledger.check(sum(v.lo for v in leaves) <= 1 <= sum(v.hi for v in leaves),
                 "complete physical normalization enclosure")
    return tuple(leaves)


def sign_status(value):
    if type(value) is not Interval:
        raise KernelRejected("quality interval required")
    if value.lo >= 0:
        return "pass"
    if value.hi < 0:
        return "fail"
    return "unresolved"


@dataclass(frozen=True, slots=True)
class QualityBounds:
    raw: tuple[Interval, ...]
    guards: tuple[Interval, ...]
    raw_status: tuple[str, ...]
    guard_status: tuple[str, ...]


def quality_bounds(leaves, quality, kappa, delta, gamma, ledger):
    """All four original rows plus the three nonconstant guard rows.

    Authentication of kappa/delta/gamma belongs to the outer fixed-input
    admission. This generic kernel never chooses or changes these quantities.
    """
    ledger.poll()
    ledger.check(len(leaves) == len(quality) == 73 and len(kappa) == 4,
                 "complete original quality shapes")
    for value in leaves:
        require_interval(value, ledger, 0, 1)
    for row in quality:
        ledger.check(len(row) == 4, "four modality qualities")
        ledger.check(all(0 <= exact(v) <= 1 for v in row), "quality support")
    floors = tuple(exact(v) for v in kappa)
    delta, gamma = exact(delta), exact(gamma)
    ledger.check(delta >= 0 and gamma >= 0, "nonnegative original guards")
    raw, guards = [], []
    for modality in range(4):
        lower = upper = F(0)
        for mass, row in zip(leaves, quality):
            coefficient = exact(row[modality]) - floors[modality]
            lower += coefficient * (mass.lo if coefficient >= 0 else mass.hi)
            upper += coefficient * (mass.hi if coefficient >= 0 else mass.lo)
        margin = Interval(lower, upper)
        ledger.tick("quality_rows")
        raw.append(margin)
        support_lo = min(exact(row[modality]) for row in quality)
        support_hi = max(exact(row[modality]) for row in quality)
        span = support_hi - support_lo
        if modality == 0:
            ledger.check(span == 0 and support_lo == floors[0] and
                         margin.lo == margin.hi == 0,
                         "exact original constant text identity")
        else:
            ledger.check(span > 0, "three nonconstant original supports")
            guard = Interval((margin.lo - delta) / span - gamma,
                             (margin.hi - delta) / span - gamma)
            guards.append(guard)
            ledger.tick("guard_rows")
    return QualityBounds(tuple(raw), tuple(guards),
                         tuple(sign_status(v) for v in raw),
                         tuple(sign_status(v) for v in guards))


def cubic(value):
    value = exact(value)
    return F(9, 8) * value + F(1, 64) * value**3


def inverse_point80(rhs, ledger):
    """Exactly 80 midpoint comparisons, including rhs=0 and exact grid roots."""
    ledger.poll()
    rhs = exact(rhs)
    ledger.check(0 <= rhs <= 1, "implicit inverse rhs domain")
    ledger.tick("inverse_endpoints")
    lower, upper = 0, Q80
    multiplier = 72 * Q80 * Q80
    target = rhs.numerator * 64 * Q80**3
    denominator = rhs.denominator
    for unused in range(80):
        middle = (lower + upper) // 2
        observed = middle * (multiplier + middle * middle) * denominator
        ledger.tick("inverse_midpoints")
        if observed <= target:
            lower = middle
        else:
            upper = middle
    ledger.check(upper - lower == 1, "fixed80 final adjacent grid")
    left = lower * (multiplier + lower * lower) * denominator
    right = upper * (multiplier + upper * upper) * denominator
    ledger.tick("inverse_bracket_checks", 2)
    ledger.check(left <= target, "inverse lower cubic bracket")
    ledger.check(right > target, "inverse upper cubic bracket")
    return Interval(F(lower, Q80), F(upper, Q80))


@dataclass(frozen=True, slots=True)
class AggregateBounds:
    profile: str
    total: Interval
    mean: Interval
    second_moment: Interval
    variance: Interval
    rhs: Interval
    value: Interval


def aggregate_bounds(values, weights, profile, ledger, *, total_is_one=False):
    """The original local R with uncertain positive weights and child values.

    total_is_one is a caller-proved identity, not a renormalization of endpoint
    vectors. Original public-group calls use division by their uncertain W;
    the original root uses its exact total-mass identity.
    """
    ledger.poll()
    ledger.check(profile in PROFILES, "one original profile")
    ledger.check(type(total_is_one) is bool, "normalization identity flag")
    ledger.check(1 <= len(values) == len(weights) <= 18, "local interval shape")
    for value in values:
        require_interval(value, ledger, 0, 1)
    for weight in weights:
        require_interval(weight, ledger, 0, 1)
    total = Interval(sum((w.lo for w in weights), F(0)),
                     sum((w.hi for w in weights), F(0)))
    ledger.check(total.lo > 0, "strict positive conditional denominator")
    if total_is_one:
        ledger.check(total.lo <= 1 <= total.hi, "normalized weight identity enclosed")
    ledger.tick("local_aggregates")
    first = Interval(sum((w.lo * x.lo for w, x in zip(weights, values)), F(0)),
                     sum((w.hi * x.hi for w, x in zip(weights, values)), F(0)))
    second = Interval(sum((w.lo * x.lo**2 for w, x in zip(weights, values)), F(0)),
                      sum((w.hi * x.hi**2 for w, x in zip(weights, values)), F(0)))
    if not total_is_one:
        first = Interval(first.lo / total.hi, first.hi / total.lo)
        second = Interval(second.lo / total.hi, second.hi / total.lo)
    support_lo = min(v.lo for v in values)
    support_hi = max(v.hi for v in values)
    mean = outward128(first, ledger, support_lo, support_hi)
    second_moment = outward128(second, ledger, support_lo**2, support_hi**2)
    variance = Interval(
        max(F(0), second_moment.lo - mean.hi**2),
        min((support_hi - support_lo)**2 / 4,
            second_moment.hi - mean.lo**2))
    alpha = F(0) if profile == PROFILES[0] else F(1, 4)
    rhs = Interval(max(F(0), mean.lo - alpha * variance.hi),
                   min(F(1), mean.hi - alpha * variance.lo))
    if profile == PROFILES[2]:
        ledger.tick("implicit_aggregates")
        low = inverse_point80(rhs.lo, ledger)
        high = inverse_point80(rhs.hi, ledger)
        result = Interval(low.lo, high.hi)
    else:
        result = rhs
    require_interval(result, ledger, 0, 1)
    return AggregateBounds(profile, total, mean, second_moment, variance, rhs, result)


@dataclass(frozen=True, slots=True)
class RecursiveBounds:
    profile: str
    inner: tuple[AggregateBounds, ...]
    root: AggregateBounds


def recursive_context(leaves, payoff, groups, profile, ledger):
    ledger.poll()
    ledger.check(len(leaves) == len(payoff) == 73 and len(groups) == 7,
                 "original complete recursive context")
    ledger.check(sorted(len(group) for group in groups) == [9] * 6 + [18],
                 "original public group cardinalities")
    flat = [index for group in groups for index in group]
    ledger.check(all(type(index) is int for index in flat) and
                 sorted(flat) == list(range(1, 73)),
                 "original nonSTOP public partition")
    for mass in leaves:
        require_interval(mass, ledger, 0, 1)
        ledger.check(mass.lo > 0 and mass.width < F(1, 1 << 87),
                     "narrow physical leaf law")
    ledger.check(sum(v.lo for v in leaves) <= 1 <= sum(v.hi for v in leaves),
                 "recursive true total one enclosed")
    phi = tuple(exact(value) for value in payoff)
    ledger.check(all(0 <= value <= 1 for value in phi), "original payoff support")
    ledger.tick("recursive_contexts")
    inner = []
    for group in groups:
        values = tuple(point(phi[index]) for index in group)
        weights = tuple(leaves[index] for index in group)
        result = aggregate_bounds(values, weights, profile, ledger)
        ledger.check(result.total.lo > F(1, 64), "fixed group denominator lower")
        ledger.check(result.value.width < F(1, 1 << 72), "inner interval width")
        inner.append(result)
    root_values = (point(phi[0]),) + tuple(result.value for result in inner)
    root_weights = (leaves[0],) + tuple(result.total for result in inner)
    root = aggregate_bounds(root_values, root_weights, profile, ledger,
                            total_is_one=True)
    ledger.check(root.value.width < F(1, 1 << 68), "root interval width")
    return RecursiveBounds(profile, tuple(inner), root)


@dataclass(frozen=True, slots=True)
class HeadBounds:
    nodes: tuple[tuple[NodeBounds, ...], ...]
    leaves: tuple[tuple[Interval, ...], ...]
    quality: tuple[QualityBounds, ...]
    recursive: dict[str, tuple[RecursiveBounds, ...]]
    global_values: dict[str, Interval]


def head_bounds(preactivations, payoff, groups, quality, kappa, delta, gamma, ledger):
    """Enclose one supplied 8x9x5 real preactivation array and all fixed outputs.

    Shared115/F32 provenance is deliberately outside this numerical kernel:
    only a separate admission can prove that all supplied preactivations come
    from one final head and the unchanged original 72 saved feature rows.
    """
    ledger.poll()
    ledger.check(all(len(value) == 8 for value in
                     (preactivations, payoff, groups, quality, kappa)),
                 "all eight original contexts")
    ledger.check(all(len(context) == 9 for context in preactivations),
                 "all72 original preactivation nodes")
    ledger.tick("head_evaluations")
    nodes = tuple(tuple(node_bounds(values, ledger) for values in context)
                  for context in preactivations)
    leaves = tuple(physical_law(tuple(n.softmax.action for n in context), ledger)
                   for context in nodes)
    quality_records = tuple(quality_bounds(leaves[c], quality[c], kappa[c],
                                           delta, gamma, ledger) for c in range(8))
    recursive, global_values = {}, {}
    for profile in PROFILES:
        ledger.tick("profile_cohorts")
        records = tuple(recursive_context(leaves[c], payoff[c], groups[c],
                                          profile, ledger) for c in range(8))
        interval = Interval(sum((r.root.value.lo for r in records), F(0)) / 8,
                            sum((r.root.value.hi for r in records), F(0)) / 8)
        ledger.check(interval.width < F(1, 1 << 68), "global profile interval width")
        recursive[profile] = records
        global_values[profile] = interval
    return HeadBounds(nodes, leaves, quality_records, recursive, global_values)
