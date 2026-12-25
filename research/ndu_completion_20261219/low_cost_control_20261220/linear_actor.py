"""Exact affine-NDU occupancy gradient for a small dynamic control policy."""

import numpy as np
from frozen_generator import ACTOR_MACS, BASE_MACS, TEXT_MACS, IMAGE_MACS, FEE, softmax

ARMS = ("confidence", "state", "blind")


def visible_features(tree, arm):
    if arm not in ARMS:
        raise ValueError("Unknown actor arm")
    out = []
    for key in ("x0", "xt", "xi"):
        x = tree[key].copy()
        if arm != "confidence":
            x[..., 93:] = 0
        if arm == "blind":
            x[..., :90] = 0
        out.append(x)
    return out


def action_probabilities(features, parameters, greedy=False):
    weight, bias = parameters
    if weight.shape != (96, 3) or bias.shape != (3,):
        raise ValueError("Expected a 96 by 3 linear policy")
    result = []
    for x, legal in zip(features, ([1, 1, 1], [1, 0, 1], [1, 1, 0])):
        scores = x @ weight + bias
        scores[..., np.logical_not(legal)] = -np.inf
        p = softmax(scores)
        result.append(np.eye(3)[p.argmax(-1)] if greedy else p)
    return result


def value_and_gradient(tree, rewards, features, parameters, actor_macs=ACTOR_MACS):
    """Differentiate probabilities on every visited decision; generators frozen.

    Leaf payoffs can use training targets. No target-conditioned maximization
    enters continuation; it uses the same public-information policy.
    """
    p0, pt, pi = action_probabilities(features, parameters)
    both = FEE * (BASE_MACS + TEXT_MACS + IMAGE_MACS + 2 * actor_macs)
    qt = np.stack((rewards["gt"] - FEE * (BASE_MACS + TEXT_MACS + 2 * actor_macs),
                   np.zeros_like(rewards["gt"]), rewards["gti"] - both), -1)
    vt = (pt * qt).sum(-1)
    qi = np.stack((rewards["gi"] - FEE * (BASE_MACS + IMAGE_MACS + 2 * actor_macs),
                   (tree["pit"] * (rewards["git"] - both)).sum(-1),
                   np.zeros_like(rewards["gi"])), -1)
    vi = (pi * qi).sum(-1)
    q0 = np.stack((rewards["g0"] - FEE * (BASE_MACS + actor_macs),
                   (tree["pt"] * vt).sum(-1), vi), -1)
    v0 = (p0 * q0).sum(-1)
    value = (tree["p0"] * v0).sum(-1)
    occupancy0 = tree["p0"]
    occupancyt = (tree["p0"] * p0[..., 1])[..., None] * tree["pt"]
    occupancyi = tree["p0"] * p0[..., 2]
    gradients = [d[..., None] * p * (q - v[..., None]) / len(value)
                 for d, p, q, v in ((occupancy0, p0, q0, v0),
                                    (occupancyt, pt, qt, vt),
                                    (occupancyi, pi, qi, vi))]
    dw = sum(x.reshape(-1, 96).T @ g.reshape(-1, 3)
             for x, g in zip(features, gradients))
    db = sum(g.reshape(-1, 3).sum(0) for g in gradients)
    return value, (dw, db)


def terminal_mass(tree, probabilities):
    p0, pt, pi = probabilities
    n = len(p0)
    root = tree["p0"]
    text = (root * p0[..., 1])[..., None] * tree["pt"]
    image = root * p0[..., 2]
    parts = (root * p0[..., 0], (text * pt[..., 0]).reshape(n, 100),
             (text * pt[..., 2]).reshape(n, 100), image * pi[..., 0],
             (image[..., None] * pi[..., 1, None] * tree["pit"]).reshape(n, 100))
    mass = np.concatenate(parts, 1)
    if not np.allclose(mass.sum(-1), 1, atol=2e-14, rtol=0):
        raise ArithmeticError("Terminal probability is not normalized")
    return mass


def route_macs(actor_macs):
    return np.repeat([BASE_MACS + actor_macs,
                      BASE_MACS + TEXT_MACS + 2 * actor_macs,
                      BASE_MACS + TEXT_MACS + IMAGE_MACS + 2 * actor_macs,
                      BASE_MACS + IMAGE_MACS + 2 * actor_macs,
                      BASE_MACS + TEXT_MACS + IMAGE_MACS + 2 * actor_macs],
                     [10, 100, 100, 10, 100])


def fit(tree, rewards, arm, seed, steps=600, batch_size=64, learning_rate=0.03):
    features = visible_features(tree, arm)
    rng = np.random.default_rng(seed + 700000)
    parameters = [rng.normal(0, 0.001, (96, 3)), np.zeros(3)]
    first = [np.zeros_like(p) for p in parameters]
    second = [np.zeros_like(p) for p in parameters]
    batches = np.random.default_rng(seed + 800000).integers(
        len(tree["p0"]), size=(steps, batch_size))
    records = []
    for step, indices in enumerate(batches, 1):
        local = {k: v[indices] for k, v in tree.items() if k in ("p0", "pt", "pit")}
        reward = {k: v[indices] for k, v in rewards.items()}
        value, gradient = value_and_gradient(local, reward, [x[indices] for x in features], parameters)
        for j, grad in enumerate(gradient):
            if not np.isfinite(grad).all():
                raise FloatingPointError("Nonfinite gradient")
            first[j] = 0.9 * first[j] + 0.1 * grad
            second[j] = 0.999 * second[j] + 0.001 * grad ** 2
            parameters[j] += learning_rate * (first[j] / (1 - 0.9 ** step)) / (
                np.sqrt(second[j] / (1 - 0.999 ** step)) + 1e-8)
        records.append(dict(step=step, utility_before_update=float(value.mean()),
                            gradient_norm=float(np.sqrt(sum((g ** 2).sum() for g in gradient)))))
    return parameters, records, batches
