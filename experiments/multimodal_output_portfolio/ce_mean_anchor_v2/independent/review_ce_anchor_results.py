#!/usr/bin/env python3
"""Review saved eight-coefficient FIT.json files; standard library, no fitting."""
import argparse
import hashlib
import json
import math
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

TOL, ROUND_DEN = F(1, 1 << 48), 1 << 160
TRUE_ROOT = (F("0.165529801283347264917599326525"), F("0.165529801283347264917599326527"))

def trim(p):
    p = list(p) or [F(0)]
    while len(p) > 1 and p[-1] == 0: p.pop()
    return p

def derivative(p): return trim([i * p[i] for i in range(1, len(p))])
def value(p, x): return sum(c * x ** i for i, c in enumerate(p))

def divide(p, q):
    p, q = trim(p), trim(q)
    if not any(q): raise ValueError("zero polynomial divisor")
    result = [F(0)] * max(1, len(p) - len(q) + 1)
    while any(p) and len(p) >= len(q):
        k, a = len(p) - len(q), p[-1] / q[-1]
        result[k] += a
        for j, c in enumerate(q): p[j + k] -= a * c
        p = trim(p)
    return trim(result), p

def gcd(p, q):
    p, q = trim(p), trim(q)
    while any(q): p, q = q, divide(p, q)[1]
    return [c / p[-1] for c in p] if any(p) else [F(0)]

def roots(p):
    """All distinct roots in [0,1]; None means the zero polynomial everywhere."""
    p = trim(p)
    if not any(p): return None
    if len(p) == 1: return []
    p = divide(p, gcd(p, derivative(p)))[0]
    for x in (F(0), F(1)):
        if value(p, x) == 0: return merge([(x, x, 1)] + roots(divide(p, [-x, F(1)])[0]))
    chain = [p, derivative(p)]
    while any(chain[-1]):
        remainder = [-c for c in divide(chain[-2], chain[-1])[1]]
        if not any(remainder): break
        chain.append(remainder)
    def variations(x):
        signs = [1 if v > 0 else -1 for s in chain if (v := value(s, x)) != 0]
        return sum(a != b for a, b in zip(signs, signs[1:]))
    queue, found, work = [(F(0), F(1), variations(F(0)) - variations(F(1)))], [], 0
    while queue:
        a, b, count = queue.pop(); work += 1
        if work > 2048: raise ValueError("root isolation work cap")
        if not count: continue
        if b - a <= TOL: found.append((a, b, count)); continue
        mid = (a + b) / 2
        if value(p, mid) == 0: return merge([(mid, mid, 1)] + roots(divide(p, [-mid, F(1)])[0]))
        left = variations(a) - variations(mid)
        if not 0 <= left <= count: raise ValueError("Sturm count invariant")
        queue.extend([(a, mid, left), (mid, b, count - left)])
    return merge(found)

def merge(bands):
    result = []
    for a, b, n in sorted(bands):
        if result and a <= result[-1][1]:
            x, y, m = result.pop(); result.append((x, max(y, b), m + n))
        else: result.append((a, b, n))
    return result

def cells(p, bands, allowance=None):
    if bands is None: return [(F(0), F(1), "safe" if allowance is None else "uncertain")]
    cursor, result = F(0), []
    def add(a, b, band=False):
        v = value(p, (a + b) / 2)
        if band: action = "safe" if allowance is None and a == b else "uncertain"
        elif allowance is None: action = "safe" if v >= 0 else "risky"
        else: action = "safe" if v > allowance else "risky" if v < -allowance else "uncertain"
        result.append((a, b, action))
    for a, b, _ in merge(bands):
        if cursor < a: add(cursor, a)
        add(a, b, True); cursor = b
    if cursor < 1: add(cursor, F(1))
    return result

