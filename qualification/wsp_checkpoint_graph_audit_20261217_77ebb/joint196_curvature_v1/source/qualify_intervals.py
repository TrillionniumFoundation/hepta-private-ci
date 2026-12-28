#!/usr/bin/env python3
"""Deterministic, data-free qualification of strict tanh coefficient bounds."""
import hashlib
import json
import platform
import sys
import time
from fractions import Fraction as F
from pathlib import Path
from rigorous_tanh import (
    tangent_interval, lower_terminal_difference, CURVATURE_REMAINDER,
    MAX_ABS_CENTER, INTERNAL_BITS, OUTPUT_BITS, HIGHEST_TAYLOR_DEGREE,
)

def independent_reference(z, degree=96):
    """Exact positive-series enclosure, no fixed-point recurrence."""
    z = F(z)
    y = abs(z)
    k = 0
    while y > F(1, 8):
        y /= 2
        k += 1
    term = F(1)
    total = term
    for j in range(1, degree + 1):
        term = term * y / j
        total += term
    nxt = term * y / (degree + 1)
    el = total
    eu = total + nxt / (1 - y / (degree + 2))
    for _ in range(k):
        el, eu = el * el, eu * eu
    lo, hi = (el - 1) / (el + 1), (eu - 1) / (eu + 1)
    if z < 0:
        lo, hi = -hi, -lo
    hi_sq = max(lo * lo, hi * hi)
    lo_sq = F(0) if lo <= 0 <= hi else min(lo * lo, hi * hi)
    return lo, hi, (1 - hi_sq) / 2, (1 - lo_sq) / 2

def main():
    began = time.monotonic()
    centers = [F(0), F(1, 1 << 20), F(1, 8), F(1, 2), F(1),
               F(3, 2), F(2), F(4), F(8)]
    centers += [-v for v in centers[1:]]
    differences = [F(-1), F(-3, 4), F(-1, 4), F(0),
                   F(1, 4), F(3, 4), F(1)]
    checks = []
    maxwidth = F(0)
    for z in centers:
        i = tangent_interval(z)
        tl, tu, gl, gu = independent_reference(z)
        assert i["t_lo"] <= tl <= tu <= i["t_hi"]
        assert i["g_lo"] <= gl <= gu <= i["g_hi"]
        neg = tangent_interval(-z)
        assert neg["t_lo"] == -i["t_hi"]
        assert neg["t_hi"] == -i["t_lo"]
        assert neg["g_lo"] == i["g_lo"] and neg["g_hi"] == i["g_hi"]
        maxwidth = max(maxwidth, i["t_hi"] - i["t_lo"])
        for d in differences:
            l, u, _, _ = independent_reference(z + d)
            for beta in (-2, -1, 0, 1, 2):
                low = lower_terminal_difference(beta, d, i)
                true_lower = beta * (l if beta >= 0 else u)
                assert low <= true_lower, (z, d, beta)
                checks.append([str(z), str(d), beta])
    # Analytic bound: 1/10 > 1/(6*sqrt(3)), equivalently 108>100.
    assert F(108) > F(100)
    assert CURVATURE_REMAINDER == F(1, 10)
    for z in (F(64), F(-64)):
        i = tangent_interval(z)
        assert -1 <= i["t_lo"] <= i["t_hi"] <= 1
        assert 0 <= i["g_lo"] <= i["g_hi"] <= F(1, 2)
    rejected = []
    for z, d in ((F(65), F(0)), (F(0), F(2))):
        try:
            i = tangent_interval(z)
            lower_terminal_difference(1, d, i)
        except ValueError:
            rejected.append([str(z), str(d)])
        else:
            raise AssertionError("outside-domain input accepted")
    p = Path(__file__).parent
    files = {}
    for name in ("rigorous_tanh.py", Path(__file__).name):
        raw = (p / name).read_bytes()
        files[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    result = {
        "schema": "hepta-joint-curvature-synthetic-qualification-v1",
        "status": "PASS", "kind": "pure rational fixtures; no Actor/world/seed",
        "coefficient_centers": len(centers), "terminal_difference_checks": len(checks),
        "beta_differences": [-2, -1, 0, 1, 2], "trust_radius": "1",
        "interval_internal_bits": INTERNAL_BITS,
        "interval_output_bits": OUTPUT_BITS,
        "highest_taylor_degree": HIGHEST_TAYLOR_DEGREE,
        "tail_first_degree": HIGHEST_TAYLOR_DEGREE + 1,
        "max_coefficient_interval_width_exact": str(maxwidth),
        "domain_rejections": rejected, "source": files,
        "python": sys.version, "platform": platform.platform(),
        "wall_seconds": time.monotonic() - began,
        "claim": "finite independent rational checks plus documented proof; not Hepta model validation"
    }
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
