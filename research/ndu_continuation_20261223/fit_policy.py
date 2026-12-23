"""Observable continuation fitting with disjoint child/root training tasks.

The generator stays frozen. External outcomes label training rows only. Root
labels evaluate the frozen observable child, never a hidden-target maximum.
"""
import numpy as np

BASE, TEXT, IMAGE = 5792, 3200, 4928
FEE = 0.05 / 10000
ROUTES = ("", "T", "TI", "I", "IT")


def response_diagnostics(prediction, targets, weights):
    """Errors against observed training/validation responses, not uniform bounds."""
    w = np.asarray(weights, dtype=np.float64).reshape(-1)
    w = w / w.sum()
    p = np.asarray(prediction, dtype=np.float64).reshape(len(w), -1)
    y = np.asarray(targets, dtype=np.float64).reshape(len(w), -1)
    residual = p - y
    return dict(weighted_mse=w @ (residual ** 2),
                weighted_mae=w @ np.abs(residual),
                target_min=y.min(0), target_max=y.max(0),
                effective_weight_count=float(1 / (w @ w)),
                row_count=len(w),
                interpretation="node-weighted observed-response errors; nodes within an image are dependent")


def regression_design(features, weights, token_conditioned=False):
    x = np.asarray(features, dtype=np.float64).reshape(-1, features.shape[-1])
    w = np.asarray(weights, dtype=np.float64).reshape(-1)
    if len(x) != len(w) or not np.isfinite(x).all() or not np.isfinite(w).all():
        raise ValueError("Invalid regression rows")
    if (w < 0).any() or not w.sum() > 0:
        raise ValueError("Invalid state probabilities")
    if token_conditioned:
        code = x[:, 16:26]
        if code.shape[1] != 10 or not np.isin(code, [0, 1]).all() or not (code.sum(1) == 1).all():
            raise ValueError("Conditional heads require the observed token one-hot")
        tokens = code.argmax(1)
        groups = []
        for token in range(10):
            indices = np.flatnonzero(tokens == token)
            if not len(indices) or not w[indices].sum() > 0:
                raise ValueError("Missing training support for a token-conditioned head")
            groups.append(dict(indices=indices, design=regression_design(x[indices], w[indices])))
        return dict(groups=groups, row_count=len(w))
    w = w / w.sum()
    mean = w @ x
    centered = x - mean
    scale = np.maximum(np.sqrt(w @ (centered ** 2)), 1e-6)
    z = centered / scale
    gram = z.T @ (w[:, None] * z)
    return dict(z=z, w=w, mean=mean, scale=scale, gram=gram)


def fit_head(design, targets, ridge):
    if not np.isfinite(ridge) or ridge <= 0:
        raise ValueError("Ridge must be finite and positive")
    if "groups" in design:
        y = np.asarray(targets, dtype=np.float64).reshape(design["row_count"], -1)
        heads = [fit_head(group["design"], y[group["indices"]], ridge)
                 for group in design["groups"]]
        return dict(family="token-conditioned", weight=np.stack([h["weight"] for h in heads]),
                    bias=np.stack([h["bias"] for h in heads]),
                    token_diagnostics=[{k: v for k, v in h.items() if k not in ("weight", "bias")}
                                       for h in heads])
    y = np.asarray(targets, dtype=np.float64).reshape(len(design["w"]), -1)
    if not np.isfinite(y).all():
        raise ValueError("Nonfinite training target")
    mean_y = design["w"] @ y
    rhs = design["z"].T @ (design["w"][:, None] * (y - mean_y))
    matrix = design["gram"] + ridge * np.eye(len(design["scale"]))
    standardized = np.linalg.solve(matrix, rhs)
    weight = standardized / design["scale"][:, None]
    bias = mean_y - design["mean"] @ weight
    return dict(weight=weight, bias=bias, normal_equation_residual=float(
        np.max(np.abs(matrix @ standardized - rhs))),
        regularized_condition_number=float(np.linalg.cond(matrix)),
        training_response_diagnostics=response_diagnostics(
            design["z"] @ standardized + mean_y, y, design["w"]))


def predict(head, features):
    x, weight, bias = np.asarray(features), np.asarray(head["weight"]), np.asarray(head["bias"])
    if weight.ndim == 2:
        return x @ weight + bias
    if weight.ndim != 3 or weight.shape[0] != 10 or bias.shape != (10, weight.shape[-1]):
        raise ValueError("Invalid conditional coefficient bank")
    flat = x.reshape(-1, x.shape[-1])
    tokens = flat[:, 16:26].argmax(1)
    result = np.empty((len(flat), weight.shape[-1]), dtype=np.float64)
    for token in range(10):
        rows = tokens == token
        result[rows] = flat[rows] @ weight[token] + bias[token]
    return result.reshape(x.shape[:-1] + (weight.shape[-1],))


def child_choices(policy, tree):
    after_t = predict(policy["after_t"], tree["features_after_t"])[..., 0] > policy["margin"]
    after_i = predict(policy["after_i"], tree["features_after_i"])[..., 0] > policy["margin"]
    return after_t, after_i


def root_choices(policy, tree):
    gain = predict(policy["root"], tree["features_root"])
    scored = np.concatenate((np.zeros(gain.shape[:-1] + (1,)), gain - policy["margin"]), -1)
    return np.argmax(scored, axis=-1)  # exact ties: STOP, then T, then I


