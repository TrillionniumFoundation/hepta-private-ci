"""Outcome mass in 64ths. The first evidence bit alone decides a second acquisition."""

import numpy as np

from exact_budget import COST

MENU = (
    (0, 0),
    (1, 0),
    (1, 1),
    (1, 2),
    (1, 3),
    (2, 0),
    (2, 1),
    (2, 2),
    (2, 3),
)


def next_purchase(j, first_bit):
    if type(j) is not int or j not in range(9) or first_bit not in (0, 1):
        raise ValueError("tree or disclosure")
    first, test = MENU[j]
    return 3 - first if test & (1 << first_bit) else 0


def mass():
    # Axes are the two-bit grading state, tree, admitted modalities, paid attempts.
    count = np.zeros((4, 9, 4, 3), dtype=np.int64)
    for z in range(4):
        for j, (first, test) in enumerate(MENU):
            if COST[j] != int(first != 0) + int(bool(test)):
                raise ArithmeticError("reservation")
            if not first:
                count[z, j, 0, 0] = 64
                continue
            count[z, j, 0, 1] = 8
            bit = (z >> (first - 1)) & 1
            if next_purchase(j, bit):
                count[z, j, first, 2] = 7
                count[z, j, 3, 2] = 49
            else:
                count[z, j, first, 1] = 56
    if not np.all(count.sum((2, 3)) == 64):
        raise ArithmeticError("failed paths")
    return count


UNITS = mass()
CERTAINTY = UNITS.sum(3) / 64
PAYMENT = (UNITS @ np.arange(3)).sum(2) / 64
KERNEL = (UNITS @ np.exp(np.arange(3) / 32)) / 64


def fixed_moments(moment):
    """Map E[exp(-4 gross)] for the four observation sets to nine conditional utilities."""
    if (
        moment.shape != (4, 4, 4)
        or not np.isfinite(moment).all()
        or not ((moment > 0) & (moment <= 1)).all()
    ):
        raise ValueError("moments")
    return (1 - np.einsum("zjd,bzd->bzj", KERNEL, moment)) / 4


def estimate(b, z, moment, tau=0.125):
    """Conditional estimation on training or calibration only. No evaluation fitted here."""
    if (
        len(b) != len(z)
        or moment.shape != (len(b), 4)
        or not np.isin(b, range(4)).all()
        or not np.isin(z, range(4)).all()
        or not 0 < tau <= 1
    ):
        raise ValueError("group")
    key = 4 * b + z
    n = np.bincount(key, minlength=16).reshape(4, 4)
    if np.any(n.sum(1) == 0):
        raise ValueError("missing root")
    sums = np.stack(
        [np.bincount(key, weights=q, minlength=16) for q in moment.T], axis=-1
    ).reshape(4, 4, 4)
    total = n + tau * n.mean(1, keepdims=True)
    values = (sums + tau * sums.mean(1, keepdims=True)) / total[:, :, None]
    return total / total.sum(1, keepdims=True), fixed_moments(values.clip(0, 1))


def availability(j, z, coin1, coin2):
    """A second reference, taking two independent eight-way draws."""
    if j == 0:
        return 0, 0
    a = 1 if j <= 4 else 2
    if not coin1:
        return 0, 1
    signal = (z & 1) if a == 1 else (z // 2)
    t = (j - 1) % 4
    if t == 3 or t == signal + 1:
        return (3 if coin2 else a), 2
    return a, 1


def verify():
    count = np.zeros_like(UNITS)
    for z in range(4):
        for j in range(9):
            for x in range(8):
                for y in range(8):
                    kept, paid = availability(j, z, x, y)
                    if paid > COST[j]:
                        raise ArithmeticError("payment")
                    count[z, j, kept, paid] += 1
    np.testing.assert_array_equal(count, UNITS)
    return int(count.sum())


if __name__ == "__main__":
    print(verify())
