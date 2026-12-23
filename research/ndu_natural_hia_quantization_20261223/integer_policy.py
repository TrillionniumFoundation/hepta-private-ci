"""Source-only exact count interface; no RNG, model, optimizer or HIA execution."""
from dataclasses import dataclass
from fractions import Fraction

F = Fraction
FLOOR = F(1, 16)
MAX_DENOMINATOR = (1 << 32) - 16
MAX_DECISIONS = 256


def require(condition, message):
    if not condition:
        raise ValueError(message)


def denominator(value):
    require(type(value) is int and 16 <= value <= MAX_DENOMINATOR
            and value % 16 == 0, "Exact positive multiple of 16 in the declared uint32 profile")
    return value


def probabilities(value):
    require(type(value) is tuple and len(value) == 5
            and all(type(v) is F and v >= FLOOR for v in value)
            and sum(value, F(0)) == 1, "Five exact normalized probabilities with floor 1/16")
    return value


@dataclass(frozen=True)
class IntegerLaw:
    total: int
    counts: tuple

    def __post_init__(self):
        denominator(self.total)
        require(type(self.counts) is tuple and len(self.counts) == 5
                and all(type(v) is int and self.total // 16 <= v <= 3 * self.total // 4
                        for v in self.counts)
                and sum(self.counts) == self.total, "Immutable five-action exact count law")

    def fractions(self):
        return tuple(F(v, self.total) for v in self.counts)

    def thresholds(self):
        result, value = [], 0
        for count in self.counts[:-1]:
            value += count
            result.append(value)
        return tuple(result)

    def choose_rank(self, rank):
        """Conditionally uniform rank is external; no RNG independence is certified here."""
        require(type(rank) is int and 0 <= rank < self.total, "Exact rank in [0,M)")
        for index, threshold in enumerate(self.thresholds()):
            if rank < threshold:
                return index
        return 4


def largest_remainder(probability, total):
    p, total = probabilities(probability), denominator(total)
    scaled = tuple(total * v for v in p)
    floors = tuple(v.numerator // v.denominator for v in scaled)
    residuals = tuple(v - b for v, b in zip(scaled, floors))
    k = total - sum(floors)
    require(0 <= k <= 4 and sum(residuals, F(0)) == k, "Exact residual mass")
    order = tuple(sorted(range(5), key=lambda i: (-residuals[i], i)))
    raised = frozenset(order[:k])
    result = IntegerLaw(total, tuple(b + int(i in raised) for i, b in enumerate(floors)))
    error = total_variation(p, result.fractions())
    require(error == (k - sum((residuals[i] for i in raised), F(0))) / total
            and error <= F(k * (5-k), 5 * total)
            and error <= largest_remainder_bound(total), "Exact stated rounding identity and TV bound")
    return result


def total_variation(left, right):
    probabilities(left)
    probabilities(right)
    return sum((abs(x-y) for x, y in zip(left, right)), F(0)) / 2


def largest_remainder_bound(total):
    return F(6, 5 * denominator(total))


def terminal_bound(delta, decisions, stop_floor=F(0)):
    """Uniform conditional-TV bound; caller must prove common fixed kernels and STOP semantics."""
    require(type(delta) is F and type(stop_floor) is F and 0 <= delta <= 1
            and 0 <= stop_floor <= 1 and delta + stop_floor <= 1,
            "Exact compatible per-state TV and common STOP lower bound")
    require(type(decisions) is int and 0 <= decisions <= MAX_DECISIONS,
            "Exact finite decision horizon in this bounded arithmetic profile")
    result = F(0)
    for _ in range(decisions):
        result = delta + (1-delta-stop_floor) * result
    return result


def moment_ratio_bound(tv, upper_over_lower):
    """Pre-log CE lemma only; no transcendental approximation or scientific threshold."""
    require(type(tv) is F and 0 <= tv <= 1
            and type(upper_over_lower) is F and upper_over_lower >= 1,
            "Exact TV and positive bounded-weight range ratio")
    return 1 + tv * (upper_over_lower-1)
