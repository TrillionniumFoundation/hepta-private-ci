"""Finite-cost stopping thresholds; no fitted policy or model dependencies."""
import math


def returned(quality, cost, kappa, price):
    if not all(math.isfinite(x) for x in (quality, cost, kappa, price)):
        raise ValueError("Finite inputs required")
    if cost < 0 or kappa < 0 or price < 0:
        raise ValueError("Nonnegative cost, discount rate and price required")
    if kappa == 0:
        return quality - price * cost
    return math.exp(-kappa * cost) * quality + price * math.expm1(-kappa * cost) / kappa


def threshold(q0, delta, kappa, price):
    if q0 < 0 or delta <= 0 or kappa < 0 or price < 0:
        raise ValueError("Nonnegative quality/rates and positive cost increment required")
    if not all(math.isfinite(x) for x in (q0, delta, kappa, price)):
        raise ValueError("Finite inputs required")
    if kappa == 0:
        return q0 + price * delta
    return math.exp(kappa * delta) * q0 + price * math.expm1(kappa * delta) / kappa


def critical_price(q0, qc, delta, kappa):
    if delta <= 0 or kappa < 0:
        raise ValueError("Positive increment and nonnegative discount rate required")
    if not all(math.isfinite(x) for x in (q0, qc, delta, kappa)):
        raise ValueError("Finite inputs required")
    if kappa == 0:
        return (qc - q0) / delta
    return kappa * (qc - q0) / math.expm1(kappa * delta) - kappa * q0


def critical_discount(q0, qc, delta, price):
    threshold(q0, delta, 0.0, price)
    if not math.isfinite(qc):
        raise ValueError("Finite candidate quality required")
    if q0 == 0 and price == 0:
        return {"kind": "all_finite_rates" if qc > 0 else "none"}
    if qc <= q0 + price * delta:
        return {"kind": "none"}
    lo = 0.0
    hi = 2 * (math.log(qc) - math.log(q0)) / delta if q0 > 0 else 4 * math.log(2 * qc / (price * delta)) / delta
    if threshold(q0, delta, hi, price) <= qc:
        raise ValueError("Analytical root bracket lost strictness in binary64")
    for _ in range(80):
        mid = (lo + hi) / 2
        if threshold(q0, delta, mid, price) < qc:
            lo = mid
        else:
            hi = mid
    return {"kind": "unique_positive", "lower": lo, "upper": hi, "value": (lo + hi) / 2}
