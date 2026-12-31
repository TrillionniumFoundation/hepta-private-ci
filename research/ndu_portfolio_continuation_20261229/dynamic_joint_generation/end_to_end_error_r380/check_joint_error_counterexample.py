"""One frozen joint-law counterexample; exact moments and squared brackets only.
No decoder/model, F evaluator, sqrt/isqrt, H solve, sampling, or provider.
This source has not been imported or executed by its author.
"""
from fractions import Fraction as Q
import json
import sys
import traceback

CHECKS = []


def enc(x):
    if isinstance(x, Q):
        return [str(x.numerator), str(x.denominator)]
    if isinstance(x, (list, tuple)):
        return [enc(y) for y in x]
    if isinstance(x, dict):
        return {k: enc(v) for k, v in x.items()}
    return x


def equal(name, actual, expected):
    row = dict(name=name, actual=enc(actual), expected=enc(expected),
               passed=actual == expected)
    CHECKS.append(row)
    if not row["passed"]:
        raise AssertionError(name)


def positive(name, value):
    row = dict(name=name, actual=enc(value), predicate="strictly_positive",
               passed=value > 0)
    CHECKS.append(row)
    if not row["passed"]:
        raise AssertionError(name)


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), Q(0))


def check():
    # p(t)=p0+t*dp, phat(t)=p(1-t), 0<=t<=1.
    p0 = tuple(Q(x, 8) for x in (1, 3, 3, 1))
    dp = tuple(Q(x, 4) for x in (1, -1, -1, 1))
    p1 = tuple(a + d for a, d in zip(p0, dp))
    hat0, dhat = p1, tuple(-d for d in dp)
    y = (Q(0), Q(-1, 2), Q(-1, 2), Q(-1))
    beta, delta, rho, lambda_h = Q(1, 4), Q(1), Q(1), Q(0)
    equal("p1", p1, tuple(Q(x, 8) for x in (3, 1, 1, 3)))
    equal("probability_intercept", sum(p0), Q(1))
    equal("probability_derivative", sum(dp), Q(0))
    equal("all_t_positive_support_by_affine_endpoints",
          [min(p0[i], p1[i]) for i in range(4)], [Q(1, 8)] * 4)
    for label, indices in (("first", (2, 3)), ("second", (1, 3))):
        equal(label + "_true_marginal_intercept", sum(p0[i] for i in indices), Q(1, 2))
        equal(label + "_true_marginal_slope", sum(dp[i] for i in indices), Q(0))
        equal(label + "_nominal_marginal_intercept", sum(hat0[i] for i in indices), Q(1, 2))
        equal(label + "_nominal_marginal_slope", sum(dhat[i] for i in indices), Q(0))
    mu0, dmu = dot(p0, y), dot(dp, y)
    nu0, dnu = dot(p0, tuple(x * x for x in y)), dot(dp, tuple(x * x for x in y))
    equal("mean_intercept", mu0, Q(-1, 2))
    equal("mean_slope", dmu, Q(0))
    equal("second_moment_intercept", nu0, Q(5, 16))
    equal("second_moment_slope", dnu, Q(1, 8))
    var0, dvar, var2 = nu0 - mu0 * mu0, dnu - 2 * mu0 * dmu, -dmu * dmu
    equal("variance_intercept", var0, Q(1, 16))
    equal("variance_slope", dvar, Q(1, 8))
    equal("variance_quadratic_coefficient", var2, Q(0))
    equal("nominal_variance_intercept", dot(hat0, tuple(x * x for x in y)) - dot(hat0, y) ** 2, Q(3, 16))
    equal("nominal_variance_slope", dot(dhat, tuple(x * x for x in y)) - 2 * dot(hat0, y) * dot(dhat, y), Q(-1, 8))
    positive("true_variance_strictly_increases", dvar)
    positive("beta_positive", beta)
    positive("delta_positive", delta)
    equal("H_slope_original_profile_lambda_zero", 1 + delta * rho, Q(2))
    equal("lambda_H_zero", lambda_h, Q(0))
    equal("joint_TV_at_t0", sum(abs(a - b) for a, b in zip(p0, hat0)) / 2, Q(1, 2))
    positive("strict_common_monotonicity_margin", 1 - beta * (max(y) - min(y)))
    equal("uniform_density_lower_bound", 1 - beta, Q(3, 4))
    equal("uniform_q_coordinate_lower_bound", Q(1, 8) * (1 - beta), Q(3, 32))
    l17, u17, l19, u19 = Q(103, 25), Q(33, 8), Q(87, 20), Q(109, 25)
    for label, target, low, high in (("sqrt17", Q(17), l17, u17),
                                     ("sqrt19", Q(19), l19, u19)):
        positive(label + "_low_positive", low)
        positive(label + "_lower_square_margin", target - low * low)
        positive(label + "_upper_square_margin", high * high - target)
    regret_lower, regret_upper = (l19 - u17) / 32, (u19 - l17) / 32
    equal("regret_strict_lower", regret_lower, Q(9, 1280))
    equal("regret_strict_upper", regret_upper, Q(3, 400))
    positive("regret_lower_positive", regret_lower)
    positive("regret_bracket_order", regret_upper - regret_lower)
    return dict(
        original_profile=dict(beta=enc(beta), delta=enc(delta), rho=enc(rho),
                              lambda_H=enc(lambda_h), H="2u"),
        joint_law="p_t=(1+2t,3-2t,3-2t,1+2t)/8; phat_t=p_(1-t)",
        exact_value_formula="-1/8-sqrt(17+2t)/32",
        exact_regret_formula="(sqrt(19)-sqrt(17))/32",
        true_optimum_from_positive_variance_slope="t=0",
        nominal_optimum_from_negative_variance_slope="t=1",
        strict_regret_bracket=enc([regret_lower, regret_upper]),
        risk_evaluator_calls=0, H_solve_calls=0, sqrt_calls=0, isqrt_calls=0,
        model_calls=0, sampling_calls=0, provider_calls=0,
    )


if __name__ == "__main__":
    report = dict(schema="hepta.original-ndu-joint-error-counterexample.v1",
                  passed=False, checks=CHECKS, first_error=None)
    try:
        report["result"] = check()
        report["passed"] = True
    except BaseException as exc:
        report["first_error"] = dict(type=type(exc).__name__, message=str(exc)[:2048],
                                    traceback=traceback.format_exc()[-8192:])
    report["checks_completed"] = len(CHECKS)
    sys.stdout.write(json.dumps(report, sort_keys=True, allow_nan=False) + "\n")
    sys.stdout.flush()
    raise SystemExit(0 if report["passed"] else 1)
