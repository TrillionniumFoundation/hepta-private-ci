"""Bounded binary64 multinomial-logit objective and analytic damped Newton.

This module uses explicit gradients and Hessians. Floating residuals are not
outward-rounded certificates. No estimator or automatic differentiation is used.
"""
from dataclasses import dataclass
import hashlib
import json
import time

import numpy as np


def array_hash(a):
    a = np.asarray(a, dtype="<f8", order="C")
    return hashlib.sha256(json.dumps(list(a.shape)).encode() + a.tobytes()).hexdigest()


@dataclass(frozen=True)
class Data:
    x: np.ndarray
    y: np.ndarray
    w: np.ndarray
    ids: np.ndarray
    classes: int
    identity: str

    @classmethod
    def build(cls, x, y, w, ids, classes):
        x = np.array(x, dtype=np.float64, order="C", copy=True)
        y, w, ids = (np.asarray(a) for a in (y, w, ids))
        if x.ndim != 2 or not 1 <= len(x) <= 4096 or not 1 <= x.shape[1] <= 16:
            raise ValueError("bounded feature shape")
        if type(classes) is not int or not 2 <= classes <= 16:
            raise ValueError("class domain")
        if any(a.shape != (len(x),) or a.dtype.kind not in "iu" for a in (y, w, ids)):
            raise ValueError("integer labels, weights and IDs")
        if (not np.isfinite(x).all() or np.any(x < 0) or
                np.max(np.abs(x.sum(axis=1) - 1)) > 1e-13):
            raise ValueError("finite probability gates")
        if (np.any(y < 0) or np.any(y >= classes) or np.any(w < 0) or
                np.any(w > 2**20) or not int(w.sum()) or
                np.any(ids < 0) or np.any(ids > 2**31-1) or len(np.unique(ids)) != len(ids)):
            raise ValueError("label/weight/unique-ID domain")
        y, w, ids = (np.array(a, dtype="<i8", copy=True) for a in (y, w, ids))
        h = hashlib.sha256(json.dumps([len(x), x.shape[1], classes]).encode())
        for a in (x.astype("<f8", copy=False), y, w, ids):
            h.update(a.tobytes())
            a.flags.writeable = False
        x.flags.writeable = False
        return cls(x, y, w, ids, classes, h.hexdigest())

    @property
    def shape(self):
        return (self.x.shape[1], self.classes)

    @property
    def weight(self):
        return int(self.w.sum())


def parameter(data, b):
    b = np.asarray(b, dtype=np.float64)
    if b.shape != data.shape or not np.isfinite(b).all() or np.max(np.abs(b)) > 1e6:
        raise ValueError("finite bounded parameter shape")
    return b


def probabilities_and_logs(x, b):
    scores = x @ b
    scores -= scores.max(axis=1, keepdims=True)
    logs = scores - np.log(np.exp(scores).sum(axis=1, keepdims=True))
    return np.exp(logs), logs


def raw_statistics(data, b, mode, direction=None):
    """Raw sums: never normalize a shard or include its own regularizer."""
    b = parameter(data, b)
    if mode not in ("loss", "hessian", "hvp"):
        raise ValueError("statistic mode")
    q, logs = probabilities_and_logs(data.x, b)
    result = {"weight": data.weight,
              "loss": float(-np.dot(data.w, logs[np.arange(len(data.y)), data.y]))}
    if mode == "loss":
        return result
    error = q.copy()
    error[np.arange(len(data.y)), data.y] -= 1
    result["gradient"] = data.x.T @ (data.w[:, None] * error)
    k, v = data.shape
    if mode == "hessian":
        products = (data.x[:, :, None] * q[:, None, :]).reshape(len(q), k*v)
        h = -(products.T @ (data.w[:, None] * products))
        blocks = h.reshape(k, v, k, v)
        for c in range(v):
            blocks[:, c, :, c] += data.x.T @ ((data.w * q[:, c])[:, None] * data.x)
        result["hessian"] = (h + h.T) * 0.5
    else:
        direction = parameter(data, direction)
        z = data.x @ direction
        result["hvp"] = data.x.T @ (data.w[:, None] * q * (z - np.sum(q*z, axis=1)[:, None]))
    if any(not np.isfinite(a).all() for a in result.values()):
        raise FloatingPointError("nonfinite raw statistic")
    return result


