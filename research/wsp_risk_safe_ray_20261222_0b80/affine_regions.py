"""Exact one-dimensional safe-argmax regions; no model or solver imports."""
from dataclasses import dataclass
from fractions import Fraction as F
import math


def rational(value):
    if type(value) is int:
        value = F(value)
    if not isinstance(value, F) or max(value.numerator.bit_length(), value.denominator.bit_length()) > 8192:
        raise ValueError("bounded exact rational required")
    return value


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F
    left: bool = True
    right: bool = True

    def __post_init__(self):
        object.__setattr__(self, "lo", rational(self.lo))
        object.__setattr__(self, "hi", rational(self.hi))
        if type(self.left) is not bool or type(self.right) is not bool or not 0 <= self.lo <= self.hi <= 1:
            raise ValueError("interval outside [0,1]")
        if self.lo == self.hi and not (self.left and self.right):
            raise ValueError("empty singleton must be omitted")

    def contains(self, x):
        x = rational(x)
        return (x > self.lo or x == self.lo and self.left) and (x < self.hi or x == self.hi and self.right)


UNIT = Interval(F(0), F(1))


def intersection(a, b):
    lo, hi = max(a.lo, b.lo), min(a.hi, b.hi)
    left = (lo != a.lo or a.left) and (lo != b.lo or b.left)
    right = (hi != a.hi or a.right) and (hi != b.hi or b.right)
    if lo > hi or lo == hi and not (left and right):
        return None
    return Interval(lo, hi, left, right)


def normalize(parts, cap=4096):
    if len(parts) > cap:
        raise ValueError("interval component budget")
    result = []
    for item in sorted(parts, key=lambda x: (x.lo, not x.left, x.hi, not x.right)):
        if not isinstance(item, Interval):
            raise ValueError("Interval required")
        if not result:
            result.append(item)
            continue
        old = result[-1]
        if item.lo < old.hi or item.lo == old.hi and (old.right or item.left):
            lo = old.lo
            left = old.left or (item.lo == old.lo and item.left)
            hi = max(old.hi, item.hi)
            right = (old.hi == hi and old.right) or (item.hi == hi and item.right)
            result[-1] = Interval(lo, hi, left, right)
        else:
            result.append(item)
    return result


def intersect_unions(left, right, cap=4096):
    left, right = normalize(left, cap), normalize(right, cap)
    result, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        part = intersection(left[i], right[j])
        if part is not None:
            result.append(part)
            if len(result) > cap:
                raise ValueError("intersection component budget")
        if left[i].hi <= right[j].hi:
            i += 1
        else:
            j += 1
    return normalize(result, cap)


def halfspace(intercept, slope, strict=False):
    """Subset of UNIT on which intercept + slope * alpha >= 0 (or > 0)."""
    intercept, slope = rational(intercept), rational(slope)
    if type(strict) is not bool:
        raise ValueError("strict must be bool")
    if not slope:
        return UNIT if intercept > 0 or intercept == 0 and not strict else None
    root = rational(-intercept / slope)
    if slope > 0:
        if root < 0:
            return UNIT
        if root > 1 or root == 1 and strict:
            return None
        return Interval(root, F(1), not strict, True)
    if root > 1:
        return UNIT
    if root < 0 or root == 0 and strict:
        return None
    return Interval(F(0), root, True, not strict)


def safe_regions(lower, upper, safe, cap=4096):
    """Exact robust first-index argmax safety for independent affine score boxes.

    Dict keys are actual legal action indices. Values are (intercept, slope).
    Correlated floating-point producers may have a smaller uncertainty set.
    """
    if not lower or set(lower) != set(upper) or len(lower) > 64:
        raise ValueError("matching nonempty bounded legal action dictionaries")
    if any(type(a) is not int or a < 0 for a in lower):
        raise ValueError("nonnegative integer action indices")
    safe = frozenset(safe)
    if any(type(a) is not int or a < 0 for a in safe):
        raise ValueError("nonnegative integer safe indices")
    if not safe.issubset(lower):
        raise ValueError("safe action must be legal")
    low, high = {}, {}
    for a in lower:
        if len(lower[a]) != 2 or len(upper[a]) != 2:
            raise ValueError("two affine coefficients required")
        low[a], high[a] = tuple(map(rational, lower[a])), tuple(map(rational, upper[a]))
        difference = tuple(high[a][i] - low[a][i] for i in (0, 1))
        if difference[0] < 0 or sum(difference) < 0:
            raise ValueError("score lower/upper order on [0,1]")
    unsafe = sorted(set(low) - safe)
    if not unsafe:
        return [UNIT]
    parts = []
    for a in sorted(safe):
        region = UNIT
        for u in unsafe:
            condition = halfspace(low[a][0] - high[u][0], low[a][1] - high[u][1], strict=u < a)
            region = intersection(region, condition) if condition is not None else None
            if region is None:
                break
        if region is not None:
            parts.append(region)
    return normalize(parts, cap)


def largest_binary64(parts):
    """Greatest finite IEEE binary64 member; None if no representable member."""
    for part in reversed(normalize(parts)):
        value = float(part.hi)
        exact = F(value)
        if exact > part.hi or exact == part.hi and not part.right:
            value = math.nextafter(value, -math.inf)
            exact = F(value)
        if part.contains(exact):
            return value
    return None


def encode(parts):
    return [{"lo": str(x.lo), "hi": str(x.hi), "left_closed": x.left, "right_closed": x.right}
            for x in normalize(parts)]