def child_targets(tree, rewards):
    return (rewards["q_ti"] - rewards["q0"][:, None, :] - FEE * IMAGE,
            (tree["p_it"] * rewards["q_it"]).sum(-1) - rewards["q_i"] - FEE * TEXT)


def root_targets(policy, tree, rewards):
    do_i, do_t = child_choices(policy, tree)
    gain_i, gain_t = child_targets(tree, rewards)
    after_t = rewards["q0"][:, None, :] + do_i * gain_i
    after_i = rewards["q_i"] + do_t * gain_t
    q_t = (tree["p_t"] * after_t).sum(-1) - FEE * (TEXT + policy["width"])
    q_i = after_i - FEE * (IMAGE + policy["width"])
    return np.stack((q_t - rewards["q0"], q_i - rewards["q0"]), -1)


def fit_candidates(child_tree, child_rewards, root_tree, root_rewards, width,
                   ridges=(1e-4, 1e-2, 1.0), margins=(0.0, 0.005, 0.02),
                   token_conditioned=False):
    """Train-subset outcomes only; selection happens elsewhere."""
    weights_t = child_tree["p0"][..., None] * child_tree["p_t"]
    design_t = regression_design(child_tree["features_after_t"], weights_t, token_conditioned)
    design_i = regression_design(child_tree["features_after_i"], child_tree["p0"], token_conditioned)
    design_root = regression_design(root_tree["features_root"], root_tree["p0"], token_conditioned)
    target_t, target_i = child_targets(child_tree, child_rewards)
    result = []
    for ridge in ridges:
        head_t, head_i = fit_head(design_t, target_t, ridge), fit_head(design_i, target_i, ridge)
        for margin in margins:
            policy = dict(width=width, ridge=ridge, margin=margin, after_t=head_t, after_i=head_i)
            targets = root_targets(policy, root_tree, root_rewards)
            policy["root"] = fit_head(design_root, targets, ridge)
            result.append(policy)
    return result


def route_laws(tree, policy=None, static_route=None):
    """Exact 320-leaf law, charging dense-linear control MACs."""
    p0, pt, pit = tree["p0"], tree["p_t"], tree["p_it"]
    if (policy is None) == (static_route is None):
        raise ValueError("Choose exactly one policy or static route")
    if static_route is not None:
        if static_route not in ROUTES:
            raise ValueError("Unknown route")
        mass = {"": p0, "T": p0[..., None] * pt, "TI": p0[..., None] * pt,
                "I": p0, "IT": p0[..., None] * pit}
        cost = BASE + TEXT * ("T" in static_route) + IMAGE * ("I" in static_route)
        return {static_route: (mass[static_route], cost)}
    choices = root_choices(policy, tree)
    do_i, do_t = child_choices(policy, tree)
    first_t = p0[..., None] * (choices == 1)[..., None] * pt
    first_i = p0 * (choices == 2)
    cost = BASE + 2 * policy["width"]
    return {"": (p0 * (choices == 0), cost),
            "T": (first_t * ~do_i, cost + TEXT + policy["width"]),
            "TI": (first_t * do_i, cost + TEXT + policy["width"] + IMAGE),
            "I": (first_i * ~do_t, cost + IMAGE + policy["width"]),
            "IT": ((first_i * do_t)[..., None] * pit,
                   cost + IMAGE + policy["width"] + TEXT)}


def metrics(tree, rewards, target, label, policy=None, static_route=None):
    """Scoring only: labels never reach route_laws or policy heads."""
    laws = route_laws(tree, policy, static_route)
    n = len(label)
    quality, accuracy, mse, macs = (np.zeros(n) for _ in range(4))
    route_mass = {}
    pixel_weights = 1 + 3 * target
    denom = pixel_weights.sum(-1)

    def error(image):
        dims = image.ndim - 2
        truth = target.reshape((n,) + (1,) * dims + (64,))
        w = pixel_weights.reshape((n,) + (1,) * dims + (64,))
        return (((image - truth) ** 2) * w).sum(-1) / denom.reshape((n,) + (1,) * dims)

    e0, ei, eti = error(tree["image0"]), error(tree["image_i"]), error(tree["image_ti"])
    correct = (np.arange(10)[None, :] == label[:, None]).astype(float)
    q = {"": rewards["q0"], "T": rewards["q0"][:, None, :],
         "TI": rewards["q_ti"], "I": rewards["q_i"], "IT": rewards["q_it"]}
    er = {"": e0[:, None], "T": e0[:, None, None], "TI": eti,
          "I": ei, "IT": ei[..., None]}
    cr = {"": correct, "T": correct[:, None, :], "TI": correct[:, None, :],
          "I": correct, "IT": correct[:, None, :]}
    for route, (mass, cost) in laws.items():
        axes = tuple(range(1, mass.ndim))
        route_mass[route] = mass.sum(axes)
        quality += (mass * q[route]).sum(axes)
        accuracy += (mass * cr[route]).sum(axes)
        mse += (mass * er[route]).sum(axes)
        macs += route_mass[route] * cost
    if np.max(np.abs(sum(route_mass.values()) - 1)) > 2e-6 or (macs > 18000).any():
        raise ArithmeticError("Invalid probability or resource accounting")
    rows = dict(utility=quality - FEE * macs, quality=quality,
                accuracy=accuracy, pixel_error=mse, macs=macs)
    means = {k: float(v.mean()) for k, v in rows.items()}
    means["routes"] = {k or "STOP": float(v.mean()) for k, v in route_mass.items()}
    return rows, means
