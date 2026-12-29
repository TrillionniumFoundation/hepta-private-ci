"""Exact integer interval proof; no model, derivative or native execution."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

Q = 1 << 40
LIMIT = (1 << 63) - 1
ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "primitives.py": "f3edcf7e5f1f3db1c49e087c560341cf2a387dde4c9d0c4106986ef60a9feae4",
    "reference.py": "b1b2706ea6523f7d0db6eb33173f24e11763cba0a389061ce6cc860a983d8d5b",
}
OBSERVATIONS = {"largest_absolute_interval_operand": 0, "qmul_interval_calls": 0}


def trunc(n: int, d: int) -> int:
    assert d != 0
    return (abs(n) // abs(d)) * (-1 if (n < 0) != (d < 0) else 1)


@dataclass(frozen=True)
class I:
    lo: int
    hi: int

    def __post_init__(self):
        assert type(self.lo) is int and type(self.hi) is int
        assert -LIMIT <= self.lo <= self.hi <= LIMIT
        OBSERVATIONS["largest_absolute_interval_operand"] = max(
            OBSERVATIONS["largest_absolute_interval_operand"], abs(self.lo), abs(self.hi))

    def add(self, other: I) -> I:
        return I(self.lo + other.lo, self.hi + other.hi)

    def neg(self) -> I:
        return I(-self.hi, -self.lo)

    def idiv(self, positive: int) -> I:
        assert positive > 0
        return I(trunc(self.lo, positive), trunc(self.hi, positive))

    def clip(self) -> I:
        return I(max(0, min(Q, self.lo)), max(0, min(Q, self.hi)))

    def qm(self, other: I) -> I:
        # Product extrema occur at box corners. Signed truncation is monotone.
        OBSERVATIONS["qmul_interval_calls"] += 1
        assert max(abs(self.lo), abs(self.hi), abs(other.lo), abs(other.hi)) <= 16 * Q
        corners = [trunc(x * y, Q) for x in (self.lo, self.hi)
                   for y in (other.lo, other.hi)]
        return I(min(corners), max(corners))

    def pair(self) -> list[int]:
        return [self.lo, self.hi]


def c(value: Fraction | int) -> I:
    raw = round(Fraction(value) * Q)
    return I(raw, raw)


def expneg(x: I) -> I:
    assert x.lo >= 0
    r = x.idiv(64).neg()
    z = c(Fraction(1, math.factorial(16)))
    for k in range(15, -1, -1):
        z = c(Fraction(1, math.factorial(k))).add(r.qm(z))
    z = z.clip()
    for _ in range(6):
        z = z.qm(z)
    return z.clip()


def phi(x: I) -> I:
    r = x.neg()
    z = c(Fraction(1, math.factorial(17)))
    for k in range(15, -1, -1):
        z = c(Fraction(1, math.factorial(k + 1))).add(r.qm(z))
    return z


def main() -> None:
    source = {}
    for name, expected in EXPECTED.items():
        raw = (ROOT / "source" / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        source[name] = {"sha256": expected, "bytes": len(raw)}
    low, high = c(Fraction(1, 20)).lo, Q
    assert c(Fraction(1, 20)).lo + c(Fraction(19, 20)).lo == Q
    hit = I(0, Q)
    lam = c(Fraction(1, 2)).add(hit)
    cells = 128
    edges = [low + (high - low + 1) * i // cells for i in range(cells + 1)]
    assert edges[0] == low and edges[-1] == high + 1
    rows = []
    previous = low - 1
    for index, (left, right) in enumerate(zip(edges, edges[1:])):
        dt = I(left, right - 1)
        assert dt.lo == previous + 1
        previous = dt.hi
        db = expneg(c(Fraction(3, 4)).qm(dt))
        da = expneg(lam.qm(dt))
        ph = phi(lam.add(c(Fraction(-3, 4))).qm(dt))
        integral = dt.qm(db).qm(ph)
        g = c(Fraction(3, 16)).qm(hit).qm(integral)
        assert db.lo >= 0 and da.lo >= 0 and ph.lo >= 0 and g.lo >= 0
        row_sum = db.add(g)
        upper = max(row_sum.hi, da.hi)
        assert upper * 50 <= 49 * Q, (index, upper, Q)
        rows.append({"cell": index, "dt_inclusive_raw": dt.pair(),
                     "hit_inclusive_raw": hit.pair(), "db": db.pair(),
                     "da": da.pair(), "phi": ph.pair(), "g": g.pair(),
                     "row_sum_db_g": row_sum.pair(), "max_row_sum_raw": upper})
    assert previous == high
    # Emitted qmul uses 20-bit limbs, not overflowing x*y. These conservative
    # bounds cover each multiplication and ordered sum for |x|,|y| <=16Q.
    limb = 1 << 20
    cross = 2 * (limb - 1) ** 2
    rem = (limb - 1) * limb + (limb - 1) ** 2
    whole_y, rx_whole = 256 * Q, (Q - 1) * 16
    frac = (limb - 1) ** 2 + cross // limb + rem // Q
    total = whole_y + rx_whole + frac
    assert max(cross, rem, whole_y, rx_whole, frac, total) < LIMIT
    result = {
        "schema": "hepta.q40.shared-drive-state-bound.v1",
        "status": "proved-by-exact-integer-interval-cover",
        "source": source,
        "source_binding_sha256": hashlib.sha256((ROOT / "SOURCE_BINDING.json").read_bytes()).hexdigest(),
        "proof_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "Q": Q, "state_inclusive_raw": [0, Q],
        "dt_inclusive_raw": [low, high], "hit_inclusive_raw": [0, Q],
        "partition_count": cells,
        "max_row_sum_upper_raw": max(row["max_row_sum_raw"] for row in rows),
        "row_sum_rational_bound": {"numerator": 49, "denominator": 50},
        "per_event_additive_raw_bound": 2,
        "asymptotic_raw_difference_upper_bound": 100,
        "asymptotic_normalized_bound": {"numerator": 100, "denominator": Q},
        "qmul_limb_intermediate_bounds": {
            "cross": cross, "remainder_numerator": rem,
            "whole_y": whole_y, "rx_whole": rx_whole,
            "fraction": frac, "ordered_sum": total},
        "observations": OBSERVATIONS, "coefficient_boxes": rows,
        "new_model_trajectory_evaluations": 0, "new_native_calls": 0,
        "new_training_samples": 0, "covers_different_control_inputs": False,
        "covers_full_cascade": False, "compiler_machine_code_refinement_proved": False,
    }
    target = ROOT / "Q40_SHARED_DRIVE_BOUND_RESULT.json"
    assert not target.exists(), "Preserve the old result; use a new explicit attempt."
    target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in (
        "status", "partition_count", "max_row_sum_upper_raw", "row_sum_rational_bound",
        "asymptotic_raw_difference_upper_bound", "new_native_calls")}, sort_keys=True))


if __name__ == "__main__":
    main()
