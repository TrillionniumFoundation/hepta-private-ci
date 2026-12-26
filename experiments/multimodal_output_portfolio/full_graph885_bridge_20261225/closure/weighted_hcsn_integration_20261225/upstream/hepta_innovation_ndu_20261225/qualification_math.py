"""Predeclared local implicit/floor checks; no models or private media are read."""
import numpy as np
from types import SimpleNamespace
import innovation_core as core
import innovation_driver as driver
from innovation_dependencies import kernel, model
from innovation_objective import actor_pullback

STEPS = (2e-5, 1e-5)


def local_driver():
    children = np.array([[.2, .8], [-.3, .4], [.6, .6], [-.4, -.1]])
    features = np.linspace(-.8, .8, 32).reshape(4, 8)
    bar = np.array([1., -.2, .3, .7])
    step = driver.implicit_pair(children, features)
    children_bar, features_bar = driver.pullback(step, bar)
    checks = []
    for name, value, gradient in (("children", children, children_bar), ("features", features, features_bar)):
        for index in np.ndindex(value.shape):
            for h in STEPS:
                plus, minus = value.copy(), value.copy()
                plus[index] += h
                minus[index] -= h
                if name == "children":
                    yp, ym = driver.implicit_pair(plus, features).value, driver.implicit_pair(minus, features).value
                else:
                    yp, ym = driver.implicit_pair(children, plus).value, driver.implicit_pair(children, minus).value
                finite = float(bar @ (yp-ym)/(2*h))
                analytic = float(gradient[index])
                error = abs(finite-analytic)/(1+abs(finite)+abs(analytic))
                checks.append({"block": name, "index": list(index), "h": h,
                               "analytic": analytic, "central": finite, "scaled_error": error})
    if max(c["scaled_error"] for c in checks) > 3e-8:
        raise AssertionError("local implicit driver VJP differs from directional derivatives")
    if np.max(np.abs(step.child_derivatives.sum(axis=1)-1/step.denominator)) > 3e-15:
        raise AssertionError("conditional derivative contraction identity differs")
    zeros = np.zeros((1, 8))
    risky = driver.implicit_pair(np.array([[.2, .8]]), zeros).value[0]
    flat = driver.implicit_pair(np.array([[.5, .5]]), zeros).value[0]
    shifted = driver.implicit_pair(np.array([[.3, .9]]), zeros).value[0]
    if not (risky < flat and abs(shifted-risky-.1) > 1e-4):
        raise AssertionError("non-entropic physical-risk and cash-translation counterexamples lost")
    bumped = children.copy()
    bumped[:, 1] += .1
    monotone_gain = driver.implicit_pair(bumped, features).value-step.value
    if np.any(monotone_gain <= 0) or np.any(monotone_gain > .1/1.05+1e-14):
        raise AssertionError("fixed-current-state monotonicity or contraction failed")
    if np.linalg.norm(features_bar) <= 1e-5:
        raise AssertionError("the frozen preference-state path was not exercised")
    return {"comparisons": checks, "risky_value": float(risky), "same_mean_constant_value": float(flat),
            "cash_translation_defect": float(shifted-risky-.1), "L_z": float(driver.L_Z),
            "maximum_implicit_residual": float(np.max(np.abs(step.residual))),
            "preference_feature_cotangent_norm": float(np.linalg.norm(features_bar))}


def floor_actor():
    logits = np.array([[.4, -.3, .1], [-.2, .5, .8], [.7, .1, -.5]])
    values = np.array([[.1, .4, .8], [-.2, .3, .1], [.6, .2, -.1]])
    bar = np.array([-.3, -.2, -.5])

    def evaluate(current):
        _, soft = model.log_softmax(current)
        policy = core.FLOOR+core.SOFT_MASS*soft
        value, posterior, _ = kernel.entropic(np.log(policy), values, core.ETA)
        node = SimpleNamespace(path=(), actor_logits=current, soft_policy=soft, policy=policy)
        return value, posterior, node

    value, posterior, node = evaluate(logits)
    analytic = actor_pullback(node, posterior, bar)
    checks = []
    for index in np.ndindex(logits.shape):
        for h in STEPS:
            plus, minus = logits.copy(), logits.copy()
            plus[index] += h
            minus[index] -= h
            finite = float(bar @ (evaluate(plus)[0]-evaluate(minus)[0])/(2*h))
            error = abs(finite-analytic[index])/(1+abs(finite)+abs(analytic[index]))
            checks.append({"index": list(index), "h": h, "analytic": float(analytic[index]),
                           "central": finite, "scaled_error": float(error)})
    wrong = bar[:, None]*(node.policy-posterior)/core.ETA
    if max(c["scaled_error"] for c in checks) > 3e-8 or np.linalg.norm(wrong-analytic) < 1e-4:
        raise AssertionError("floor actor pullback or its negative control is not discriminating")
    vertices = core.FLOOR+core.SOFT_MASS*np.eye(3)
    risks = [kernel.entropic(np.broadcast_to(np.log(p), values.shape), values, core.ETA)[0]
             for p in vertices]
    best_vertex = np.max(risks, axis=0)
    if np.any(value > best_vertex+1e-14):
        raise AssertionError("floor simplex vertex value bound failed")
    return {"comparisons": checks, "wrong_unfloored_score_error_norm": float(np.linalg.norm(wrong-analytic)),
            "floor_vertex_upper_bound": best_vertex.tolist(), "shared_softmax_value": value.tolist()}


def verify():
    driver_result, actor_result = local_driver(), floor_actor()
    rejected = 0
    for action in (lambda: kernel.credit_product(1e-200, 1e-200),
                   lambda: driver.implicit_pair(np.array([[np.nan, .2]]), np.zeros((1, 8)))):
        try:
            action()
        except (FloatingPointError, ValueError):
            rejected += 1
        else:
            raise AssertionError("a fixed invalid primitive input was silently accepted")
    return {"driver": driver_result, "floor_actor": actor_result,
            "central_comparisons": 98, "rejections": rejected}
