"""Rational envelope for finite-time recovery of an eight-coordinate initial boundary."""

import json
from fractions import Fraction as F
from math import factorial

HORIZON = 24
Z = F(157, 160)
RATE = 1 - Z
GAIN = F(1, 8)
LIMIT = F(1)


def exneg(x, n):
    return sum((-x) ** j / factorial(j) for j in range(n + 1))


def elementary():
    # 1/16 K^2 + K - 1 = 0.
    lo = F(94, 100)
    hi = F(95, 100)
    assert lo**2 / 16 + lo < 1 < hi**2 / 16 + hi
    decay_lo = exneg(F(1, 20), 3)
    decay_hi = exneg(F(1, 20), 4)
    assert F(95, 100) < decay_lo < decay_hi < F(952, 1000)
    assert exneg(lo / 4, 4) < F(4, 5)
    # Bounds for scale=(2K+expm1(-2K))/(R*K), only the denominator lower bound is needed.
    scale = F(2) * (2 * lo - 1 + exneg(2 * hi, 11)) / hi
    assert scale > 2
    # Active cost coefficients increase from zero and the terminal endpoint gives 1.
    # Use reset f(d) >= d^2 (1-Kd/3) K and the minimum at d=1/4.
    min_f = F(1, 16) * (1 - hi / 12) * lo
    assert min_f > F(1, 20)
    iv_min = 2 * (-F(45, 100) + lo / 16)
    iv_max = 2 * (-F(5, 100) + hi / 16)
    assert -1 < iv_min < iv_max < F(1, 50)
    assert F(95, 100) * min_f > F(1, 20) * iv_max
    assert (F(65, 100) ** 2 * hi + F(1, 20)) / scale < 1
    assert (F(1, 10) + F(2) * hi * F(65, 100)) / scale < 1
    psi_upper = F(96, 100)
    denom = 1 - F(952, 1000) * psi_upper
    amp = F(1, 20) / denom
    derivative = F(1, 20) * F(1, 2) / (denom**2)
    assert amp < 1 and derivative + amp / 2 < 4
    # Right and left rates positive; both boundary diagonals and the interior stay nonnegative.
    assert F(25, 2) - 11 > 0 and 1 - F(1, 80) * (F(25, 2) + 11 + 25) > 0
    return {
        "gain_upper": float(amp),
        "wait_risk_derivative_upper": float(derivative + amp / 2),
        "scale_lower": float(scale),
    }


def envelope(gain=GAIN, limit=LIMIT, horizon=HORIZON):
    if not (
        0 <= gain <= 1
        and 0 <= limit <= 4
        and type(horizon) is int
        and 0 <= horizon <= 24
    ):
        raise ValueError("parameter interval")
    B = peak = F(1)
    residual = drift = F(0)
    rows = []
    for i in range(horizon + 1):
        anchor = Z**i
        if gain == GAIN and limit == LIMIT:
            assert (
                anchor - residual > F(17, 100)
                and B < F(11, 10)
                and residual < F(74, 100) * anchor
            )
        if B != anchor + residual:
            raise ArithmeticError("unrolling")
        rows.append(
            {
                "t": i,
                "lower": float(anchor - residual),
                "upper": float(B),
                "contraction": float(residual / anchor),
                "residual": float(residual),
            }
        )
        if i == horizon:
            break
        recirculated = min(F(1), max(i - 11, 0) * F(5, 16))
        law = 30 + drift + 30 * recirculated * peak
        target = (gain * law + (5 * gain + 5 * limit) * B) / 10
        drift += F(3, 8) * (B + target)
        B = Z * B + RATE * target
        peak = max(B, peak)
        residual = Z * residual + RATE * target
    return rows


def check():
    constants = elementary()
    rows = envelope()
    lower = min(row["lower"] for row in rows)
    upper = max(row["upper"] for row in rows)
    contraction = max(row["contraction"] for row in rows)
    if not (lower > 0.17 and upper < 1.1 and contraction < 0.74):
        raise ArithmeticError("claim")
    return {
        "constants": constants,
        "range": [lower, upper],
        "max_contraction": contraction,
        "gain": float(GAIN),
        "feedback": float(LIMIT),
        "steps": rows,
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, allow_nan=False, sort_keys=True))
