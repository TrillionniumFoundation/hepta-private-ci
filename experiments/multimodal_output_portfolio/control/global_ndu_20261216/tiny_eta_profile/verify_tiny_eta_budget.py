"""Predeclared stdlib engineering gate; no RNG, models, Torch, or cloud work."""
import argparse
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback
import types

PLANNER_BLOB = "be3b93ef238afcb1c0884ff87d176125ea1b4579"
FIXTURES_BLOB = "6b4297e24d476b23f64409e8e7df46ea516fed95"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def decode(value):
    if isinstance(value, dict):
        if set(value) == {"$decimal"}:
            return D(value["$decimal"])
        if set(value) == {"$fraction"}:
            return F(value["$fraction"])
        if set(value) == {"$float"}:
            return float(value["$float"])
        return {key: decode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [decode(item) for item in value]
    return value


def equal_fraction(actual, expected):
    if expected is None:
        assert actual is None
    else:
        assert actual is not None and F(actual["fraction"]) == F(expected)


def valid_case(planner, case):
    result = planner.plan_mean_surrogate(**decode(case["input"]))
    expected = case["expected"]
    assert result["value"]["admissible"] is expected["value"]
    assert result["target_eta_is_exactly_zero"] is expected["eta_zero"]
    assert result["gradient"]["status"] == expected["gradient_status"]
    assert result["bounds_verified_by_planner"] is False
    assert result["training_or_policy_improvement_guaranteed"] is False
    for key, actual in (
        ("bias", result["value"]["one_sided_risk_bias_bound"]),
        ("remaining_value", result["value"]["remaining_budget"]),
        ("gradient_bias", result["gradient"].get("bias_bound")),
        ("gradient_total", result["gradient"].get("total_error_bound")),
        ("regret_bound", None if result["policy_regret"] is None
         else result["policy_regret"]["ce_regret_bound"]),
    ):
        if key in expected:
            equal_fraction(actual, expected[key])
    if "gradient_admissible" in expected:
        assert result["gradient"]["admissible"] is expected["gradient_admissible"]
    if "missing" in expected:
        assert result["gradient"]["missing_contract"] == expected["missing"]
    return {"input": case["input"], "expected": expected, "result": result}


def invalid_case(planner, case):
    expected = {"ValueError": ValueError, "TypeError": TypeError}[case["exception"]]
    arguments = decode(case["input"])
    if case["name"] == "binary_float_underflowed_eta":
        assert type(arguments["eta"]) is float and arguments["eta"] == 0.0
    try:
        planner.plan_mean_surrogate(**arguments)
    except expected as error:
        return {"expected_exception": case["exception"],
                "observed_exception": type(error).__name__, "message": str(error),
                "eta_input_type": type(arguments["eta"]).__name__,
                "eta_input_repr": repr(arguments["eta"])}
    raise AssertionError("declared invalid input was accepted or had the wrong exception")


def tiny_rademacher(case):
    eta = F(case["eta"])
    lower, upper = eta / 2 - eta**3 / 12, eta / 2
    assert lower > F(case["strict_value_tolerance"])
    assert upper == F(case["bias_upper"]) and lower <= upper
    return {"eta_exact": str(eta), "positive_ce_bias_lower": str(lower),
            "positive_ce_bias_upper": str(upper),
            "strict_tolerance": case["strict_value_tolerance"],
            "lower_exceeds_tolerance": True,
            "justification": "tanh(x)<=x and tanh(x)>=x-x^3/3, integrated from zero",
            "actual_ce_formula": "-log(cosh(eta))/eta", "mean": "0"}


def finite_rademacher(case):
    rows = []
    eta = F(case["eta"])
    for precision in case["decimal_precisions"]:
        with localcontext() as context:
            context.prec = precision
            x = D(eta.numerator) / D(eta.denominator)
            risk = ((x.exp() + (-x).exp()) / 2).ln() / x
            lo, hi = (D(value) for value in case["expected_bias_between"])
            lower = F(case["taylor_lower"])
            upper = F(case["hoeffding_upper"])
            assert lo < risk < hi
            assert D(lower.numerator) / D(lower.denominator) <= risk
            assert risk <= D(upper.numerator) / D(upper.denominator)
            rows.append({"precision": precision, "ce": str(-risk), "risk_bias": str(risk)})
    with localcontext() as context:
        context.prec = 150
        residual = abs(D(rows[0]["risk_bias"]) - D(rows[1]["risk_bias"]))
        assert residual < D("1e-70")
    return {"eta": case["eta"], "rows": rows, "cross_precision_difference": str(residual),
            "bias_lower": case["taylor_lower"], "bias_upper": case["hoeffding_upper"]}


def policy_regret(case):
    with localcontext() as context:
        context.prec = 120
        eta = F(case["eta"])
        x = D(eta.numerator) / D(eta.denominator)
        fair_ce = -((x.exp() + (-x).exp()) / 2).ln() / x
        constant_ce = -D(1) / 10
        regret = constant_ce - fair_ce
        low, high = (D(value) for value in case["expected_ce_regret_between"])
        bound = F(case["one_sided_bound"])
        assert fair_ce < constant_ce and low < regret < high
        assert regret <= D(bound.numerator) / D(bound.denominator)
        assert F(case["mean_suboptimality"]) == 0 and F(case["one_sided_bound"]) == F(1, 4)
        return {"policy_class": case["policies"], "mean_optimizer": case["mean_optimizer"],
                "ce_optimizer": case["ce_optimizer"], "fair_ce": str(fair_ce),
                "constant_ce": str(constant_ce), "ce_regret": str(regret),
                "mean_suboptimality": "0", "one_sided_ce_regret_bound": str(bound),
                "bound_is_one_risk_bias_not_two": True}


def gradient_counterexample(case):
    eta, k = F(case["eta"]), F(case["K"])
    x = eta / 2
    lower, upper = k / 2 * (x - x**3 / 3), k / 2 * x
    assert F(case["path_l2_at_zero"]) == k / 2 and F(case["joint_score_l2"]) == 0
    assert lower > F("0.24") and upper == F(1, 4)
    assert eta / 2 < F("1e-12")
    return {"source": case, "absolute_ce_gradient_lower": str(lower),
            "absolute_ce_gradient_upper": str(upper), "mean_gradient": "0",
            "value_bias_upper": str(eta / 2),
            "scope": "analytic exact-rational inequalities, not a sampled gradient"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--planner", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("preserve the earlier result")
    raw = args.planner.read_bytes()
    fixture_raw = args.fixtures.read_bytes()
    if identity(raw)["git_blob"] != PLANNER_BLOB or identity(fixture_raw)["git_blob"] != FIXTURES_BLOB:
        raise RuntimeError("predeclared source identity mismatch")
    fixtures = json.loads(fixture_raw)
    assert fixtures["planner_git_blob"] == PLANNER_BLOB
    planner = types.ModuleType("frozen_tiny_eta_budget")
    exec(compile(raw, str(args.planner), "exec"), planner.__dict__)
    started = time.perf_counter()
    own_path = Path(__file__)
    paths = [args.planner, args.fixtures, own_path]
    before = {args.planner.name: identity(raw), args.fixtures.name: identity(fixture_raw),
              own_path.name: identity(own_path.read_bytes())}
    report = {"schema": "hepta-tiny-eta-budget-engineering-result-v1",
              "scope": "exact budget algebra and fixed analytic examples",
              "python": platform.python_version(), "source_before": before,
              "cases": [], "complete": False, "passed": False, "training_updates": 0,
              "random_draws": 0, "torch_imported": False, "scientific_trial": False}
    def save():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    def capture(name, function):
        try:
            result = function()
            report["cases"].append({"name": name, "status": "passed", "details": result})
        except Exception as error:
            report["cases"].append({"name": name, "status": "failed",
                "exception_type": type(error).__name__, "message": str(error),
                "traceback": traceback.format_exc()})
            save()
    save()
    for case in fixtures["valid_cases"]:
        capture(case["name"], lambda case=case: valid_case(planner, case))
    save()
    for case in fixtures["invalid_cases"]:
        capture(case["name"], lambda case=case: invalid_case(planner, case))
    save()
    analytic = fixtures["analytic_cases"]
    capture("tiny_rademacher_strict_failure", lambda: tiny_rademacher(analytic["tiny_symmetric_rademacher"]))
    capture("finite_rademacher", lambda: finite_rademacher(analytic["finite_symmetric_rademacher"]))
    capture("one_sided_policy_regret", lambda: policy_regret(analytic["one_sided_policy_regret"]))
    capture("gradient_value_separation", lambda: gradient_counterexample(analytic["gradient_counterexample"]))
    after = {path.name: identity(path.read_bytes()) for path in paths}
    report.update({"complete": True, "source_after": after, "source_unchanged": before == after,
                   "wall_seconds": time.perf_counter() - started,
                   "case_count": len(report["cases"]),
                   "passed": before == after and len(report["cases"]) == 40
                   and all(case["status"] == "passed" for case in report["cases"])})
    save()
    print(json.dumps({key: report[key] for key in ("complete", "passed", "case_count", "wall_seconds")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
