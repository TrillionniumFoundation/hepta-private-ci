"""Direct full-path moment fitting for the frozen joint-digits generator.

Labels enter offline leaf moments only. Exported policies retain the original
visible-feature, token-conditioned linear-head schema and dense MAC contract.
"""

from copy import deepcopy
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np
from scipy.optimize import minimize

HEADS = ("root", "after_t", "after_i")


@dataclass(frozen=True)
class MomentBatch:
    """Frozen empirical inputs and complete conditional terminal moment laws."""

    features: object
    p0: np.ndarray
    pt: np.ndarray
    terminal: object
    eta: float
    width: int
    groups: int
    maximum_path_macs: int


def _array(value, shape, name):
    result = np.array(value, dtype=np.float64, copy=True)
    if result.shape != shape or not np.isfinite(result).all():
        raise ValueError("Invalid finite array: " + name)
    result.setflags(write=False)
    return result


def prepare_batch(tree, rewards, *, eta=2.0, fee=0.000005,
                  base_macs=5792, text_macs=3200, image_macs=4928,
                  budget_macs=18000):
    """Make full-cost moments; root/after-I index i and after-T j are current tokens."""
    if not np.isfinite(eta) or eta <= 0 or not np.isfinite(fee) or fee < 0:
        raise ValueError("eta must be positive and fee nonnegative")
    if any(type(v) is not int or v < 0 for v in (base_macs, text_macs, image_macs, budget_macs)):
        raise ValueError("MAC quantities must be nonnegative integers")
    shape = np.shape(tree["features_root"])
    if len(shape) != 3 or min(shape) <= 0:
        raise ValueError("Root features require nonempty input, token and feature axes")
    n, g, d = shape
    features = {"root": _array(tree["features_root"], (n, g, d), "features_root"),
                "after_t": _array(tree["features_after_t"], (n, g, g, d), "features_after_t"),
                "after_i": _array(tree["features_after_i"], (n, g, d), "features_after_i")}
    if (g, d) == (10, 100):
        for name in HEADS:
            observed = features[name][..., 16:26]
            if not np.array_equal(observed, np.broadcast_to(np.eye(g), observed.shape)):
                raise ValueError("Current-token axis disagrees with the frozen feature contract")
    p0 = _array(tree["p0"], (n, g), "p0")
    pt = _array(tree["p_t"], (n, g, g), "p_t")
    pit = _array(tree["p_it"], (n, g, g), "p_it")
    for mass in (p0, pt, pit):
        if (mass < 0).any() or not np.allclose(mass.sum(-1), 1.0, atol=1e-12, rtol=0):
            raise ValueError("Conditional generator probabilities must sum to one")
    q0 = _array(rewards["q0"], (n, g), "q0")
    qt = _array(rewards["q_ti"], (n, g, g), "q_ti")
    qi = _array(rewards["q_i"], (n, g), "q_i")
    qit = _array(rewards["q_it"], (n, g, g), "q_it")
    root_cost = base_macs + 2 * d
    maximum = root_cost + d + text_macs + image_macs
    if maximum > budget_macs:
        raise ValueError("A declared route exceeds the hard MAC budget")
    with np.errstate(over="raise", invalid="raise", under="ignore"):
        terminal = {"stop": np.exp(-eta * (q0 - fee * root_cost)),
                    "t": np.exp(-eta * (q0[:, None, :] - fee * (root_cost + text_macs + d))),
                    "ti": np.exp(-eta * (qt - fee * maximum)),
                    "i": np.exp(-eta * (qi - fee * (root_cost + image_macs + d))),
                    "it": (pit * np.exp(-eta * (qit - fee * maximum))).sum(-1)}
    terminal["t"] = np.broadcast_to(terminal["t"], (n, g, g)).copy()
    for value in terminal.values():
        if not np.isfinite(value).all() or (value <= 0).any():
            raise ValueError("Positive terminal moment is not representable")
        value.setflags(write=False)
    return MomentBatch(MappingProxyType(features), p0, pt, MappingProxyType(terminal),
                       float(eta), d, g, maximum)


def pack_policy(policy):
    """Flatten weights and biases in the original deployment schema."""
    pieces = [np.asarray(policy[h][k], dtype=np.float64).ravel()
              for h in HEADS for k in ("weight", "bias")]
    vector = np.concatenate(pieces)
    if not np.isfinite(vector).all() or not np.isfinite(policy["margin"]):
        raise ValueError("Policy coefficients and margin must be finite")
    return vector


def unpack_policy(vector, template):
    """Copy new coefficients into the unchanged frozen policy metadata."""
    vector = np.asarray(vector, dtype=np.float64)
    if vector.ndim != 1 or not np.isfinite(vector).all():
        raise ValueError("Invalid parameter vector")
    policy, offset = deepcopy(template), 0
    for h in HEADS:
        for k in ("weight", "bias"):
            shape = np.shape(template[h][k])
            size = int(np.prod(shape))
            if offset + size > len(vector):
                raise ValueError("Short policy vector")
            policy[h][k] = vector[offset:offset + size].reshape(shape).copy()
            offset += size
    if offset != len(vector):
        raise ValueError("Excess policy vector entries")
    return policy


