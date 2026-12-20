"""Weighted public-data objectives and an ordinary, fixed-budget linear control.

No dataset generator, calibration labels, confirmation labels, or owner admission
is accessible from this module. Products are counted as scalar multiply-reduce
terms, including dot-product norms; elementwise work is reported separately.
"""

from dataclasses import dataclass, field
import hashlib
import json

import numpy as np


def digest_array(value):
    value = np.ascontiguousarray(value)
    meta = json.dumps([value.dtype.str, list(value.shape)], separators=(",", ":"))
    return hashlib.sha256(meta.encode() + b"\0" + value.tobytes()).hexdigest()


def frozen(value, dtype=np.float64):
    result = np.array(value, dtype=dtype, copy=True, order="C")
    result.setflags(write=False)
    return result


@dataclass(frozen=True)
class Budget:
    gradient_loss_rows: int
    dense_mac: int

    def require(self, rows, mac):
        if any(type(v) is not int or v < 0 for v in
               (self.gradient_loss_rows, self.dense_mac, rows, mac)):
            raise ValueError("nonnegative integer budgets required")
        if rows > self.gradient_loss_rows or mac > self.dense_mac:
            raise ValueError("whole-candidate budget rejected before any model update")


@dataclass
class Ledger:
    events: list = field(default_factory=list)

    def record(self, operation, **counts):
        if not operation or any(type(v) is not int or v < 0 for v in counts.values()):
            raise ValueError("nonnegative executed operation counts required")
        self.events.append(dict(operation=operation, **counts))

    def totals(self):
        result = {}
        for event in self.events:
            for name, value in event.items():
                if name != "operation":
                    result[name] = result.get(name, 0) + value
        return result


class LinearFailure(RuntimeError):
    def __init__(self, message, receipt):
        super().__init__(message)
        self.receipt = receipt


@dataclass(frozen=True)
class Batch:
    episodes: np.ndarray
    labels: np.ndarray
    tasks: np.ndarray
    weights: np.ndarray
    mem_features: np.ndarray
    linear_features: np.ndarray
    declared_rows: int
    target_mass: tuple

    @property
    def rows(self):
        return len(self.labels)

    @property
    def identity(self):
        contents = {name: digest_array(getattr(self, name)) for name in
                    ("episodes", "labels", "tasks", "weights", "mem_features",
                     "linear_features")}
        contents.update(declared_rows=self.declared_rows, target_mass=self.target_mass)
        return hashlib.sha256(json.dumps(contents, sort_keys=True).encode()).hexdigest()


def public_features(episodes):
    """Only public six-frame, two-number episodes and observed contexts 0/1."""
    x = np.asarray(episodes, dtype=np.float64)
    if x.ndim != 3 or x.shape[1:] != (6, 5) or not np.isfinite(x).all():
        raise ValueError("finite [rows,6,5] public episodes required")
    contexts = x[:, 0, 2:]
    if (not np.all(x[:, :, 2:] == contexts[:, None, :])
            or not np.all((contexts == 0) | (contexts == 1))
            or not np.all(contexts.sum(axis=1) == 1)
            or np.any(contexts[:, 2] != 0)):
        raise ValueError("time-constant, public task-0/1 one-hot context required")
    tasks = np.argmax(contexts[:, :2], axis=1)
    mem = np.concatenate((x[:, 0, :2], contexts,
                          (contexts[:, :, None] * x[:, 0, None, :2]).reshape(-1, 6)),
                         axis=1)
    ordinary = np.zeros((len(x), 26), dtype=np.float64)
    base = np.concatenate((np.ones((len(x), 1)), x[:, :, :2].reshape(-1, 12)), axis=1)
    for task in (0, 1):
        ordinary[tasks == task, 13 * task:13 * (task + 1)] = base[tasks == task]
    return tasks, mem, ordinary


