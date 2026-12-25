"""Exact rational majorants for contact continuation Taylor remainders.

Bounds exclude floating coefficient generation, parameter derivatives,
Horner rounding and device performance. No samples or Torch are used.
"""
import argparse
import ast
from datetime import datetime, timezone
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import platform

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KERNEL = ROOT / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
CANDIDATE = HERE / "polynomial_contact.py"
STOP = 100


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exp_upper(x, terms=80):
    """Positive rational Taylor sum plus a geometric upper tail."""
    assert 0 <= x < terms + 2
    term = total = Q(1)
    for n in range(1, terms + 1):
        term *= x / n
        total += term
    return total + term * x / (terms + 1) / (1 - x / (terms + 2))


def physical_box_checks():
    assignments = {}
    for node in ast.parse(KERNEL.read_text()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in ("LOWER", "UPPER"):
                assignments[target.id] = [Q.from_float(v) for v in ast.literal_eval(node.value)]
    lo, hi = assignments["LOWER"], assignments["UPPER"]
    r0, de0, tax0, c0, p0, si0, li0, m0 = lo
    r1, de1, tax1, c1, p1, si1, li1, m1 = hi
    q0, q1 = r0 + li0, r1 + li1
    amin = (r0 - de1) / si1**2 - Q(1, 2)
    amax = (r1 - de0) / si0**2 - Q(1, 2)
    checks = {
        "positive_a_below_point7": 0 < amin <= amax < Q(7, 10),
        "z_below_2": amax**2 + 2*r1/si0**2 < 4,
        "h_below_2point3": amax**2 + 2*q1/si0**2 < Q(23, 10)**2,
        "variance_between_point05_and_point06": Q(1, 20) < si0**2 <= si1**2 < Q(3, 50),
        "inverse_scale_squared_below20": 1/(si0**2*m0) < 20,
        "positive_rates_bounded": 0 < r0 <= r1 < Q(1, 10) and 0 < q0 <= q1 < Q(3, 25),
        "delta_below_point03": 0 < de0 <= de1 < Q(3, 100),
        "tax_in_unit_interval": 0 < tax0 <= tax1 < 1,
        "coupon_above6": c0 > 6,
        "p_below63": p1/m0 < 63,
        "w_below57": c1/(m0*q0) < 57,
        "p_greater_w": p0 > c1/q0,
        "inverse_maturity_below2": 0 < 1/m1 <= 1/m0 < 2,
        "coupon_plus_p_below70": c1 + p1/m0 < 70,
        "derived_s_lower_bound_above2": 6/(Q(3, 25)+Q(3, 100)*3+2) > 2,
    }
    assert all(checks.values()), checks
    return checks, [[str(v) for v in lo], [str(v) for v in hi]]


def coefficients():
    density, gf, gg = [Q(9, 5)], [Q(1)], [Q(1)]
    for n in range(STOP):
        previous = density[n-1] if n else 0
        density.append((Q(7, 10)*density[n]+20*previous)/(n+1))
        gf.append((Q(7, 5)*gf[n]+density[n])/(n+1))
        gg.append((3*gg[n]+density[n])/(n+1))
    call, normalized_debt = [Q(0), Q(0)], [Q(1), Q(1)]
    inverse_factorial = Q(1)
    for n in range(STOP-1):
        if n:
            inverse_factorial /= n
        f, g = 2*gf[n], 2*gg[n]
        source_a = Q(3, 100)*inverse_factorial + 35*(n == 0) + 32*f + 29*g
        source_m = Q(3, 25)*(n == 0) + 2*f + 2*g
        denominator = (n+1)*(n+2)
        call.append((4*call[n]+Q(7, 5)*(n+1)*call[n+1]+40*source_a)/denominator)
        normalized_debt.append((5*normalized_debt[n]+Q(7, 5)*(n+1)*normalized_debt[n+1]+40*source_m)/denominator)
    return call, normalized_debt


def circle_bounds():
    caps = [(Q(1), 3), (Q(7, 5), 5), (Q(107, 10), 50000),
            (Q(27, 10), 16), (Q(3), 21)]
    assert all(exp_upper(x) < cap for x, cap in caps)
    f_circle = 2*5*(1+Q(9, 5)*50000)
    g_circle = 2*21*(1+Q(9, 5)*50000)
    source_a = Q(3, 100)*3+35+32*f_circle+29*g_circle
    source_m = Q(3, 25)+2*f_circle+2*g_circle
    return 20*16*source_a, 21*(Q(27, 10)+20*source_m)


def tail(coefficients, circle, degree, radius):
    finite = sum((coefficients[n]*radius**n for n in range(degree+1, STOP+1)), Q(0))
    finite_dx = sum((n*coefficients[n]*radius**(n-1) for n in range(degree+1, STOP+1)), Q(0))
    infinite = circle*radius**(STOP+1)/(1-radius)
    infinite_dx = circle*radius**STOP*((STOP+1)-STOP*radius)/(1-radius)**2
    return {
        "value_bound_exact": str(finite+infinite),
        "state_derivative_bound_exact": str(finite_dx+infinite_dx),
        "value_bound_display": float(finite+infinite),
        "state_derivative_bound_display": float(finite_dx+infinite_dx),
        "beyond_order100_value_display": float(infinite),
        "beyond_order100_state_derivative_display": float(infinite_dx),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checks, exact_box = physical_box_checks()
    call, debt = coefficients()
    call_circle, debt_circle = circle_bounds()
    profiles = []
    for degree, radius in ((16, Q.from_float(.08)), (32, Q.from_float(.3))):
        profiles.append({"degree": degree, "positive_margin_max_exact": str(radius),
                         "A": tail(call, call_circle, degree, radius),
                         "R": tail(debt, debt_circle, degree, radius)})
    result = {
        "status": "proved_analytic_truncation_bounds_under_stated_contact_assumptions",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "arithmetic": "fractions.Fraction; displays alone are rounded binary64",
        "source_sha256": digest(Path(__file__)),
        "candidate_sha256": digest(CANDIDATE), "kernel_sha256": digest(KERNEL),
        "theory_sha256": digest(HERE / "TAYLOR_REMAINDER_ZH.md"),
        "binary64_guard_endpoints_exact": exact_box, "box_checks": checks,
        "circle_radius_exact": "1", "finite_majorant_last_order": STOP,
        "circle_bounds_exact": {"A": str(call_circle), "M_over_Minf": str(debt_circle)},
        "profiles": profiles,
        "assumptions": ["exact original matching formula on the admitted local branch",
                        "B>s>0, p>s/m, w>s/m and the declared physical box",
                        "standard first-passage F>=0 and 0<=G_q<=1 for real x>=0"],
        "excluded": ["FP64 boundary/coefficient/transcendental evaluation error",
                     "Horner or fixed-point rounding", "physical-parameter derivative remainder",
                     "CUDA accuracy/speed", "floating trajectory or event certificate"],
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({"status": result["status"], "source_sha256": result["source_sha256"],
                      "profiles": [{"degree": p["degree"], **{c: {
                          k: v for k, v in p[c].items() if k.endswith("display")}
                          for c in ("A", "R")}} for p in profiles]}, indent=2))


if __name__ == "__main__":
    main()
