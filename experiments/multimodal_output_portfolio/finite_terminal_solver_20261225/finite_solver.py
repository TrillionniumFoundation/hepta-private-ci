"""A fixed, completely charged enumeration of finite terminal candidates."""
from dataclasses import dataclass
import numpy as np
import solver_kernel as kernel
from solver_problem import ETA, readonly


class WorkFailure(RuntimeError):
    def __init__(self, cause, ledger):
        super().__init__(str(cause))
        self.cause = cause
        self.ledger = tuple(dict(row) for row in ledger)


@dataclass(frozen=True)
class SolveResult:
    problem: object
    plan: object
    plan_sha256: str
    admission: dict
    evaluations: tuple
    initial_was_external: bool
    selected: np.ndarray
    selection_gap: np.ndarray
    residual_squared: np.ndarray
    units: np.ndarray
    fee: np.ndarray
    ledger: tuple

    @property
    def final(self):
        return self.evaluations[-1]

    def validate(self):
        self.problem.validate()
        if self.plan.digest() != self.plan_sha256 or len(self.evaluations) != self.plan.steps+1:
            raise ValueError("Execution plan or trace changed")
        if any(item.problem is not self.problem for item in self.evaluations):
            raise ValueError("An evaluation belongs to another exact problem")


@dataclass(frozen=True)
class Cotangent:
    owner: SolveResult
    values: np.ndarray
    outputs: np.ndarray


@dataclass(frozen=True)
class EmitSettlement:
    owner: SolveResult
    terminal_value: np.ndarray
    additional_emit_fee: np.ndarray
    root_loss: float
    context_weights: np.ndarray
    cotangent: Cotangent


def solve(problem, plan, initial=None):
    admission = plan.admit(problem)
    n, c, k, d = problem.shape
    external = initial is not None
    point = np.full((n, c, d), .5) if initial is None else np.array(initial, dtype=np.float64, copy=True)
    if point.shape != (n, c, d) or not np.all(np.isfinite(point)) or np.any(point < 0) or np.any(point > 1):
        raise ValueError("Initial output has the wrong shape or leaves the unit box")
    ledger = [{"kind": "external_input_tariff", "units": n*plan.external_units,
               "actual_posterior_estimator_executed": False}]
    for candidate in problem.candidate_ids:
        ledger.append({"kind": "candidate_setup", "candidate": candidate,
                       "units": n*plan.setup_units_per_candidate})
    evaluations = []
    try:
        for step in range(plan.steps+1):
            entries = []
            for candidate in problem.candidate_ids:
                row = {"kind": "support_scan", "step": step, "candidate": candidate,
                       "contexts": n, "support_visits": n*k, "distance_coordinates": n*k*d,
                       "weighted_mean_coordinates": n*k*d, "exponentials": n*k,
                       "units": n*k, "status": "started"}
                ledger.append(row)
                entries.append(row)
            try:
                cache = kernel.evaluate(problem, point)
            except (ValueError, FloatingPointError) as exc:
                for row in entries:
                    row["status"] = "failed_attempt"
                raise WorkFailure(exc, ledger) from exc
            for row in entries:
                row["status"] = "completed"
            evaluations.append(cache)
            if step < plan.steps:
                alpha = admission["alpha"]
                point = (1-alpha)*cache.point+alpha*cache.target_mean
                for candidate in problem.candidate_ids:
                    ledger.append({"kind": "coordinate_update", "step": step, "candidate": candidate,
                                   "coordinates": n*d, "units": n*d*plan.update_units_per_coordinate})
        residual_entries = []
        for candidate in problem.candidate_ids:
            row = {"kind": "final_residual", "candidate": candidate,
                   "coordinates": n*d, "units": n*d*plan.residual_units_per_coordinate,
                   "status": "started"}
            ledger.append(row)
            residual_entries.append(row)
        try:
            residual = kernel.weighted_squared_norm(cache.point-cache.target_mean, problem.weights)
        except (ValueError, FloatingPointError) as exc:
            for row in residual_entries:
                row["status"] = "failed_attempt"
            raise WorkFailure(exc, ledger) from exc
        for row in residual_entries:
            row["status"] = "completed"
    except WorkFailure:
        raise
    except (ValueError, FloatingPointError) as exc:
        raise WorkFailure(exc, ledger) from exc
    render = np.asarray(plan.render_units, dtype=np.int64)
    scores = cache.value+plan.price_per_unit*(admission["common_units_per_context"]+render)
    for candidate in problem.candidate_ids:
        ledger.append({"kind": "candidate_comparison", "candidate": candidate,
                       "units": n*plan.comparison_units_per_candidate})
    indices = np.arange(c)
    orders = [np.lexsort((indices, render, scores[row])) for row in range(n)]
    selected = np.asarray([order[0] for order in orders], dtype=np.int64)
    gap = np.zeros(n) if c == 1 else np.array([scores[row, order[1]]-scores[row, order[0]]
                                              for row, order in enumerate(orders)])
    units = admission["common_units_per_context"]+render[selected]
    for row, selected_index in enumerate(selected):
        ledger.append({"kind": "selected_render_tariff", "context": row,
                       "candidate": problem.candidate_ids[selected_index],
                       "units": int(render[selected_index]), "actual_codec_executed": False})
    if sum(row["units"] for row in ledger) != int(units.sum()) or np.any(units > plan.max_units_per_context):
        raise AssertionError("The complete work ledger failed reconciliation")
    return SolveResult(problem, plan, plan.digest(), admission, tuple(evaluations), external,
                       readonly(selected, np.int64), readonly(gap), readonly(residual),
                       readonly(units, np.int64), readonly(units*plan.price_per_unit),
                       tuple(dict(row) for row in ledger))


def cotangent(result, values, outputs=None):
    result.validate()
    values = np.asarray(values, dtype=np.float64)
    outputs = np.zeros_like(result.final.point) if outputs is None else np.asarray(outputs, dtype=np.float64)
    if values.shape != result.final.value.shape or outputs.shape != result.final.point.shape:
        raise ValueError("Finite execution cotangent shape mismatch")
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(outputs)):
        raise ValueError("Nonfinite finite execution cotangent")
    return Cotangent(result, readonly(values), readonly(outputs))


def settle_emit(result, additional_emit_fee=0., require_unique_for_gradient=True):
    result.validate()
    n, c, _, _ = result.problem.shape
    extra = np.broadcast_to(np.asarray(additional_emit_fee, dtype=np.float64), (n,)).copy()
    if not np.all(np.isfinite(extra)) or np.any(extra < 0):
        raise ValueError("Additional Emit fees must be finite nonnegative declared constants")
    if require_unique_for_gradient and c > 1 and np.any(result.selection_gap <= 0):
        raise ValueError("A tied candidate has no declared unique-branch gradient")
    losses = result.final.value[np.arange(n), result.selected]+result.fee+extra
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        scores = ETA*losses
        shifted = np.exp(scores-scores.max())
    if not np.all(np.isfinite(scores)) or not np.all(np.isfinite(shifted)) or np.any(shifted == 0):
        raise FloatingPointError("A positive context exponential weight vanished or became nonfinite")
    weights = shifted/shifted.sum()
    if not np.all(np.isfinite(weights)) or np.any(weights <= 0):
        raise FloatingPointError("A positive normalized context weight vanished or became nonfinite")
    root_loss = float((scores.max()+np.log(shifted.mean()))/ETA)
    value_bar = np.zeros((n, c))
    value_bar[np.arange(n), result.selected] = weights
    return EmitSettlement(result, readonly(-losses), readonly(extra), root_loss,
                          readonly(weights), cotangent(result, value_bar))