def _scores(batch, policy):
    if policy["width"] != batch.width:
        raise ValueError("Feature width and policy cost contract differ")
    scores = {}
    for h in HEADS:
        outputs = 2 if h == "root" else 1
        w = _array(policy[h]["weight"], (batch.groups, batch.width, outputs), h + " weight")
        b = _array(policy[h]["bias"], (batch.groups, outputs), h + " bias")
        if h == "after_t":
            scores[h] = np.einsum("nijd,jdk->nijk", batch.features[h], w, optimize=True) + b
        else:
            scores[h] = np.einsum("nid,idk->nik", batch.features[h], w, optimize=True) + b
    if not all(np.isfinite(v).all() for v in scores.values()):
        raise ValueError("Nonfinite head arithmetic")
    return scores


def _forward(batch, policy, temperature, soft_heads=HEADS):
    scores = _scores(batch, policy)
    margin = float(policy["margin"])
    if not np.isfinite(margin) or not set(soft_heads) <= set(HEADS):
        raise ValueError("Invalid margin or soft head selection")
    soft = set(soft_heads) if temperature is not None else set()
    if temperature is not None and (not np.isfinite(temperature) or temperature <= 0):
        raise ValueError("Temperature must be positive")
    logits = np.concatenate((np.zeros(scores["root"].shape[:-1] + (1,)),
                             scores["root"] - margin), axis=-1)
    if "root" in soft:
        with np.errstate(over="raise", invalid="raise", under="ignore"):
            logits /= temperature
            logits -= logits.max(-1, keepdims=True)
            root = np.exp(logits)
            root /= root.sum(-1, keepdims=True)
    else:
        root = np.eye(3)[np.argmax(logits, axis=-1)]
    gates = {}
    for head in ("after_t", "after_i"):
        if head in soft:
            with np.errstate(over="raise", invalid="raise", under="ignore"):
                gates[head] = np.exp(-np.logaddexp(0.0, -(scores[head][..., 0] - margin) / temperature))
        else:
            gates[head] = (scores[head][..., 0] > margin).astype(float)
    gt, gi = gates["after_t"], gates["after_i"]
    leaf = batch.terminal
    t_value = (1 - gt) * leaf["t"] + gt * leaf["ti"]
    i_value = (1 - gi) * leaf["i"] + gi * leaf["it"]
    action = np.stack((leaf["stop"], (batch.pt * t_value).sum(-1), i_value), -1)
    value = (root * action).sum(-1)
    moments = (batch.p0 * value).sum(-1)
    return moments, root, gt, gi, action, value


def evaluate_policy(batch, policy):
    """Evaluate the hardened law; original single-vector replay is separate."""
    moments = _forward(batch, policy, None)[0]
    mean = float(moments.mean())
    return {"moment": moments, "mean_moment": mean,
            "root_ce": float(-np.log(mean) / batch.eta)}


def objective_and_gradient(vector, batch, template, temperature, soft_heads=HEADS):
    """Differentiate relaxed heads; other heads retain their original hard actions."""
    policy = unpack_policy(vector, template)
    moment, root, gt, gi, action, value = _forward(batch, policy, temperature, soft_heads)
    n = len(batch.p0)
    dr = batch.p0[..., None] * root * (action - value[..., None]) / (n * temperature)
    dt = (batch.p0 * root[..., 1])[..., None] * batch.pt * gt * (1 - gt)
    dt *= (batch.terminal["ti"] - batch.terminal["t"]) / (n * temperature)
    di = batch.p0 * root[..., 2] * gi * (1 - gi)
    di *= (batch.terminal["it"] - batch.terminal["i"]) / (n * temperature)
    gradients = [np.einsum("nid,nik->idk", batch.features["root"], dr[..., 1:], optimize=True),
                 dr[..., 1:].sum(0),
                 np.einsum("nijd,nij->jd", batch.features["after_t"], dt, optimize=True)[..., None],
                 dt.sum((0, 1))[:, None],
                 np.einsum("nid,ni->id", batch.features["after_i"], di, optimize=True)[..., None],
                 di.sum(0)[:, None]]
    gradient = np.concatenate([g.ravel() for g in gradients])
    if not np.isfinite(gradient).all():
        raise ValueError("Nonfinite complete-path gradient")
    return float(moment.mean()), gradient


