"""Full finite-law moment gradient and strict empirical Armijo improvement."""

import math

import numpy as np


def frozen_copy(parameters):
    result = {}
    for key, value in parameters.items():
        array = np.asarray(value)
        if array.dtype != np.float64 or not np.isfinite(array).all():
            raise ValueError("Expected finite F64 parameters: " + key)
        result[key] = array.copy()
        result[key].setflags(write=False)
    return result


class FullBatchMoment:
    """Chunking controls memory only; every call covers the complete training set."""
    def __init__(self, joint, data, margin, batch_rows=32):
        self.joint, self.data, self.margin, self.batch_rows = joint, data, margin, batch_rows
        self.work = {"full_value_calls": 0, "full_gradient_calls": 0,
                     "batch_calls_attempted": 0, "batch_calls_completed": 0,
                     "value_rows_completed": 0, "gradient_rows_completed": 0}

    def _run(self, parameters, derivatives, collect=False):
        count = len(self.data["id"])
        if count == 0 or self.batch_rows < 1:
            raise ValueError("A nonempty population and positive chunk size are required")
        self.work["full_gradient_calls" if derivatives else "full_value_calls"] += 1
        gradient = {key: np.zeros_like(value) for key, value in parameters.items()} if derivatives else None
        values, parts = [], []
        for start in range(0, count, self.batch_rows):
            stop = min(start + self.batch_rows, count)
            self.work["batch_calls_attempted"] += 1
            value, batch_gradient, rows = self.joint.batch_objective(parameters, self.data["x"][start:stop],
                self.data["target"][start:stop], self.data["label"][start:stop], self.margin,
                objective="moment", derivatives=derivatives)
            if not math.isfinite(value) or value <= 0:
                raise FloatingPointError("Invalid complete-batch moment")
            values.append(value * (stop - start))
            if derivatives:
                if set(batch_gradient) != set(parameters):
                    raise ValueError("Gradient parameter keys differ")
                for key in gradient:
                    if batch_gradient[key].shape != parameters[key].shape or not np.isfinite(batch_gradient[key]).all():
                        raise FloatingPointError("Invalid gradient block: " + key)
                    gradient[key] += batch_gradient[key] * ((stop - start) / count)
            if collect:
                parts.append(rows)
            self.work["batch_calls_completed"] += 1
            self.work["gradient_rows_completed" if derivatives else "value_rows_completed"] += stop - start
        value = math.fsum(values) / count
        rows = {key: np.concatenate([part[key] for part in parts]) for key in parts[0]} if collect else None
        return value, gradient, rows

    def value(self, parameters):
        return self._run(parameters, False)[0]

    def value_gradient(self, parameters):
        value, gradient, _ = self._run(parameters, True)
        return value, gradient

    def value_rows(self, parameters):
        value, _, rows = self._run(parameters, False, True)
        return value, rows

    def dense_ledger(self):
        value_rows, gradient_rows = self.work["value_rows_completed"], self.work["gradient_rows_completed"]
        return {**self.work, "completed_forward_dense_macs": (value_rows + gradient_rows) * 132072,
                "completed_reverse_dense_macs": gradient_rows * 260048,
                "scope": "Completed dense products only; failed-call partial work, nonlinearities, copies, reductions and I/O excluded; attempted calls separately retained"}


