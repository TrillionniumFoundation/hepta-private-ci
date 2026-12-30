"""Independent sanity checks; these samples are not the interval theorem."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path

import mpmath as mp

from interval_boundary_certificate import Interval, SCALE, cdf_interval, exponential, pi_interval

HERE = Path(__file__).resolve().parent


def enclosure(box, exact):
    return Q(box.lo, SCALE) <= exact <= Q(box.hi, SCALE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pairs = [(Q(-3), Q(-1)), (Q(-1, 7), Q(2, 9)), (Q(0), Q(0)),
             (Q(1, 7), Q(2)), (-Q(1, 10**40), Q(1, 10**40)), (Q(2), Q(3))]
    boxes = [Interval(Interval.point(a).lo, Interval.point(b).hi) for a, b in pairs]
    operations = 0
    for a in boxes:
        for b in boxes:
            aa, bb = [Q(a.lo, SCALE), Q(a.hi, SCALE)], [Q(b.lo, SCALE), Q(b.hi, SCALE)]
            for box, exact in [(a+b, [u+v for u in aa for v in bb]),
                               (a-b, [u-v for u in aa for v in bb]),
                               (a*b, [u*v for u in aa for v in bb])]:
                assert all(enclosure(box, value) for value in exact)
                operations += 1
            if not b.lo <= 0 <= b.hi:
                assert all(enclosure(a/b, u/v) for u in aa for v in bb)
                operations += 1
    for box in boxes:
        if box.lo >= 0:
            root = box.sqrt()
            assert Q(root.lo, SCALE)**2 <= Q(box.lo, SCALE)
            assert Q(root.hi, SCALE)**2 >= Q(box.hi, SCALE)
    try:
        boxes[1].reciprocal()
        raise AssertionError("zero-containing denominator was admitted")
    except ArithmeticError:
        pass
    mp.mp.dps = 80
    def mp_inside(box, value):
        return mp.mpf(box.lo)/SCALE <= value <= mp.mpf(box.hi)/SCALE
    assert mp_inside(pi_interval(), mp.pi)
    transcendental_cases = 0
    for numerator in range(-16, 17):
        q = Q(numerator, 8)
        x = mp.mpf(q.numerator)/q.denominator
        assert mp_inside(exponential(Interval.point(q)), mp.exp(x))
        transcendental_cases += 1
        if abs(q) <= 1:
            assert mp_inside(cdf_interval(Interval.point(q)), mp.erfc(-x/mp.sqrt(2))/2)
            transcendental_cases += 1
    certificate = json.loads((HERE/"interval_boundary_v1.json").read_text())
    numerical = json.loads((HERE/"adaptive_boundary_reference_v1.json").read_text())
    for row in numerical["boundary_reference"]:
        x = Q.from_float(row["liquidity"])
        cell = next(v for v in certificate["cells"] if Q(v["left_exact"]) <= x <= Q(v["right_exact"]))
        for name, target in (("boundary", "reference_boundary"), ("boundary_derivative", "reference_derivative")):
            box = cell[name]
            assert Q(int(box["lower_integer"]), SCALE) <= Q(row[target]) <= Q(int(box["upper_integer"]), SCALE)
    names = ["interval_boundary_certificate.py", "verify_interval_boundary_arithmetic.py",
             "interval_boundary_v1.json", "adaptive_boundary_reference_v1.json"]
    output = {"status": "pass", "exact_corner_operation_checks": operations,
              "transcendental_numerical_cases": transcendental_cases,
              "independent_saved_boundary_rows_inside_intervals": len(numerical["boundary_reference"]),
              "mpmath_version": mp.__version__, "mpmath_digits": 80,
              "source_sha256": {n: hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in names},
              "scope": "Exact primitive corner checks and independent numerical sanity checks; the whole-interval theorem uses outward intervals and analytic remainders, not these samples."}
    args.output.write_text(json.dumps(output, indent=2)+"\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
