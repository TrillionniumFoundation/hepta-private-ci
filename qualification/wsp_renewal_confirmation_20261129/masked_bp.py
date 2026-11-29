"""Q147-only wrapper around the pinned original soft-policy value gradient."""
import math
import time
import numpy as np

MAX_UPDATES = 128
TEMPERATURE, PENALTY, RELATIVE_STEP = .1, .001, .25
TRAIN_FRACTION, IMPROVEMENT_TOL = .75, 1e-12


class TrainingSliceExpired(TimeoutError):
    pass


def allowance(v2_cpu, active_cpu):
    """The sources are whole-parent recorded costs, not isolated solver time."""
    values = [float(v2_cpu), float(active_cpu)]
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("finite nonnegative completed/failed parent costs required")
    seconds = min(120., math.ceil(4 * max(values)) / 4)
    if seconds <= 0:
        raise ValueError("positive frozen parent CPU allowance required")
    return seconds


def mask_gradient(gradient):
    result = np.array(gradient, dtype=np.float64, copy=True)
    if result.shape != (4, 49) or not np.isfinite(result).all():
        raise ValueError("finite original readout gradient required")
    result[3] = 0
    return result


def represented_bytes(rows):
    return np.ascontiguousarray(rows, dtype="<f8").tobytes()


def optimize_q(forest, anchor, radius, seconds, phase_started, check_radius,
               project, *, clock=time.process_time):
    """Return an incumbent; the later whole-phase gate can still force KEEP.

    phase_started must precede input loading and Forest construction. This
    function cannot certify the final all-cost CPU or hard-policy quality gate.
    The original Forest and project function are injected from SHA-pinned source.
    """
    started = clock()
    anchor = np.array(anchor, dtype=np.float64, copy=True)
    if (anchor.shape != (4, 49) or not np.isfinite(anchor).all()
            or not math.isfinite(radius) or radius <= 0
            or not math.isfinite(seconds) or not 0 < seconds <= 120
            or not math.isfinite(phase_started) or phase_started > started):
        raise ValueError("fixed finite parent/radius/phase clock profile required")
    protected = represented_bytes(anchor[3])
    before = dict(forest.counters())
    work = dict(objective_calls_attempted=0, objective_calls_completed_in_slice=0,
                objective_calls_completed_late=0, radius_checks_attempted=0,
                proposal_updates_attempted=0, proposal_updates_completed=0)
    trace, best_rows, best_objective, best_utility = [], anchor.copy(), None, None
    current_rows, best_step = anchor.copy(), 0
    status, error = "MAX_UPDATES_COMPLETED", None

    def budget():
        if clock() - phase_started > TRAIN_FRACTION * seconds:
            raise TrainingSliceExpired("fixed training slice; preserve only earlier completed incumbent")

    def objective(rows):
        budget()
        if represented_bytes(rows[3]) != protected:
            raise ArithmeticError("protected Belief bytes changed")
        work["radius_checks_attempted"] += 1
        check_radius(anchor, rows)
        budget()
        work["objective_calls_attempted"] += 1
        result = forest.evaluate(rows, anchor, radius, TEMPERATURE, PENALTY, True)
        if clock() - phase_started > TRAIN_FRACTION * seconds:
            work["objective_calls_completed_late"] += 1
            raise TrainingSliceExpired("completed objective missed fixed training deadline")
        value, utility = float(result["objective"]), float(result["utility"])
        if not math.isfinite(value) or not math.isfinite(utility):
            raise ArithmeticError("nonfinite original objective")
        mask_gradient(result["gradient"])
        work["objective_calls_completed_in_slice"] += 1
        return result

    try:
        current = objective(current_rows)
        best_objective, best_utility = float(current["objective"]), float(current["utility"])
        for step in range(MAX_UPDATES):
            budget()
            gradient = mask_gradient(current["gradient"])
            norm = float(np.linalg.norm(gradient))
            if not math.isfinite(norm):
                raise ArithmeticError("nonfinite Q-only gradient norm")
            if norm == 0:
                status = "ZERO_Q_GRADIENT"
                break
            rate = RELATIVE_STEP * radius / math.sqrt(1 + step / 16)
            candidate = project(anchor, current_rows + rate * gradient / norm, radius)
            candidate = np.array(candidate, dtype=np.float64, copy=True)
            # Reassign the frozen bytes explicitly; signed zeros are part of the seal.
            candidate[3] = anchor[3]
            work["proposal_updates_attempted"] += 1
            current = objective(candidate)
            current_rows = candidate
            work["proposal_updates_completed"] += 1
            value = float(current["objective"])
            if value > best_objective + IMPROVEMENT_TOL:
                best_objective, best_utility = value, float(current["utility"])
                best_rows, best_step = current_rows.copy(), step + 1
            trace.append(dict(step=step + 1, objective=value,
                best_objective=best_objective, q_gradient_norm=norm,
                relative_rate=rate / radius, phase_cpu_seconds=clock() - phase_started))
    except TrainingSliceExpired as exc:
        status, error = "TRAINING_SLICE_STOPPED", str(exc)
    except Exception as exc:
        status, error = "FAILED_KEEP", repr(exc)
        best_rows, best_step, best_objective, best_utility = anchor.copy(), 0, None, None
    after = dict(forest.counters())
    report = dict(status=status, error=error, work=work, trace=trace, selected_step=best_step,
        selected_soft_objective=best_objective, selected_soft_utility=best_utility,
        original_forest_counters={key: after[key] - before[key] for key in before},
        core_cpu_seconds=clock() - started, phase_cpu_seconds=clock() - phase_started,
        parent_cpu_allowance=seconds, training_cpu_allowance=TRAIN_FRACTION * seconds,
        whole_phase_cpu_gate_passed=False, hard_policy_quality_gate_passed=False,
        frozen_belief_bytes=represented_bytes(best_rows[3]) == protected,
        method="Q-masked original analytic soft-value gradient PGD; not gradient-free",
        maximum_updates=MAX_UPDATES, fresh_worlds=0, production_promotions=0)
    return best_rows, report
