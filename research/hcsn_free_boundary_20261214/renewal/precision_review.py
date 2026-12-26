"""Independent deterministic precision checks; no sampling or model training.

Uses 110-digit mpmath differentiation of the probability formula and direct
Mills-ratio integrals. The output file must be new; old observations are kept.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform

import mpmath as mp
import numpy as np
import scipy

SOURCE = Path(__file__).with_name("first_passage.py")
SOURCE_HASH = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
import first_passage as fp

mp.mp.dps = 110


def phi_cdf(z):
    return mp.erfc(-z / mp.sqrt(2)) / 2


def reference_f(x, mu, sigma, t):
    x, mu, sigma, t = map(mp.mpf, (x, mu, sigma, t))
    scale = sigma * mp.sqrt(t)
    return (phi_cdf((-x - mu * t) / scale)
            + mp.exp(-2 * mu * x / sigma**2) * phi_cdf((-x + mu * t) / scale))


def reference_g(x, mu, sigma, t, q):
    x, mu, sigma, t, q = map(mp.mpf, (x, mu, sigma, t, q))
    nu = mp.sqrt(mu * mu + 2 * q * sigma * sigma)
    scale = sigma * mp.sqrt(t)
    return (mp.exp((nu - mu) * x / sigma**2) * phi_cdf((-x - nu * t) / scale)
            + mp.exp(-(nu + mu) * x / sigma**2) * phi_cdf((-x + nu * t) / scale))


def derivative(function, point, coordinate):
    values = list(map(mp.mpf, point))
    def scalar(z):
        changed = values.copy()
        changed[coordinate] = z
        return function(*changed)
    return float(mp.diff(scalar, values[coordinate]))


def first_cases():
    points = [[.27, -.61, .31, .63], [.83, .42, .54, 1.23], [.18, 0., .22, .46]]
    points += [[1., -1., s, 1.] for s in (1e-3, 1e-5, 1e-7, 1e-9, 1.0423174293933057e-12)]
    points += [[4e-99, 0., 1e-100, 1.]]
    points += [[y / 2, -y / 2, 1., 1.] for y in
               (np.nextafter(16., 0.), 16., np.nextafter(16., np.inf))]
    points += [[1., mu, .3, 1.] for mu in (np.nextafter(1., 0.), 1., np.nextafter(1., np.inf))]
    m16 = mp.quad(lambda u: mp.exp(-u - (u / 16)**2 / 2), [0, mp.inf]) / 16
    h16 = mp.quad(lambda u: u * mp.exp(-u - (u / 16)**2 / 2), [0, mp.inf]) / 256
    for shift in (-1e-9, 0., 1e-9):
        d1 = float(h16 / m16) + shift
        points.append([(16 - d1) / 2, -(16 + d1) / 2, 1., 1.])
    records = []
    for point in points:
        actual = fp.first_passage(*point)
        probability = float(reference_f(*point))
        log_probability = float(mp.log(reference_f(*point)))
        jac = np.array([derivative(reference_f, point, j) for j in range(4)])
        log_jac = np.array([derivative(lambda *a: mp.log(reference_f(*a)), point, j)
                            for j in range(4)])
        errors = np.abs(actual.jacobian - jac)
        log_errors = np.abs(actual.log_jacobian - log_jac)
        passed = (abs(float(actual.probability) - probability) <= 3e-13
                  and abs(float(actual.log_probability) - log_probability) <= 2e-11
                  and np.all(errors <= 5e-12 * np.abs(jac) + 3e-13)
                  and np.all(log_errors <= 5e-12 * np.abs(log_jac) + 3e-13))
        recovered = None
        if point[2] == 1e-100:
            recovered = bool(np.all(actual.jacobian[:3] != 0)
                             and np.all(errors[:3] / np.abs(jac[:3]) < 5e-12))
            passed = passed and recovered
        records.append({"point": list(map(float, point)), "probability": float(actual.probability),
            "mp_probability": probability, "log_probability": float(actual.log_probability),
            "mp_log_probability": log_probability, "jacobian": actual.jacobian.tolist(),
            "mp_jacobian": jac.tolist(), "log_jacobian": actual.log_jacobian.tolist(),
            "mp_log_jacobian": log_jac.tolist(), "jacobian_absolute_errors": errors.tolist(),
            "representable_underflow_gradients_recovered": recovered, "passed": bool(passed)})
    return records


def discount_cases():
    points = [[1., -1., s, t, 1.] for s in (1e-3, 1e-5, 1e-7, 1e-9) for t in (1., 2.)]
    points += [[.5, mu, .7, 1.4, q] for mu in (-.6, 0., .6) for q in (0., .2, 3.)]
    records = []
    for point in points:
        value, log_value = fp.discounted_first_passage(*point)
        reference = reference_g(*point)
        error = abs(float(value) - float(reference))
        log_error = abs(float(log_value) - float(mp.log(reference)))
        records.append({"point": point, "value": float(value), "mp_value": float(reference),
                        "log_value": float(log_value), "mp_log_value": float(mp.log(reference)),
                        "absolute_error": error, "log_absolute_error": log_error,
                        "passed": bool(error <= 3e-13 and log_error <= 2e-11)})
    return records


def mills_cases():
    ys = [.1, 1., 8., 15.99, np.nextafter(16., 0.), 16., np.nextafter(16., np.inf),
          20., 32., 64., 1e3, 1e6, 1e12, 1e150]
    records = []
    for y in ys:
        z = mp.mpf(y)
        m = mp.quad(lambda u: mp.exp(-u - (u / z)**2 / 2), [0, mp.inf]) / z
        h = mp.quad(lambda u: u * mp.exp(-u - (u / z)**2 / 2), [0, mp.inf]) / z**2
        lm, lh = fp._log_mills(np.array([y]))
        m_error = float(mp.expm1(mp.mpf(float(lm[0])) - mp.log(m)))
        h_error = float(mp.expm1(mp.mpf(float(lh[0])) - mp.log(h)))
        records.append({"y": float(y), "relative_m_error": m_error, "relative_h_error": h_error,
                        "log_h": float(lh[0]), "mp_log_h": float(mp.log(h)),
                        "passed": abs(m_error) < 2e-12 and abs(h_error) < 2e-12})
    bound = mp.mpf(math.prod(range(1, 44, 2))) / mp.mpf(16)**44
    lower = mp.mpf(1) / 256 - mp.mpf(3) / 65536
    return {"records": records, "terms_in_H": 21,
            "real_arithmetic_absolute_remainder_bound_at_y16": str(bound),
            "relative_remainder_bound_using_positive_lower_bound": str(bound / lower),
            "scope": "The integral Taylor bound excludes floating-point rounding error."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("preserve earlier precision evidence; choose a new output")
    first, discount, mills = first_cases(), discount_cases(), mills_cases()
    unchanged = hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_HASH
    passed = unchanged and all(x["passed"] for x in first + discount + mills["records"])
    result = {"schema": "hcsn-independent-precision-review-v1", "source_sha256": SOURCE_HASH,
        "source_unchanged_during_review": unchanged,
        "versions": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "mpmath": mp.__version__, "mp_decimal_digits": mp.mp.dps},
        "first_passage": first, "discounted": discount, "mills": mills,
        "finite_precision_checks_passed": bool(passed),
        "scope": "Deterministic numerical regression only; no full-domain, training, GPU or energy qualification.",
        "historical_failures": {
            "original_source_sha256": "a4b70818cb7bbd4a7cbe7997b638d3846311565893acd04644017aa68de5b4dd",
            "complex_rejection_only_source_sha256": "5f56cad88ea10761f97d9690ae8de460f9fa725acb8a9fd514c068cc3920bcc6",
            "observations": [
                {"function": "first_passage_probability", "point": [1., -1., 1.0423174293933057e-12, 1.], "old_value": 1.5},
                {"function": "first_passage_sigma_derivative", "point": [1., -1., 1e-5, 1.], "old_value": 2117.241858482361},
                {"function": "discounted_first_passage", "point": [1., -1., 1e-9, 2., 1.], "old_value": 1.0} ]}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": bool(passed), "first_passage_cases": len(first),
                      "discount_cases": len(discount), "mills_cases": len(mills["records"]),
                      "source_sha256": SOURCE_HASH}, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