def regularized(raw, b, c, direction=None):
    weight = raw["weight"]
    if not np.isfinite(c) or c <= 0 or weight <= 0:
        raise ValueError("positive regularization and mass")
    lam = 1.0 / (c * weight)
    out = {"objective": raw["loss"] / weight + lam * float(np.sum(b*b)) / 2,
           "mean_nll": raw["loss"] / weight, "lambda": lam}
    if "gradient" in raw:
        out["gradient"] = raw["gradient"] / weight + lam*b
    if "hessian" in raw:
        out["hessian"] = raw["hessian"] / weight + lam*np.eye(b.size)
    if "hvp" in raw:
        out["hvp"] = raw["hvp"] / weight + lam*direction
    return out


def fit(oracle, settings, c=1.0, deadline=float("inf"), checkpoint=None):
    """One declared Newton path. Failure returns a terminal trace, never retries."""
    b = np.zeros(oracle.shape)
    trace = []
    status = "running"
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    factorization_count = 0
    try:
        for iteration in range(settings["max_updates"] + 1):
            if time.perf_counter() > deadline:
                status = "science_wall_limit"
                break
            state = regularized(oracle.query(b, "hessian"), b, c)
            g, h = state["gradient"], state["hessian"]
            norm = float(np.linalg.norm(g))
            row = {"iteration": iteration, "parent": array_hash(b),
                   "objective": state["objective"], "mean_nll": state["mean_nll"],
                   "gradient_frobenius": norm, "gradient_inf": float(np.max(np.abs(g))),
                   "numerical_objective_gap_proxy": norm*norm/(2*state["lambda"]),
                   "numerical_parameter_error_proxy": norm/state["lambda"],
                   "class_mean_max_abs": float(np.max(np.abs(b.mean(axis=1)))),
                   "line_search": []}
            trace.append(row)
            if checkpoint:
                checkpoint(b, trace, "running")
            if norm <= settings["gradient_frobenius_tolerance"]:
                status = "gradient_tolerance"
                break
            if iteration == settings["max_updates"]:
                status = "maximum_updates"
                break
            chol = np.linalg.cholesky(h)
            factorization_count += 1
            d = np.linalg.solve(chol.T, np.linalg.solve(chol, -g.ravel())).reshape(b.shape)
            slope = float(np.sum(g*d))
            row["linear_solve_relative_residual"] = float(np.linalg.norm(h @ d.ravel() + g.ravel()) / norm)
            row["directional_derivative"] = slope
            if not np.isfinite(d).all() or slope >= 0:
                status = "non_descent_direction"
                break
            accepted = False
            for trial in range(settings["max_line_search_trials"]):
                if time.perf_counter() > deadline:
                    status = "science_wall_limit"
                    break
                alpha = settings["backtrack_factor"] ** trial
                proposal = b + alpha*d
                proposal -= proposal.mean(axis=1, keepdims=True)
                value = regularized(oracle.query(proposal, "loss"), proposal, c)["objective"]
                threshold = state["objective"] + settings["armijo"]*alpha*slope
                accepted = bool(np.isfinite(value) and value <= threshold)
                row["line_search"].append({"alpha": alpha, "objective": value,
                                           "armijo_threshold": threshold, "accepted": accepted})
                if accepted:
                    b = proposal
                    row["accepted_parent"] = array_hash(b)
                    break
            if not accepted:
                if status == "running":
                    status = "line_search_failed"
                break
    except Exception as exc:
        status = "exception"
        trace.append({"exception": type(exc).__name__, "message": str(exc)})
    if checkpoint:
        checkpoint(b, trace, status)
    return b, {"status": status, "trace": trace, "factorizations": factorization_count,
               "wall_seconds": time.perf_counter()-start_wall,
               "cpu_seconds": time.process_time()-start_cpu}


def metrics(data, b):
    q, logs = probabilities_and_logs(data.x, parameter(data, b))
    correct = int(np.sum(q.argmax(axis=1) == data.y))
    return {"mean_nll": float(-np.dot(data.w, logs[np.arange(len(data.y)), data.y])/data.weight),
            "correct": correct, "rows": len(data.y), "accuracy": correct/len(data.y)}, q
