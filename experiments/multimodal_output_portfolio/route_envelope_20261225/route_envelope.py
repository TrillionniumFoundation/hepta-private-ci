"""Fixed-generator empirical path ceilings; no training or model execution."""
import math
import numpy as np


def logsumexp(values, axis):
    maximum = np.max(values, axis=axis, keepdims=True)
    if not np.isfinite(maximum).all():
        raise ValueError("Each finite mixture needs positive mass")
    result = maximum + np.log(np.exp(values-maximum).sum(axis=axis, keepdims=True))
    return np.squeeze(result, axis=axis)


def logprob(probability):
    result = np.full(probability.shape, -np.inf)
    np.log(probability, out=result, where=probability > 0)
    return result


def root_ce(log_moment, eta):
    return float(-(logsumexp(log_moment, 0)-math.log(len(log_moment)))/eta)


def decompose(token_probability, quality_reward, path_probability, dynamic_work,
              static_work, *, eta, price, strong_static_ce=None):
    """Privileged paired-path upper bound for a fixed finite empirical law.

    Targets are already present in quality_reward. Returned routes are offline
    diagnostics and must never enter the deployable controller or selection.
    All actual terminal token atoms are integrated, not replaced by argmax.
    """
    token = np.asarray(token_probability, dtype=np.float64)
    quality = np.asarray(quality_reward, dtype=np.float64)
    policy = np.asarray(path_probability, dtype=np.float64)
    dynamic = np.asarray(dynamic_work, dtype=np.float64)
    fixed = np.asarray(static_work, dtype=np.float64)
    if (token.ndim != 3 or min(token.shape) < 1 or quality.shape != token.shape
            or policy.shape != token.shape[:2] or dynamic.shape != (token.shape[1],)
            or fixed.shape != dynamic.shape):
        raise ValueError("Expected complete context/path/token laws and path tariffs")
    if (type(eta) not in (int, float) or not math.isfinite(eta) or eta <= 0
            or type(price) not in (int, float) or not math.isfinite(price) or price < 0):
        raise ValueError("Positive finite risk and nonnegative finite price")
    if (any(not np.isfinite(a).all() for a in (token, quality, policy, dynamic, fixed))
            or np.any(token < 0) or np.any(policy < 0) or np.any(fixed < 0)
            or np.any(dynamic < fixed)
            or not np.allclose(token.sum(axis=2), 1, rtol=0, atol=2e-14)
            or not np.allclose(policy.sum(axis=1), 1, rtol=0, atol=2e-14)):
        raise ValueError("Finite normalized laws and ordered nonnegative tariffs")
    if (strong_static_ce is not None and
            (type(strong_static_ce) not in (int, float) or not math.isfinite(strong_static_ce))):
        raise ValueError("Finite strong static reference")
    log_quality = logsumexp(logprob(token)-eta*quality, 2)
    log_dynamic = log_quality+eta*price*dynamic[None, :]
    log_static = log_quality+eta*price*fixed[None, :]
    log_actual = logsumexp(logprob(policy)+log_dynamic, 1)
    oracle_route = np.argmin(log_dynamic, axis=1)
    oracle_moment = log_dynamic[np.arange(len(token)), oracle_route]
    dynamic_ce = np.asarray([root_ce(log_dynamic[:, j], eta) for j in range(token.shape[1])])
    static_ce = np.asarray([root_ce(log_static[:, j], eta) for j in range(token.shape[1])])
    oracle = root_ce(oracle_moment, eta)
    actual = root_ce(log_actual, eta)
    constant = float(dynamic_ce.max())
    static = float(static_ce.max())
    headroom, regret, overhead = oracle-constant, oracle-actual, static-constant
    if min(headroom, regret, overhead) < -2e-12:
        raise ArithmeticError("Empirical ceiling identity exceeded roundoff tolerance")
    if strong_static_ce is not None and strong_static_ce < static-2e-12:
        raise ValueError("Strong static union must include this generator's static routes")
    reference = static if strong_static_ce is None else float(strong_static_ce)
    model_gap = reference-static
    residual = (actual-reference)-(headroom-regret-overhead-model_gap)
    if abs(residual) > 2e-12:
        raise ArithmeticError("Four-term identity exceeded roundoff tolerance")
    # Route zero is Emit in the declared study; only strictly dearer routes
    # admit this scalar break-even diagnostic.
    delta_work = dynamic-dynamic[0]
    conditional_quality = -log_quality/eta
    dearer = delta_work > 0
    break_even = np.zeros(len(token), dtype=np.float64)
    if np.any(dearer):
        advantage = conditional_quality[:, dearer]-conditional_quality[:, :1]
        break_even = np.maximum(0., np.max(advantage/delta_work[dearer][None, :], axis=1))
    result = {
        "oracle_ce": oracle, "actual_controller_ce": actual,
        "same_generator_best_constant_dynamic_tariff_ce": constant,
        "same_generator_best_static_ce": static, "strong_static_ce": reference,
        "adaptation_headroom": headroom, "controller_regret_to_privileged_ceiling": regret,
        "actor_tariff_gap": overhead, "other_generator_static_gap": model_gap,
        "actual_minus_strong_static": actual-reference, "identity_residual": residual,
        "best_constant_dynamic_route": int(np.argmax(dynamic_ce)),
        "best_static_route": int(np.argmax(static_ce)),
        "privileged_route_counts": np.bincount(oracle_route, minlength=token.shape[1]).tolist(),
        "contexts_with_gross_quality_improvement_over_emit": int(np.count_nonzero(
            np.max(conditional_quality, axis=1) > conditional_quality[:, 0]+2e-12)),
        "contexts_where_emit_attains_ceiling_at_actual_price": int(np.count_nonzero(
            log_dynamic[:, 0] <= oracle_moment+2e-12)),
        "eta": eta, "price": price, "contexts": len(token),
        "target_informed_upper_bound_only": True,
        "oracle_search_cost_is_not_charged": True,
        "selection_or_controller_changed": False,
        "floating_point_identity_is_not_outward_rounded": True,
    }
    arrays = {"log_quality_moment": log_quality, "log_dynamic_moment": log_dynamic,
              "log_static_moment": log_static, "log_actual_moment": log_actual,
              "oracle_route": oracle_route, "dynamic_route_ce": dynamic_ce,
              "static_route_ce": static_ce, "emit_break_even_price": break_even}
    return result, arrays