def fit_direct_moment(tree, rewards, incumbent, *, eta=2.0, fee=0.000005,
                      temperature_schedule=(0.05, 0.01), maxiter=50,
                      trainable=HEADS, l2_anchor=0.0, hard_objective=None):
    """Retain the best visited hardened policy on supplied training inputs only.

    The incumbent is candidate zero. The optional literal hard_objective receives
    only a policy and must score the same frozen training population. This does
    not establish improvement on an unseen input distribution.
    """
    if not trainable or len(set(trainable)) != len(trainable) or not set(trainable) <= set(HEADS):
        raise ValueError("Invalid trainable head set")
    if type(maxiter) is not int or maxiter < 1 or not temperature_schedule:
        raise ValueError("A positive bounded iteration schedule is required")
    if not np.isfinite(l2_anchor) or l2_anchor < 0:
        raise ValueError("Anchor regularization must be nonnegative")
    batch = prepare_batch(tree, rewards, eta=eta, fee=fee)
    initial = pack_policy(incumbent)
    _scores(batch, incumbent)
    active, offset = [], 0
    for h in HEADS:
        size = sum(np.asarray(incumbent[h][k]).size for k in ("weight", "bias"))
        if h in trainable:
            active.extend(range(offset, offset + size))
        offset += size
    active = np.array(active, dtype=int)
    current, best = initial.copy(), initial.copy()
    history, stages = [], []
    work = {"soft_objective_gradient_calls": 0, "hard_candidate_evaluations": 0}

    def hard_value(vector):
        policy = unpack_policy(vector, incumbent)
        value = (evaluate_policy(batch, policy)["mean_moment"] if hard_objective is None
                 else float(hard_objective(policy)))
        work["hard_candidate_evaluations"] += 1
        if not np.isfinite(value) or value <= 0:
            raise ValueError("Literal hard evaluator returned an invalid moment")
        return value

    initial_hard = best_hard = hard_value(initial)
    history.append({"stage": -1, "iteration": 0, "hard_moment": initial_hard,
                    "best_hard_moment": initial_hard, "accepted": True})
    for stage_index, temperature in enumerate(temperature_schedule):
        if not np.isfinite(temperature) or temperature <= 0:
            raise ValueError("Invalid temperature schedule")
        stage_template = current.copy()
        iteration = 0

        def expand(reduced):
            result = stage_template.copy()
            result[active] = reduced
            return result

        def objective(reduced):
            vector = expand(reduced)
            value, gradient = objective_and_gradient(vector, batch, incumbent, temperature, trainable)
            work["soft_objective_gradient_calls"] += 1
            delta = vector - initial
            value += 0.5 * l2_anchor * float(delta @ delta) / len(initial)
            gradient += l2_anchor * delta / len(initial)
            return value, gradient[active]

        def inspect(reduced):
            nonlocal best, best_hard, iteration
            vector = expand(reduced)
            value = hard_value(vector)
            accepted = value < best_hard - 1e-12
            if accepted:
                best, best_hard = vector.copy(), value
            iteration += 1
            history.append({"stage": stage_index, "temperature": float(temperature),
                            "iteration": iteration, "hard_moment": value,
                            "best_hard_moment": best_hard, "accepted": bool(accepted)})

        result = minimize(objective, current[active], method="L-BFGS-B", jac=True,
                          callback=inspect,
                          options={"maxiter": maxiter, "maxfun": 25 * maxiter,
                                   "maxls": 20, "maxcor": 10, "ftol": 1e-12, "gtol": 1e-8})
        inspect(result.x)
        current = expand(result.x)
        stages.append({"temperature": float(temperature), "iterations": int(result.nit),
                       "evaluations": int(result.nfev), "success": bool(result.success),
                       "status": int(result.status), "message": str(result.message),
                       "final_regularized_soft_moment": float(result.fun)})
    final_policy = unpack_policy(best, incumbent)
    final_hard = hard_value(best)
    if final_hard > initial_hard + 1e-12:
        raise AssertionError("Frozen training evaluation changed during fitting")
    per_call = len(batch.p0) * batch.width * (batch.groups ** 2 + 3 * batch.groups)
    work.update(dense_head_forward_macs=per_call * work["soft_objective_gradient_calls"],
                dense_head_gradient_macs=per_call * work["soft_objective_gradient_calls"],
                ledger_scope="Partial dense heads only; excludes exponentials, reductions, optimizer, hard scorer and I/O")
    return {"policy": final_policy, "history": history, "stages": stages, "work": work,
            "initial_hard_moment": initial_hard, "final_hard_moment": final_hard,
            "initial_root_ce": float(-np.log(initial_hard) / eta),
            "final_root_ce": float(-np.log(final_hard) / eta),
            "trainable": list(trainable), "temperature_schedule": list(temperature_schedule),
            "l2_anchor": float(l2_anchor), "maximum_path_macs": batch.maximum_path_macs,
            "grants_execution_authority": False,
            "selection_scope": "Best visited hardened policy on frozen training inputs; no population guarantee"}
