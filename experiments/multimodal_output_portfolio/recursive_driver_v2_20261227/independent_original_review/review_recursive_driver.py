"""Independent tiny-eta and extreme-driver counterexamples; no source mutation."""

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import mpmath as mp


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe(value):
    if isinstance(value, dict):
        return {key: safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(item) for item in value]
    return repr(value) if isinstance(value, float) and not math.isfinite(value) else value


def main(source, output):
    spec = importlib.util.spec_from_file_location("recursive_domain_review", source / "recursive_driver.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    mp.mp.dps = 420
    laws, roots = [], []
    for eta in (1e-12, 1e-16, 1e-18, math.ulp(0.0)):
        actual = module.entropic_count_value([0., 1.], [1, 1], eta)
        e = mp.mpf(eta)
        mass = (1 + mp.exp(-e)) / 2
        value = -mp.log(mass) / e
        tilted = [1 / (2 * mass), mp.exp(-e) / (2 * mass)]
        gradient = [(mp.mpf('.5') - x) / e for x in tilted]
        laws.append({"eta": eta, "payoffs": [0., 1.], "counts": [1, 1], "actual": actual,
                     "reference_value": mp.nstr(value, 90), "reference_logit_gradient": [mp.nstr(x, 90) for x in gradient],
                     "value_absolute_error": float(abs(mp.mpf(actual["value"]) - value)),
                     "logit_gradient_max_error": float(max(abs(mp.mpf(a) - b) for a, b in zip(actual["d_value_d_logit"], gradient))),
                     "computed_logit_gradient_sum": math.fsum(actual["d_value_d_logit"])})
    for name, parameters, q in (
        ("representable_rho_derivative_overflow", (1e308, 0, .5, 0), 1e308),
        ("inverse_derivative_denominator_overflow", (1, 0, 1e308, 1e308), 0.),
        ("large_b_residual_scaling", (1, 0, 0, 1e16), 1e16)):
        driver = module.Driver(*parameters)
        actual = driver.solve(q)
        h, c, rho, gamma = map(mp.mpf, parameters)
        a, b, d = 1 + h * rho, h * gamma, mp.mpf(q) + h * c
        low, high = (d - b) / a, (d + b) / a
        if not d or not b:
            low = high = d / a
        for _ in range(420):
            middle = (low + high) / 2
            if a * middle + b * mp.tanh(middle) < d:
                low = middle
            else:
                high = middle
        value = (low + high) / 2
        slope = a + b / mp.cosh(value) ** 2
        exact = {"value": value, "d_value_d_continuation_ce": 1 / slope, "d_value_d_c": h / slope,
                 "d_value_d_rho": -h * value / slope, "d_value_d_gamma": -h * mp.tanh(value) / slope}
        roots.append({"name": name, "driver": driver.__dict__, "q": q, "actual": safe(actual),
                      "reference": {key: mp.nstr(x, 90) for key, x in exact.items()},
                      "root_absolute_error": float(abs(mp.mpf(actual["value"]) - value))})
    driver = module.Driver(0, 0, 0, 0)
    a = module.Action("uncertain_0_or_1", driver, (module.Outcome(1, 0, 0.), module.Outcome(1, 0, 1.)))
    b = module.Action("sure_quarter", driver, (module.Outcome(1, 0, .25),))
    plan = module.plan([[(a, b)]], [0.], eta=math.ulp(0.0))
    qualification = json.loads((source / "QUALIFICATION.json").read_text())
    matches = {name: sha(source / name) == value for name, value in qualification["source_sha256"].items()}
    assert all(matches.values())
    report = {"schema": "hepta.ndu.recursive-domain-review.v1", "source_sha256": {name: sha(source / name) for name in
              ("recursive_driver.py", "qualify_recursive_driver.py", "THEORY_ZH.md", "QUALIFICATION.json")},
              "review_script_sha256": sha(Path(__file__)), "existing_qualification_source_match": matches,
              "reference_decimal_precision": 420, "entropic_small_eta_cases": laws, "driver_cases": roots,
              "two_action_policy": {"actual": plan, "reference_optimal_action": 0,
                                    "reference_root_value": laws[-1]["reference_value"], "chosen_action_true_value": ".25"},
              "scope": "Seven small original-source synthetic cases and one two-action policy; no real data, no HIA, no full-qualification rerun. Original source and qualification preserved."}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + '\n')
    print(json.dumps({"output": str(output), "policy": plan["policy"], "source_sha256": report["source_sha256"]["recursive_driver.py"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.source, args.output)