def improve(initial, initial_value, oracle, contract, emit=None, save_gradient=None, save_candidate=None):
    """Return a non-worsening visited point; the caller performs one final full recheck."""
    if (not 0 < contract["armijo_c"] < 1 or not 0 < contract["backtrack_factor"] < 1
            or not math.isfinite(contract["initial_step"]) or contract["initial_step"] <= 0
            or type(contract["max_iterations"]) is not int or not 1 <= contract["max_iterations"] <= 16
            or type(contract["maximum_trials_per_iteration"]) is not int
            or not 1 <= contract["maximum_trials_per_iteration"] <= 21):
        raise ValueError("Invalid bounded Armijo contract")
    for name in ("minimum_strict_moment_decrease", "gradient_norm_tolerance", "fixed_objective_consistency_tolerance"):
        if not math.isfinite(contract[name]) or contract[name] < 0:
            raise ValueError("Invalid nonnegative optimization tolerance: " + name)
    current, current_value = frozen_copy(initial), float(initial_value)
    if not math.isfinite(current_value) or current_value <= 0:
        raise ValueError("Invalid initial moment")
    history, accepted_steps, status = [], 0, "iteration_budget_exhausted"

    def record(item):
        history.append(item)
        if emit is not None:
            emit(item)

    for iteration in range(contract["max_iterations"]):
        value, gradient = oracle.value_gradient(current)
        if not math.isfinite(value) or abs(value - current_value) > contract["fixed_objective_consistency_tolerance"]:
            raise AssertionError("The frozen full objective changed at the current parameters")
        if set(gradient) != set(current) or any(gradient[k].shape != current[k].shape or gradient[k].dtype != np.float64
                                               or not np.isfinite(gradient[k]).all() for k in current):
            raise FloatingPointError("Invalid full gradient")
        squared_norm = math.fsum(float(np.sum(g * g)) for g in gradient.values())
        if not math.isfinite(squared_norm):
            raise FloatingPointError("Full gradient norm is not representable")
        norm = math.sqrt(squared_norm)
        if save_gradient is not None:
            save_gradient(iteration, gradient)
        record({"event": "full_gradient", "iteration": iteration, "moment": value,
                "previous_accepted_moment": current_value, "gradient_norm": norm})
        if norm <= contract["gradient_norm_tolerance"]:
            status = "gradient_tolerance"
            break
        accepted = False
        for exponent in range(contract["maximum_trials_per_iteration"]):
            alpha = contract["initial_step"] * contract["backtrack_factor"] ** exponent
            rhs = value - contract["armijo_c"] * alpha * squared_norm
            record({"event": "trial_started", "iteration": iteration, "exponent": exponent,
                    "step": alpha, "armijo_rhs": rhs, "previous_accepted_moment": current_value})
            trial, trial_value, failure = {}, None, None
            with np.errstate(over="ignore", invalid="ignore"):
                for key in current:
                    trial[key] = current[key] - alpha * gradient[key]
            if any(not np.isfinite(value).all() for value in trial.values()):
                failure = "Nonfinite trial parameter"
            else:
                trial = frozen_copy(trial)
                try:
                    proposed = float(oracle.value(trial))
                    if math.isfinite(proposed) and proposed > 0:
                        trial_value = proposed
                    else:
                        failure = "Nonfinite or nonpositive trial moment"
                except FloatingPointError as error:
                    failure = type(error).__name__ + ": " + str(error)
            accepted = (trial_value is not None and trial_value <= rhs
                        and trial_value < current_value - contract["minimum_strict_moment_decrease"])
            record({"event": "trial", "iteration": iteration, "exponent": exponent, "step": alpha,
                    "armijo_rhs": rhs, "previous_accepted_moment": current_value,
                    "trial_moment": trial_value, "accepted": bool(accepted), "rejection_failure": failure})
            if accepted:
                previous = current_value
                current, current_value = trial, trial_value
                accepted_steps += 1
                if save_candidate is not None:
                    save_candidate(accepted_steps, current)
                record({"event": "accepted", "iteration": iteration, "accepted_step": accepted_steps,
                        "moment": current_value, "strict_decrease": previous - current_value, "step": alpha})
                break
        if not accepted:
            status = "no_acceptable_step"
            break
    if current_value > initial_value:
        raise AssertionError("Recorded empirical monotonicity was violated")
    return {"parameters": current, "recorded_final_moment": current_value, "initial_moment": float(initial_value),
            "accepted_steps": accepted_steps, "status": status, "history": history,
            "guarantee_scope": "Recorded fixed-training moments only; no population or global-parameter guarantee"}
