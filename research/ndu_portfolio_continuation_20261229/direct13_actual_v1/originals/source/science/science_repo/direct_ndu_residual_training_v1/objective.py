"""Same-point forward NDU and reverse derivatives; binary64 diagnostics only."""
from dataclasses import dataclass
import math
import numpy as np
from .contract import (Prepared, JointLeaf, Chance, RADIUS, RHO, LAMBDA, BETA,
                       DomainViolation, array, require)


@dataclass(frozen=True)
class Anchor:
    problem_signature: str
    responsibilities: tuple


@dataclass(frozen=True)
class Evaluation:
    problem_signature: str
    value: float
    node_values: tuple
    theta_gradient: tuple
    weight_gradient: np.ndarray
    probabilities: tuple
    anchor: Anchor
    inverse_residual_max: float
    work: dict
    mode: str


def h(value):
    return (1.0 + RHO) * value + LAMBDA * math.log(math.cosh(value))


def h_prime(value):
    return 1.0 + RHO + LAMBDA * math.tanh(value)


def state(prepared, theta, weights):
    require(type(prepared) is Prepared, "exact Prepared input required")
    require(type(theta) is tuple and len(theta) == len(prepared.shapes), "complete head tuple")
    heads = tuple(array(a, shape) for a, shape in zip(theta, prepared.shapes))
    require(all(bool((np.abs(a) <= 0.5).all()) for a in heads), "bounded head entries")
    norm_squared = math.fsum(float(np.sum(a * a)) for a in heads)
    require(norm_squared <= RADIUS * RADIUS, "head lies outside the joint radius")
    require(all(float(np.max(np.abs(a.sum(axis=1)))) <= 2e-14 for a in heads),
            "binary64 gauge residual exceeds the declared diagnostic tolerance")
    k = len(prepared.problem.model_ids)
    w = array(weights, (k,))
    require(bool((w >= prepared.epsilon).all()) and abs(math.fsum(w) - 1.0) <= 2e-14,
            "weights outside the declared positive simplex")
    return heads, w, norm_squared


def inverse(rhs, work):
    if not h(-9.0) <= rhs <= 0.0:
        raise DomainViolation("backup RHS outside h([-9,0])")
    if rhs == 0.0:
        return 0.0, 0.0
    lo, hi = -9.0, 0.0
    for _ in range(64):
        work.check()
        mid = 0.5 * (lo + hi)
        work.inverse_steps += 1
        if h(mid) < rhs:
            lo = mid
        else:
            hi = mid
    value = 0.5 * (lo + hi)
    return value, abs(h(value) - rhs)


def evaluate(prepared, theta, weights, work, *, anchor=None):
    """The optional frozen anchor gives the concave tangent surrogate, not true J."""
    partial = {"schema": "hepta.direct-ndu-evaluation-partial.v1",
               "stage": "enter", "current_node": None, "probabilities": [],
               "node_values": [], "theta_gradient": None, "weight_gradient": None,
               "gradient_complete": False,
               "mode": "TRUE_FROZEN_NDU" if anchor is None else "TANGENT_CONCAVE_SURROGATE"}
    try:
        work.enter()
        return _evaluate(prepared, theta, weights, work, anchor, partial)
    except BaseException as error:
        try:
            error.ndu_work = work.record()
            error.ndu_partial = partial
        except BaseException:
            pass
        raise


