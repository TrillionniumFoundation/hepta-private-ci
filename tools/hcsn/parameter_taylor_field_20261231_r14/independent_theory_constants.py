"""Independent exact arithmetic for the frozen R14 theory; no model or integrator imports."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import sys

REF = "d5088f835b6deeec359170714b20bd09a8814f5e"
BLOB = "8c723f12056d2e86c554b3cecff5cefeb46788fc"

def main():
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name("THEORY_ZH.md")
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if blob != BLOB:
        raise ValueError("This review is bound to the frozen theory, not a later revision")
    a, D, rho = F(17, 20), F(8, 25), F(1, 200)
    c0 = -F(1944656781398585, 4503599627370496)
    beta = -c0 - rho
    beta_min = F(21, 50)
    bm = a * rho**7 / beta_min**8
    bv = 72 * D * a * rho**7 / beta_min**10
    checks = {
        "positive_beta": beta > beta_min > 0,
        "stated_integer_inequality": 40 * 1944656781398585 > 17 * 4503599627370496,
        "mean_constant_exact": bm == F(85, 32768 * 21**8),
        "variance_constant_exact": bv == F(19125, 128 * 21**10),
        "mean_threshold": bm < F(7, 10**14),
        "variance_threshold": bv < F(9, 10**12),
    }
    controls = []
    for d in (-rho, rho):
        exact_m = a / (-c0 - d)
        exact_v = 2 * D * a / (-c0 - d)**3
        pm = sum(a * d**k / (-c0)**(k + 1) for k in range(7))
        pv = sum((k + 1) * (k + 2) * D * a * d**k / (-c0)**(k + 3) for k in range(7))
        em, ev = exact_m - pm, exact_v - pv
        correct = em * d > 0 and ev * d > 0 and abs(em) <= bm and abs(ev) <= bv
        checks["constant_control_" + ("negative" if d < 0 else "positive")] = correct
        controls.append({"d": str(d), "mean_remainder": str(em),
                         "variance_remainder": str(ev), "sign_and_bound": correct})
    report = {
        "schema": "hepta.hcsn.r14.independent-theory-constant-review.v1",
        "theory_ref": REF, "theory_git_blob": blob,
        "theory_sha256": hashlib.sha256(raw).hexdigest(),
        "checks": checks, "accepted_arithmetic": all(checks.values()),
        "beta": str(beta), "beta_min": str(beta_min),
        "p6_mean_bound_exact": str(bm), "p6_mean_bound_float": float(bm),
        "p6_variance_bound_exact": str(bv), "p6_variance_bound_float": float(bv),
        "constant_drift_algebra_controls": controls,
        "scope": "Proof review plus exact rational constant checks; no new financial field, ODE, integration or task data.",
        "cost": {"ode_calls": 0, "quadrature_calls": 0, "financial_field_calls": 0,
                 "lp_calls": 0, "new_seeds": 0, "runtime_process_replays": 0},
    }
    print(json.dumps(report, indent=2))
    return 0 if report["accepted_arithmetic"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
