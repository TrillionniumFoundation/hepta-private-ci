"""Brute force every plateau on small fixtures, including ties and signed zero."""

import json
from fractions import Fraction

import numpy as np
import recursive_value as rv
from outcome import utility

from axis import TOL, interval, partition, pick, rank, sweep, value


def test():
    g = np.random.default_rng(3101)
    tiny = np.nextafter(0.0, 1.0)
    u = np.array([-100.0, -0.25, -0.125, -tiny, -0.0, 0.0, tiny, 0.03125, 0.5, 100.0])
    r = rank(u)
    np.testing.assert_array_equal(value(r).view("u8"), u.view("u8"))
    assert (r[1:] > r[:-1]).all()
    for center in u:
        for radius in (Fraction(0), Fraction(1, 4)):
            a, b = interval(center, radius)
            assert a <= rank(center) <= b
    law = rv.Law(
        np.repeat(np.arange(4), 5),
        g.permutation(np.arange(20) % 4),
        g.integers(0, 4, 20),
    )
    y = g.integers(0, 4, 20)
    grades = g.uniform(0.1, 0.9, size=(20, 5, 4))
    worst = 0.0
    brute = 0
    switches = 0
    samples = 0
    for fixture in range(4):
        linear = g.normal(scale=0.16, size=(20, 5, 4))
        bias = np.array([0.0, -0.0, 0.0625, -0.0625])
        if fixture == 1:
            linear = np.round(linear * 8) / 8
        if fixture == 2:
            linear[:] = 0
            linear[:, 1:3] = tiny
        if fixture == 3:
            linear[:, :, 3] = 4
        curves = []
        for k in range(3):

            def winners(order, src=linear, axis=k, start=bias):
                other = start.copy()
                other[axis] = value(order)
                return (src + other).argmax(2)

            initial, row, h, group, lo, hi, point = partition(linear, bias, k)
            assert len(point) >= 1 and np.array_equal(initial, winners(lo[0]))
            switches += len(row)
            curve = sweep(law, grades, y, linear, bias, k)
            curves.append(curve)
            for i in range(len(point)):
                if i:
                    assert int(hi[i - 1]) + 1 == int(lo[i])
                    initial[row[group == i], h[group == i]] = k
                for cursor in (
                    lo[i],
                    hi[i],
                    point[i],
                    lo[i] + ((hi[i] - lo[i]) >> np.uint64(1)),
                ):
                    assert np.array_equal(winners(cursor), initial)
                    samples += 1
                grades[:, :, 0] = initial == y[:, None]
                J, _ = rv.solve(rv.estimate(law, utility(grades)))
                worst = max(worst, abs(J - curve["objective"][i]))
                brute += 1
        proposal, report = pick(curves, bias)
        grades[:, :, 0] = (linear + proposal).argmax(2) == y[:, None]
        J, _ = rv.solve(rv.estimate(law, utility(grades)))
        if abs(J - report["max"]) > TOL + 1e-12 or (
            fixture == 3 and not report["no_update"]
        ):
            raise ArithmeticError("selection")
    assert worst < 1e-12
    return {
        "fixtures": 4,
        "plateaus": brute,
        "switches": switches,
        "tested_words": samples,
        "max_error": float(worst),
    }


if __name__ == "__main__":
    print(json.dumps(test(), sort_keys=True))