def outward(v, up=False):
    n = v.numerator * ROUND_DEN
    return F(-((-n) // v.denominator) if up else n // v.denominator, ROUND_DEN)

def exp_interval(x):
    if x < 0:
        a, b = exp_interval(-x)
        return outward(1 / b), outward(1 / a, True)
    if x > 5: raise ValueError("exponential proof domain")
    term = total = F(1)
    for k in range(1, 81): term *= x / k; total += term
    tail = term * x / 81 / (1 - x / 82)
    return outward(total), outward(total + tail, True)

def log_interval(x):
    if x <= 0: raise ValueError("logarithm proof domain")
    z = (x - 1) / (x + 1); term, total = z, F(0)
    for k in range(80): total += 2 * term / (2 * k + 1); term *= z * z
    tail = 2 * abs(term) / (161 * (1 - z * z))
    return outward(total - tail), outward(total + tail, True)

@lru_cache(maxsize=4096)
def gap(eta):
    # Strictly decreasing: (t*tanh(t)-log(cosh(t))) > 0 for t=7*eta/4 > 0.
    if eta == 0: return F(1, 4), F(1, 4)
    if not 0 < eta <= 2: raise ValueError("CE proof domain")
    a, b = exp_interval(eta); c, d = exp_interval(-F(5, 2) * eta)
    low, high = log_interval((a + c) / 2)[0], log_interval((b + d) / 2)[1]
    return -high / eta - F(1, 2), -low / eta - F(1, 2)

def regret_bounds(parts, floating=False, witnesses=None):
    lower = upper = F(0)
    for a, b, action in parts:
        ga, gb = gap(2 * a), gap(2 * b)
        if action == "safe": lo, hi = max(F(0), ga[0]), max(F(0), ga[1])
        elif action == "risky": lo, hi = max(F(0), -gb[1]), max(F(0), -gb[0])
        else: lo, hi = (F(0) if floating else max(F(0), gb[0])), max(F(0), ga[1], -gb[0])
        if floating and action != "uncertain":
            endpoint = 2 * (a if action == "safe" else b)
            sample = F.from_float(math.nextafter(float(endpoint), math.inf if action == "safe" else -math.inf)) if endpoint else F(0)
            lo = F(0)
            if 2 * a < sample < 2 * b:
                g = gap(sample); lo = max(F(0), g[0] if action == "safe" else -g[1])
                if witnesses is not None:
                    witnesses.append({"eta": sample, "eta_hex": float(sample).hex(), "action": action, "regret_lower": lo})
        lower, upper = max(lower, lo), max(upper, hi)
    return [lower, upper]

def eta_bands(bands): return None if bands is None else [(2 * a, 2 * b, n) for a, b, n in bands]

def review(path):
    raw = path.read_bytes(); fit = json.loads(raw)
    if fit.get("status") != "fit_completed": return {"file": path.name, "status": "fit_not_completed"}
    coefficients = fit["full_coefficients"]
    if len(coefficients) != 8 or any(type(x) not in (float, int) or not math.isfinite(x) or abs(x) > 1e6 for x in coefficients):
        raise ValueError("eight finite bounded binary64 coefficients required")
    c = [F.from_float(float(x)) for x in coefficients]
    p = [c[i] - c[i + 4] for i in range(4)]
    repeated = gcd(p, derivative(p))
    root_bands = roots(p); exact_parts = cells(p, root_bands)
    allowance = F(1, 1 << 40) * (2 + sum(map(abs, c)))
    left, right = roots([p[0] - allowance, *p[1:]]), roots([p[0] + allowance, *p[1:]])
    float_parts = cells(p, None if left is None or right is None else left + right, allowance)
    witnesses = [{"eta": F(0), "eta_hex": 0.0.hex(), "action": "safe" if c[0] >= c[4] else "risky",
                  "regret_lower": F(1, 4) if c[0] >= c[4] else F(0)}]
    float_bounds = regret_bounds(float_parts, True, witnesses)
    float_bounds[0] = max(float_bounds[0], F(1, 4) if c[0] >= c[4] else F(0))
    bernstein = [sum(p[k] * F(math.comb(i, k), math.comb(3, k)) for k in range(i + 1)) for i in range(4)]
    return {"file": path.name, "input_sha256": hashlib.sha256(raw).hexdigest(), "key": fit.get("key"),
            "status": "reviewed", "coefficient_hex": [float(x).hex() for x in coefficients],
            "safe_minus_risky_power": p, "bernstein_degree_3": bernstein,
            "roots_eta_with_distinct_counts": eta_bands(root_bands),
            "repeated_roots_eta": eta_bands(roots(repeated)), "derivative_roots_eta": eta_bands(roots(derivative(p))),
            "triple_roots_eta": eta_bands(roots(gcd(repeated, derivative(repeated)))),
            "exact_policy_cells_eta": [(2*a, 2*b, v) for a, b, v in exact_parts],
            "exact_policy_sup_regret_bounds_budget_2": regret_bounds(exact_parts),
            "float_gap_allowance": allowance, "conditional_float_sup_regret_bounds_budget_2": float_bounds,
            "represented_eta_lower_bound_witnesses": witnesses,
            "float_uncertain_bands_eta": [(2*a, 2*b) for a, b, v in float_parts if v == "uncertain"],
            "budget_1_regret": "0", "anchor_at_zero_exact": c[0] == F(1, 2) and c[4] == F(3, 4)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fits", nargs="+", type=Path); parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not (gap(TRUE_ROOT[0])[0] > 0 > gap(TRUE_ROOT[1])[1]): raise ValueError("true crossing enclosure")
    results = []
    for path in args.fits:
        try: results.append(review(path))
        except Exception as exc: results.append({"file": path.name, "status": "review_failed", "error": str(exc)})
    report = {"schema": "hepta.ce-anchor-independent-review.v1", "true_crossing_eta": TRUE_ROOT,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "profiles": results,
              "science_or_training_rerun": False, "float_assumptions": "binary64 nearest; gradual underflow/no FTZ; fsum error <= one ulp; represented eta in [0,2]"}
    with args.output.open("x", encoding="utf-8") as output: json.dump(report, output, indent=2, default=str); output.write("\n")
    raise SystemExit(0 if all(r["status"] == "reviewed" for r in results) else 1)

if __name__ == "__main__": main()
