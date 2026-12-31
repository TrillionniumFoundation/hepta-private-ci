"""Bounded label-derived readout repair; no network, files, or hidden evaluator.

The actual checkpoint has 430 affine detectors grouped into ten classes.  A
class-shared affine increment is absorbed into each detector in its class,
preserving the stored architecture.  NumPy manual backpropagation computes
exact derivatives of the declared CE or regularized NDU log-score objective.
"""
from decimal import Decimal, localcontext
import hashlib
import math
import numpy as np
from scipy.special import logsumexp

LAMBDAS = (2.0**-12, 2.0**-8, 2.0**-4, 1.0)
BETA = 0.1
EPSILON = 1.0
STEPS = 128
LEARNING_RATE = 0.01
MIN_NDU_GAIN = 1e-8


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(x):
    a = np.ascontiguousarray(x)
    require(not a.dtype.hasobject, "no object arrays")
    return {"shape": list(a.shape), "dtype": a.dtype.str,
            "bytes": a.nbytes, "sha256": hashlib.sha256(a.tobytes()).hexdigest()}


def bank_identity(bank):
    return {k: identity(v) for k, v in sorted(bank.items())}


def design(features, mean=None, scale=None):
    f = np.asarray(features)
    require(f.dtype == np.float64 and f.ndim == 2 and f.shape[1] == 160
            and np.isfinite(f).all(), "finite 160-dimensional FP64 features")
    if mean is None:
        mean = f.mean(axis=0)
        scale = np.sqrt(((f - mean)**2).mean(axis=0))
        scale = np.maximum(scale, 2.0**-20)
    require(mean.shape == scale.shape == (160,) and np.isfinite(mean).all()
            and np.isfinite(scale).all() and (scale > 0).all(), "frozen TRAIN normalization")
    return np.column_stack(((f - mean) / scale, np.ones(len(f)))), mean, scale


def class_logits(bank, f):
    require(bank["mixed_W"].shape == (430, 160) and bank["mixed_b"].shape == (430,)
            and bank["labels"].shape == (430,), "actual 430-detector checkpoint")
    detector = f @ bank["mixed_W"].T + bank["mixed_b"]
    return np.column_stack([detector[:, bank["labels"] == c].max(axis=1) for c in range(10)])


def absorb(bank, theta, mean, scale):
    require(theta.shape == (161, 10) and theta.dtype == np.float64
            and np.isfinite(theta).all(), "finite complete class-shared increment")
    delta_w = theta[:-1].T / scale[None, :]
    delta_b = theta[-1] - delta_w @ mean
    result = {k: v.copy() for k, v in bank.items()}
    result["mixed_W"] += delta_w[bank["labels"]]
    result["mixed_b"] += delta_b[bank["labels"]]
    require(np.isfinite(result["mixed_W"]).all() and np.isfinite(result["mixed_b"]).all(),
            "finite expanded actual parameters")
    return result


def log_scores(scores, labels):
    s = np.asarray(scores)
    y = np.asarray(labels)
    require(s.dtype == np.float64 and s.ndim == 2 and s.shape[1] == 10
            and np.isfinite(s).all() and y.shape == (len(s),)
            and np.issubdtype(y.dtype, np.integer) and (y >= 0).all() and (y < 10).all(),
            "finite logits and external integer labels")
    logp = s - logsumexp(s, axis=1)[:, None]
    terminal = logp[np.arange(len(y)), y]
    probabilities = np.exp(logp)
    require(np.isfinite(terminal).all(), "finite external-label log score")
    return terminal, probabilities


def ndu(terminal):
    mean = terminal.mean()
    variance = ((terminal - mean)**2).mean()
    return float(mean - BETA * np.sqrt(EPSILON + variance))


def objective_and_gradient(theta, x, baseline, labels, regularization, mode, diagnostics=None):
    require(mode in ("CE", "NDU"), "declared objective")
    scores = baseline + x @ theta
    terminal, probabilities = log_scores(scores, labels)
    cotangent = probabilities
    cotangent[np.arange(len(labels)), labels] -= 1.0
    if mode == "CE":
        objective = -terminal.mean()
        coefficient = np.ones(len(labels))
    else:
        mean = terminal.mean()
        sigma = np.sqrt(EPSILON + ((terminal - mean)**2).mean())
        objective = -mean + BETA * sigma
        coefficient = 1.0 - BETA * (terminal - mean) / sigma
        cotangent *= coefficient[:, None]
    cotangent /= len(labels)
    gradient = x.T @ cotangent + regularization * theta
    objective += 0.5 * regularization * np.sum(theta * theta)
    require(np.isfinite(objective) and np.isfinite(gradient).all(), "finite real-objective derivative")
    if diagnostics is not None:
        diagnostics.update(terminal_min=float(terminal.min()), terminal_max=float(terminal.max()),
                           cotangent_coefficient_min=float(coefficient.min()),
                           cotangent_coefficient_max=float(coefficient.max()),
                           negative_cotangent_coefficients=int((coefficient < 0).sum()))
    return float(objective), gradient


def smoothed_target(labels):
    target = np.full((len(labels), 10), math.log(0.1 / 9.0), dtype=np.float64)
    target[np.arange(len(labels)), labels] = math.log(0.9)
    return target - target.mean(axis=1, keepdims=True)


