"""Fixed-count batch allocation preserving each row's late-observation law.

Given pre-observation probabilities summing to k, split [0,k) into consecutive
intervals of these lengths. A uniform grid of k points with one random offset
hits exactly k distinct rows (half-open endpoints). Thus every row's selection
probability equals its length. This couples the rows, not independent repeats:
sample a fresh column and offset per independent batch replicate. Marginal
objectives survive, while joint objectives across rows need their own analysis.
This is a count budget for equal-price probes, not a variable-latency bound.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite


@dataclass(frozen=True)
class BatchQuota:
    cumulative: tuple[int, ...]
    scale: int
    l1_correction: Fraction

    def at(self, offset):
        if type(offset) is not int or not 0 <= offset < self.scale:
            raise ValueError("expected an integer offset in [0, scale)")
        marks = [(v + offset) // self.scale for v in self.cumulative]
        return tuple(b - a for a, b in zip(marks, marks[1:]))

    def sample(self, rng):
        """rng.getrandbits must supply fresh uniform bits for the batch."""
        return self.at(rng.getrandbits(self.scale.bit_length() - 1))

    def verify(self):
        """Check the complete discrete law via constant-mask intervals."""
        cuts = sorted({(-v) % self.scale for v in self.cumulative} | {self.scale})
        numerators = [0] * (len(self.cumulative) - 1)
        for lo, hi in zip(cuts, cuts[1:]):
            mask = self.at(lo)
            assert mask == self.at(hi - 1)
            assert set(mask) <= {0, 1}
            assert sum(mask) * self.scale == self.cumulative[-1]
            for i, bit in enumerate(mask):
                numerators[i] += bit * (hi - lo)
        assert numerators == [b - a for a, b in zip(self.cumulative, self.cumulative[1:])]
        return len(cuts) - 1


def compile_quota(probabilities, count):
    """Compile binary64 marginals to exact dyadic thresholds.

    Keep exact 0/1 rows fixed. A tiny mass mismatch is repaired on interior
    rows only, monotonically. Total L1 change equals the original mass error,
    the smallest possible for any correction to an exact count.
    """
    p = list(map(float, probabilities))
    if type(count) is not int or not p or not 0 <= count <= len(p):
        raise ValueError("invalid batch size or count")
    if any(not isfinite(x) or x < 0 or x > 1 for x in p):
        raise ValueError("invalid probability")
    ratios = [x.as_integer_ratio() for x in p]
    scale = max(d for _, d in ratios)
    units = [n * (scale // d) for n, d in ratios]
    missing = count * scale - sum(units)
    delta = Fraction(abs(missing), scale)
    if delta > Fraction(1, 10**9):
        raise ValueError("batch probability mass does not match quota")
    cuts = [0]
    for n in units:
        if 0 < n < scale:
            change = max(-n, min(missing, scale - n))
            n += change
            missing -= change
        cuts.append(cuts[-1] + n)
    if missing:
        raise ValueError("insufficient interior mass")
    return BatchQuota(tuple(cuts), scale, delta)


if __name__ == "__main__":
    import itertools
    import random

    if not __debug__:
        raise RuntimeError("Assertions must be enabled.")
    batches = 0
    for a, b, c in itertools.product(range(9), repeat=3):
        d = 16 - a - b - c
        if 0 <= d <= 8:
            plan = compile_quota((v / 8 for v in [a, b, c, d]), 2)
            plan.verify()
            batches += 1
    for row, k in [([0, 1, 5e-324, 1 - 2**-53], 2), ([0.1, 0.2, 0.7], 1),
                   ([0] * 128, 0), ([1] * 128, 128)]:
        plan = compile_quota(row, k)
        plan.verify()
        assert sum(plan.sample(random.Random(117))) == k
    for row in ([0.5, 0.51], [float("nan"), 0.5], [-0.1, 1.1]):
        try:
            compile_quota(row, 1)
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")
    print("exact quota checks", batches, "four-row laws, 4 boundary laws, 3 invalid inputs")