def prepare_batch(episodes, labels, target_mass, released=None, ledger=None):
    """Filter unavailable supervision before labels enter an objective.

    All-zero release masks make a defined no-supervision batch. Otherwise every
    positive-mass task must have released rows; missing tasks are never silently
    renormalized. Formal warmup uses {0:1}; replay uses {0:.5,1:.5}.
    """
    x = np.asarray(episodes, dtype=np.float64)
    y = np.asarray(labels)
    tasks, mem, ordinary = public_features(x)
    if y.shape != (len(x),) or y.dtype.kind not in "iu" or len(x) == 0:
        raise ValueError("nonempty integer labels aligned with public episodes required")
    released = np.ones(len(x), dtype=bool) if released is None else np.asarray(released)
    if released.dtype != bool or released.shape != (len(x),):
        raise ValueError("explicit boolean release mask required")
    masses = dict(target_mass)
    if (not masses or any(type(t) is not int or t not in (0, 1) for t in masses)
            or any(not np.isfinite(q) or q <= 0 for q in masses.values())
            or abs(sum(masses.values()) - 1.0) > 1e-15
            or np.any((y[released] != 0) & (y[released] != 1))):
        raise ValueError("normalized task masses and released binary labels required")
    active_tasks, active_y = tasks[released], y[released]
    weights = np.zeros(len(active_y), dtype=np.float64)
    if len(active_y):
        if set(active_tasks.tolist()) != set(masses):
            raise ValueError("released tasks must equal the declared target tasks")
        for task, mass in masses.items():
            selected = active_tasks == task
            weights[selected] = mass / int(selected.sum())
    if ledger is not None:
        ledger.record("public_features_and_release", source_rows=len(x),
                      released_labels=len(active_y),
                      public_context_feature_scalar_products=6 * len(x))
    return Batch(frozen(x[released]), frozen(active_y, np.int64),
                 frozen(active_tasks, np.int64), frozen(weights), frozen(mem[released]),
                 frozen(ordinary[released]), len(x), tuple(sorted(masses.items())))


def normalized_weights(weights, rows):
    a = np.asarray(weights, dtype=np.float64)
    if a.shape != (rows,) or not np.isfinite(a).all() or np.any(a < 0) or not np.any(a > 0):
        raise ValueError("finite nonnegative, nonzero aligned weights required")
    a = a / a.max()
    return a / a.sum()


def binary_loss_gradient(margin, labels, weights):
    """Weighted BCE and d(loss)/d(margin), with small correct-class tails retained."""
    s, y = np.asarray(margin, dtype=np.float64), np.asarray(labels)
    if s.ndim != 1 or not len(s) or y.shape != s.shape or not np.isfinite(s).all():
        raise ValueError("finite aligned margins required")
    if np.any((y != 0) & (y != 1)):
        raise ValueError("released binary labels required")
    a = normalized_weights(weights, len(s))
    signs = np.where(y == 1, -1.0, 1.0)
    signed = signs * s
    loss = float(a @ np.logaddexp(0.0, signed))
    gradient = a * signs * np.exp(-np.logaddexp(0.0, -signed))
    if not np.isfinite(loss) or not np.isfinite(gradient).all():
        raise FloatingPointError("nonfinite weighted loss or gradient")
    return loss, gradient


def two_logit_loss_gradient(logits, labels, weights):
    z = np.asarray(logits, dtype=np.float64)
    if z.shape != (len(labels), 2) or not np.isfinite(z).all():
        raise ValueError("finite binary logits required")
    with np.errstate(over="ignore", invalid="ignore"):
        margin = z[:, 1] - z[:, 0]
    loss, g = binary_loss_gradient(margin, labels, weights)
    return loss, np.stack((-g, g), axis=1)


def linear_budget(rows, steps):
    if any(type(v) is not int or v < 0 for v in (rows, steps)):
        raise ValueError("nonnegative rows and steps required")
    # Geometry: n row norms and a weighted dot. Each gradient iteration:
    # prediction, weighted BCE, L2 norm, X.T residual, and gradient norm.
    # Terminal observation has prediction, weighted BCE, and L2 norm only.
    return dict(gradient_loss_rows=rows * steps,
                dense_mac=rows * 27 + steps * (rows * 53 + 52) + rows * 27 + 26)