def direct_fit(x, baseline, labels, regularization, gram=None, observe=None):
    def event(name):
        if observe is not None:
            observe(name, {})
    residual = smoothed_target(labels) - (baseline - baseline.mean(axis=1, keepdims=True))
    if gram is None:
        gram = x.T @ x / len(x)
    a = gram + regularization * np.eye(x.shape[1])
    b = x.T @ residual / len(x)
    event("Cholesky_started")
    lower = np.linalg.cholesky(a)
    event("Cholesky_completed")
    event("linear_solve_started")
    intermediate = np.linalg.solve(lower, b)
    event("linear_solve_completed")
    event("linear_solve_started")
    theta = np.linalg.solve(lower.T, intermediate)
    event("linear_solve_completed")
    defect = a @ theta - b
    scale = np.linalg.norm(a, ord=np.inf) * np.linalg.norm(theta, ord=np.inf) + np.linalg.norm(b, ord=np.inf)
    backward = float(np.linalg.norm(defect, ord=np.inf) / max(scale, np.finfo(float).tiny))
    require(np.isfinite(theta).all() and backward <= 1e-12, "direct residual gate")
    return theta, {"scaled_backward_error": backward,
                   "objective": float(np.mean(np.sum((x @ theta - residual)**2, axis=1))
                                      + regularization * np.sum(theta * theta)),
                   "gram": identity(a), "rhs": identity(b)}


def gradient_fit(x, baseline, labels, regularization, mode, observe=None):
    theta = np.zeros((x.shape[1], 10), dtype=np.float64)
    first = np.zeros_like(theta); second = np.zeros_like(theta)
    history = []
    coefficient_min = math.inf; coefficient_max = -math.inf; negative_total = 0
    for step in range(1, STEPS + 1):
        if observe is not None:
            observe("gradient_objective_started", {"step": step - 1})
        diagnostics = {}
        loss, grad = objective_and_gradient(theta, x, baseline, labels, regularization, mode, diagnostics)
        coefficient_min = min(coefficient_min, diagnostics["cotangent_coefficient_min"])
        coefficient_max = max(coefficient_max, diagnostics["cotangent_coefficient_max"])
        negative_total += diagnostics["negative_cotangent_coefficients"]
        if observe is not None:
            observe("gradient_objective_completed", {"step": step - 1, **diagnostics})
        first *= 0.9; first += 0.1 * grad
        second *= 0.999; second += 0.001 * grad * grad
        theta -= LEARNING_RATE * (first / (1.0 - 0.9**step)) / (np.sqrt(second / (1.0 - 0.999**step)) + 1e-8)
        require(np.isfinite(theta).all(), "finite full-support Adam iterate")
        if observe is not None:
            observe("Adam_update_completed", {"step": step})
        if step in (1, 2, 4, 8, 16, 32, 64, 128):
            history.append({"gradient_at_step": step - 1, "objective_before_update": loss,
                            "gradient_Frobenius": float(np.linalg.norm(grad))})
    if observe is not None:
        observe("gradient_objective_started", {"step": STEPS})
    final_diagnostics = {}
    final, _ = objective_and_gradient(theta, x, baseline, labels, regularization, mode, final_diagnostics)
    coefficient_min = min(coefficient_min, final_diagnostics["cotangent_coefficient_min"])
    coefficient_max = max(coefficient_max, final_diagnostics["cotangent_coefficient_max"])
    negative_total += final_diagnostics["negative_cotangent_coefficients"]
    if observe is not None:
        observe("gradient_objective_completed", {"step": STEPS, **final_diagnostics})
    return theta, {"steps": STEPS, "objective_evaluations": STEPS + 1,
                   "gradient_evaluations": STEPS + 1, "final_objective": final,
                   "trajectory": history, "early_stopping": False,
                   "automatic_differentiation": False, "manual_exact_chain_rule": True,
                   "minimum_cotangent_coefficient_all_iterates": coefficient_min,
                   "maximum_cotangent_coefficient_all_iterates": coefficient_max,
                   "negative_coefficients_summed_over_iterates": negative_total,
                   "final_terminal_and_cotangent_range": final_diagnostics}


def quality(scores, labels):
    terminal, probabilities = log_scores(scores, labels)
    prediction = scores.argmax(axis=1)
    confusion = np.bincount(10 * labels + prediction, minlength=100).reshape(10, 10)
    target = np.eye(10)[labels]
    with localcontext() as ctx:
        ctx.prec = 70
        exact = [Decimal.from_float(float(v)) for v in terminal]
        n = Decimal(len(exact)); mu = sum(exact) / n
        variance = sum((v - mu)**2 for v in exact) / n
        reference = mu - Decimal.from_float(BETA) * (Decimal(1) + variance).sqrt()
    value = ndu(terminal)
    require(abs(Decimal.from_float(value) - reference) <= Decimal("1e-11"), "independent Decimal terminal NDU")
    return {"samples": len(labels), "correct": int((prediction == labels).sum()),
            "accuracy": float((prediction == labels).mean()),
            "macro_recall": float(np.mean(confusion.diagonal() / confusion.sum(axis=1))),
            "confusion": confusion.tolist(), "mean_CE": float(-terminal.mean()),
            "mean_Brier": float(np.sum((probabilities - target)**2, axis=1).mean()),
            "terminal_NDU": value, "NDU_Decimal_reference": str(reference),
            "terminal_min": float(terminal.min()), "terminal_max": float(terminal.max()),
            "terminal_log_score": terminal.tolist(), "predictions": prediction.tolist(),
            "logits": identity(scores), "predictions_identity": identity(prediction),
            "terminal_identity": identity(terminal)}


def choose_validation(rows, baseline):
    eligible = [r for r in rows if r["validation"]["correct"] >= baseline["correct"]
                and r["validation"]["terminal_NDU"] - baseline["terminal_NDU"] >= MIN_NDU_GAIN]
    if not eligible:
        return None
    # Same declared rule for every family. Larger lambda wins a numerical tie.
    return max(eligible, key=lambda r: (r["validation"]["terminal_NDU"], r["lambda"]))