def _evaluate(prepared, theta, weights, work, anchor, partial):
    partial["stage"] = "state"
    heads, w, norm_squared = state(prepared, theta, weights)
    if anchor is not None:
        require(type(anchor) is Anchor and anchor.problem_signature == prepared.signature
                and len(anchor.responsibilities) == len(prepared.problem.nodes),
                "anchor must bind this complete problem")
    logq, q = [], partial["probabilities"]
    partial["stage"] = "probabilities"
    for head, phi, base in zip(heads, prepared.features, prepared.log_baselines):
        work.check()
        require(not phi.flags.writeable and not base.flags.writeable, "frozen features and baseline")
        logits = base + np.einsum("kld,kcd->kcl", head, phi, optimize=False)
        work.logit_macs += int(head.shape[0] * head.shape[1] * head.shape[2] * phi.shape[1])
        shifted = logits - logits.max(axis=2, keepdims=True)
        lp = shifted - np.log(np.exp(shifted).sum(axis=2, keepdims=True))
        logq.append(lp); q.append(np.exp(lp))
    nodes = prepared.problem.nodes
    values = np.zeros(len(nodes), dtype=np.float64)
    coefficients = [None] * len(nodes)
    leaf_responsibilities = [None] * len(nodes)
    current_anchor = [None] * len(nodes)
    residual_max = 0.0
    partial["stage"] = "node_forward"
    for i, node in enumerate(nodes):
        partial["current_node"] = i
        work.check()
        if type(node) is JointLeaf:
            value, used, observed = 0.0, [], []
            for m, (eta, context, outcome) in enumerate(zip(
                    prepared.eta, node.contexts, node.outcomes)):
                row = q[m][:, context, outcome]
                mixture = float(np.dot(w, row))
                require(math.isfinite(mixture) and mixture > 0, "positive finite mixture")
                observed_r = w * row / mixture
                observed_r.setflags(write=False); observed.append(observed_r)
                if anchor is None:
                    r = observed_r
                    value += eta * math.log(mixture)
                else:
                    require(type(anchor.responsibilities[i]) is tuple
                            and len(anchor.responsibilities[i]) == len(prepared.eta),
                            "complete paired anchor")
                    r = array(anchor.responsibilities[i][m], w.shape)
                    require(bool((r > 0).all()) and abs(math.fsum(r) - 1.0) <= 2e-14,
                            "positive normalized anchor responsibilities")
                    value += eta * float(np.dot(r, np.log(w) + logq[m][:, context, outcome] - np.log(r)))
                used.append(r)
            if not math.isfinite(value) or not -9.0 <= value <= 0.0:
                raise DomainViolation("true or surrogate leaf outside [-9,0]")
            values[i] = value
            leaf_responsibilities[i] = tuple(used)
            current_anchor[i] = tuple(observed)
        else:
            require(type(node) is Chance, "prepared node type changed")
            child = values[list(node.children)]
            law = np.asarray(prepared.laws[i], dtype=np.float64)
            mean = float(np.dot(law, child))
            variance = float(np.dot(law, (child - mean) ** 2))
            scale = math.sqrt(1.0 + variance)
            fee = prepared.fees[i]
            if i == len(nodes) - 1:
                fee += 0.5 * prepared.root_edit_rate * norm_squared
            require(0.0 <= fee <= 1.0 / 32.0, "complete modeled fee outside M9 cap")
            rhs = mean - BETA * (scale - 1.0) - fee
            values[i], residual = inverse(rhs, work)
            residual_max = max(residual_max, residual)
            coefficients[i] = law * (1.0 - BETA * (child - mean) / scale) / h_prime(values[i])
            require(bool(np.isfinite(coefficients[i]).all())
                    and bool((coefficients[i] >= 0).all()), "nonnegative finite adjoints")
        partial["node_values"].append(float(values[i]))
    partial["stage"] = "reverse"
    adjoints = np.zeros(len(nodes), dtype=np.float64); adjoints[-1] = 1.0
    theta_gradient = [np.zeros_like(a) for a in heads]
    weight_gradient = np.zeros_like(w)
    partial["theta_gradient"] = tuple(theta_gradient)
    partial["weight_gradient"] = weight_gradient
    for i in reversed(range(len(nodes))):
        partial["current_node"] = i
        work.check()
        node = nodes[i]
        if type(node) is Chance:
            for child, coefficient in zip(node.children, coefficients[i]):
                adjoints[child] += adjoints[i] * coefficient
            if i == len(nodes) - 1 and prepared.root_edit_rate:
                rate = adjoints[i] * prepared.root_edit_rate / h_prime(values[i])
                for gradient, head in zip(theta_gradient, heads):
                    gradient -= rate * head
        else:
            for m, (eta, context, outcome) in enumerate(zip(
                    prepared.eta, node.contexts, node.outcomes)):
                factor = adjoints[i] * eta
                r = leaf_responsibilities[i][m]
                weight_gradient += factor * r / w
                for model in range(len(w)):
                    score_gradient = -q[m][model, context].copy()
                    score_gradient[outcome] += 1.0
                    theta_gradient[m][model] += factor * r[model] * np.outer(
                        score_gradient, prepared.features[m][model, context])
    require(math.isfinite(float(values[-1]))
            and all(bool(np.isfinite(a).all()) for a in theta_gradient)
            and bool(np.isfinite(weight_gradient).all()), "nonfinite value or gradient")
    partial["gradient_complete"] = True
    partial["stage"] = "return"
    partial["current_node"] = None
    work.check(); work.completed += 1
    return Evaluation(prepared.signature, float(values[-1]), tuple(map(float, values)),
        tuple(theta_gradient), weight_gradient, tuple(q),
        Anchor(prepared.signature, tuple(current_anchor)), residual_max, work.record(),
        "TRUE_FROZEN_NDU" if anchor is None else "TANGENT_CONCAVE_SURROGATE")