def fit_linear(parent_beta, batch, steps, budget, *, l2=0.1):
    ledger = Ledger()
    original = digest_array(np.asarray(parent_beta))
    try:
        return _fit_linear(parent_beta, batch, steps, budget, l2=l2, ledger=ledger)
    except Exception as error:
        if not ledger.events:
            raise
        raise LinearFailure(str(error), dict(status="failed", data=batch.identity,
                                             parent_unchanged=digest_array(np.asarray(parent_beta)) == original,
                                             costs=ledger.totals(), events=ledger.events)) from error


def _fit_linear(parent_beta, batch, steps, budget, *, l2, ledger):
    """Fixed steps on the declared weighted objective; no gate or early stopping."""
    beta = np.array(parent_beta, dtype=np.float64, copy=True)
    if beta.shape != (26,) or not np.isfinite(beta).all():
        raise ValueError("finite ordinary26 parent required")
    if type(steps) is not int or not 1 <= steps <= 4096 or not np.isfinite(l2) or l2 <= 0:
        raise ValueError("bounded positive steps and ridge parameter required")
    source_id = digest_array(beta)
    if not batch.rows:
        budget.require(0, 0)
        return beta, dict(status="no_supervision", source=source_id, result=source_id,
                          iterations=[], final=None, costs={}, events=[])
    estimate = linear_budget(batch.rows, steps)
    budget.require(**dict(rows=estimate["gradient_loss_rows"], mac=estimate["dense_mac"]))
    x, a, y = batch.linear_features, normalized_weights(batch.weights, batch.rows), batch.labels
    norms = np.einsum("ij,ij->i", x, x)
    ledger.record("training_feature_row_norms", dense_mac=batch.rows * 26)
    bound = float(0.25 * (a @ norms) + l2)
    ledger.record("weighted_trace_step_bound", dense_mac=batch.rows)
    if not np.isfinite(bound):
        raise FloatingPointError("training geometry exceeds finite range")
    rate, trace = 1.0 / bound, []
    for index in range(steps):
        margin = x @ beta
        ledger.record("ordinary_forward", dense_mac=batch.rows * 26, linear_forward_rows=batch.rows)
        loss, residual = binary_loss_gradient(margin, y, a)
        ledger.record("ordinary_weighted_loss", dense_mac=batch.rows, gradient_loss_rows=batch.rows)
        squared_parameter = float(beta @ beta)
        ledger.record("ordinary_parameter_norm", dense_mac=26)
        objective = loss + l2 * 0.5 * squared_parameter
        gradient = x.T @ residual + l2 * beta
        ledger.record("ordinary_backward", dense_mac=batch.rows * 26)
        squared = float(gradient @ gradient)
        ledger.record("ordinary_gradient_norm", dense_mac=26)
        if not np.isfinite(objective) or not np.isfinite(squared):
            raise FloatingPointError("ordinary objective/gradient is nonfinite")
        trace.append(dict(step=index, prediction_loss=loss, objective=objective,
                          gradient_squared=squared, parameter_sha256=digest_array(beta)))
        beta -= rate * gradient
        ledger.record("ordinary_parameter_update", linear_updates=1, linear_parameter_values_updated=26)
    final_margin = x @ beta
    ledger.record("ordinary_terminal_forward", dense_mac=batch.rows * 26, linear_forward_rows=batch.rows)
    final_loss, _ = binary_loss_gradient(final_margin, y, a)
    ledger.record("ordinary_terminal_loss", dense_mac=batch.rows, diagnostic_loss_rows=batch.rows)
    final_parameter_squared = float(beta @ beta)
    ledger.record("ordinary_terminal_parameter_norm", dense_mac=26)
    final = dict(prediction_loss=final_loss,
                 objective=final_loss + l2 * 0.5 * final_parameter_squared,
                 parameter_sha256=digest_array(beta))
    if ledger.totals()["dense_mac"] != estimate["dense_mac"]:
        raise AssertionError("ordinary measured product count differs from preflight")
    if digest_array(np.asarray(parent_beta, dtype=np.float64)) != source_id:
        raise AssertionError("parent changed during candidate training")
    return beta, dict(status="completed", source=source_id, result=digest_array(beta),
                      data=batch.identity, target_mass=batch.target_mass,
                      smoothness_bound=bound, learning_rate=rate, l2=l2,
                      iterations=trace, final=final, costs=ledger.totals(), events=ledger.events)
