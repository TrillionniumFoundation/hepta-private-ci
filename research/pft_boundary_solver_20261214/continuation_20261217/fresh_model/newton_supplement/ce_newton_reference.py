"""Supplementary same-objective CE Newton-PCG reference; no model or dataset IO.

This is independent of the frozen v5 LBFGS worker. PCG uses the common
quadratic penalty as its preconditioner, and all acceptance checks use the
original delta-coordinate Frobenius gradient. Complement logits remain in
the full-vocabulary normalizer. All heavy oracle calls share one budget.
"""
import math
import time
import numpy as np

class OracleBudget(RuntimeError):
    pass

class Ledger:
    def __init__(self, maximum=10000, postfit_reserve=2):
        if maximum < postfit_reserve + 2:
            raise ValueError("budget cannot hold initial/final checks")
        self.maximum = int(maximum)
        self.postfit_reserve = int(postfit_reserve)
        self.counts = {"objective_gradient": 0, "hessian_vector": 0,
                       "directional_projection": 0, "line_difference": 0}

    def take(self, kind, final=False):
        limit = self.maximum - self.postfit_reserve - (0 if final else 1)
        if sum(self.counts.values()) >= limit:
            raise OracleBudget("shared oracle budget exhausted; final check reserved")
        self.counts[kind] += 1

def finite(value, ndim, name):
    value = np.asarray(value, dtype=np.float64)
    if value.ndim != ndim or not value.size or not np.isfinite(value).all():
        raise ValueError("invalid finite " + name)
    return np.ascontiguousarray(value)

def logsumexp(value):
    maximum = np.max(value, axis=1)
    return maximum + np.log(np.sum(np.exp(value - maximum[:, None]), axis=1))

class FullVocabularyNewton:
    def __init__(self, hidden, editable_logits, rest_logsumexp, columns,
                 protection_gram, regularizer, beta):
        self.h = finite(hidden, 2, "hidden")
        self.z = finite(editable_logits, 2, "editable logits")
        self.rest = finite(rest_logsumexp, 1, "complement normalizer")
        self.gp = finite(protection_gram, 2, "protection Gram")
        self.columns = np.asarray(columns, dtype=np.int64)
        self.n, self.d = self.h.shape
        if self.z.shape[0] != self.n or self.rest.shape != (self.n,):
            raise ValueError("row shapes differ")
        self.k = self.z.shape[1]
        if self.columns.shape != (self.n,) or np.any(self.columns < 0) or np.any(self.columns >= self.k):
            raise ValueError("target outside writable columns")
        if self.gp.shape != (self.d, self.d):
            raise ValueError("protection Gram shape differs")
        self.regularizer = float(regularizer)
        self.beta = float(beta)
        if not math.isfinite(self.regularizer) or self.regularizer <= 0:
            raise ValueError("regularizer must be positive")
        if not math.isfinite(self.beta) or self.beta < 0:
            raise ValueError("protection weight must be nonnegative")
        # This is exactly the derivative of delta : Gp delta / 2.
        self.q = self.beta * (self.gp + self.gp.T) / 2
        self.q.flat[::self.d + 1] += self.regularizer
        start = time.perf_counter()
        self.factor = np.linalg.cholesky(self.q)
        self.preconditioner_seconds = time.perf_counter() - start

    def precondition(self, residual):
        return np.linalg.solve(self.factor.T, np.linalg.solve(self.factor, residual))

    def state(self, delta, ledger=None, final=False):
        if ledger is not None:
            ledger.take("objective_gradient", final=final)
        scores = self.z + self.h @ delta
        normalizer = np.logaddexp(self.rest, logsumexp(scores))
        probabilities = np.exp(scores - normalizer[:, None])
        qdelta = self.q @ delta
        nll = normalizer - scores[np.arange(self.n), self.columns]
        objective = float(np.mean(nll) + np.sum(delta * qdelta) / 2)
        errors = probabilities.copy()
        errors[np.arange(self.n), self.columns] -= 1
        gradient = self.h.T @ errors / self.n + qdelta
        if not math.isfinite(objective) or not np.isfinite(gradient).all():
            raise ValueError("nonfinite original objective or gradient")
        return {"objective": objective, "gradient": gradient,
                "probabilities": probabilities, "scores": scores,
                "normalizer": normalizer, "qdelta": qdelta}

    def hvp(self, state, direction, ledger=None):
        if ledger is not None:
            ledger.take("hessian_vector")
        projected = self.h @ direction
        probabilities = state["probabilities"]
        coupled = probabilities * (projected - np.sum(probabilities * projected, axis=1)[:, None])
        result = self.h.T @ coupled / self.n + self.q @ direction
        if not np.isfinite(result).all():
            raise ValueError("nonfinite full-vocabulary Hessian-vector product")
        return result

    def direction_data(self, direction, ledger=None):
        if ledger is not None:
            ledger.take("directional_projection")
        projected = self.h @ direction
        qdirection = self.q @ direction
        if not np.isfinite(projected).all() or not np.isfinite(qdirection).all():
            raise ValueError("nonfinite line-search projection")
        return projected, qdirection

    def line_difference(self, state, direction, projected, qdirection, alpha, ledger=None):
        if ledger is not None:
            ledger.take("line_difference")
        update = alpha * projected
        bounded = np.clip(update, -40.0, 40.0)
        relative = np.sum(state["probabilities"] * np.expm1(bounded), axis=1)
        safe = (np.max(np.abs(update), axis=1) < 40.0) & (relative > -0.5)
        normalizer_change = np.log1p(np.maximum(relative, -0.5))
        outside = ~safe
        if np.any(outside):
            new_normalizer = np.logaddexp(self.rest[outside],
                logsumexp(state["scores"][outside] + update[outside]))
            normalizer_change[outside] = new_normalizer - state["normalizer"][outside]
        ce_difference = float(np.mean(normalizer_change - update[np.arange(self.n), self.columns]))
        penalty_difference = (alpha * float(np.sum(direction * state["qdelta"]))
                              + alpha * alpha * float(np.sum(direction * qdirection)) / 2)
        difference = ce_difference + penalty_difference
        if not math.isfinite(difference):
            raise ValueError("nonfinite local objective difference")
        return difference

    def pcg_direction(self, state, forcing, maximum, ledger):
        right = -state["gradient"]
        solution = np.zeros_like(right)
        residual = right.copy()
        z = self.precondition(residual)
        rz = float(np.sum(residual * z))
        if rz < 0 or not math.isfinite(rz):
            raise ValueError("invalid preconditioned residual")
        initial_norm = math.sqrt(rz)
        target = forcing * initial_norm
        if initial_norm == 0:
            return solution, {"iterations": 0, "true_residual_frobenius": 0.0,
                              "true_preconditioned_residual": 0.0, "forcing": forcing}
        direction = z.copy()
        restarts = 0
        smallest_curvature = None
        for index in range(maximum):
            product = self.hvp(state, direction, ledger)
            curvature = float(np.sum(direction * product))
            if curvature <= 0 or not math.isfinite(curvature):
                raise ValueError("PCG lost positive curvature")
            smallest_curvature = curvature if smallest_curvature is None else min(smallest_curvature, curvature)
            step = rz / curvature
            solution += step * direction
            residual -= step * product
            znew = self.precondition(residual)
            rznew = float(np.sum(residual * znew))
            if rznew < 0 or not math.isfinite(rznew):
                raise ValueError("invalid PCG residual norm")
            if math.sqrt(rznew) <= target:
                # A fresh true residual, not the recurrence, checks inexact solve quality.
                residual = right - self.hvp(state, solution, ledger)
                znew = self.precondition(residual)
                rznew = float(np.sum(residual * znew))
                if rznew < 0 or not math.isfinite(rznew):
                    raise ValueError("invalid true PCG residual norm")
                if math.sqrt(rznew) <= target:
                    return solution, {"iterations": index + 1, "forcing": forcing,
                        "initial_preconditioned_residual": initial_norm,
                        "true_preconditioned_residual": math.sqrt(rznew),
                        "true_residual_frobenius": float(np.linalg.norm(residual)),
                        "minimum_observed_positive_curvature": smallest_curvature,
                        "true_residual_restarts": restarts, "forcing_met": True}
                direction = znew.copy()
                rz = rznew
                restarts += 1
                continue
            direction = znew + (rznew / rz) * direction
            rz = rznew
        raise RuntimeError("PCG iteration limit before true forcing condition")

    def fit(self, maximum_iterations=2000, maximum_oracles=10000,
            maximum_cg_iterations=4096, maximum_backtracks=60,
            tolerance=1e-7):
        start = time.perf_counter()
        ledger = Ledger(maximum_oracles, postfit_reserve=2)
        delta = np.zeros((self.d, self.k), dtype=np.float64)
        trace = []
        failure = None
        initial = None
        initial_norm = None
        phase = "initial_objective_gradient"
        try:
            initial = self.state(delta, ledger)
            initial_norm = float(np.linalg.norm(initial["gradient"]))
            if not math.isfinite(initial_norm):
                initial_norm = None
                raise ValueError("initial gradient norm is outside finite FP64 range")
            denominator = max(1.0, initial_norm)
            phase = "initial_preconditioned_gradient"
            preconditioned_squared = float(np.sum(
                initial["gradient"] * self.precondition(initial["gradient"])))
            if not math.isfinite(preconditioned_squared) or preconditioned_squared < 0:
                raise ValueError("invalid initial preconditioned gradient norm")
            initial_preconditioned_norm = math.sqrt(preconditioned_squared)
        except (RuntimeError, ValueError, np.linalg.LinAlgError) as error:
            available_value = None if initial is None else initial["objective"]
            report = {
                "method": "supplementary_penalty_preconditioned_Newton_PCG_Armijo",
                "converged": False, "failure": type(error).__name__ + ": " + str(error),
                "failure_stage": phase, "terminal_evaluation_failure": None,
                "stop_reason": "initialization_failure_parameters_unchanged",
                "iterations_attempted": 0, "accepted_steps": 0,
                "initial_objective": available_value, "final_objective": available_value,
                "initial_gradient_frobenius": initial_norm, "gradient_frobenius": initial_norm,
                "relative_gradient": None if initial_norm is None else initial_norm / max(1.0, initial_norm),
                "strong_convexity_suboptimality_bound": None,
                "regularizer": self.regularizer, "beta": self.beta,
                "external_gradient_tolerance": tolerance,
                "maximum_iterations": maximum_iterations, "maximum_cg_iterations": maximum_cg_iterations,
                "maximum_backtracks": maximum_backtracks, "armijo_c1": 1e-4,
                "oracle_counts": dict(ledger.counts), "core_oracle_calls": sum(ledger.counts.values()),
                "maximum_total_oracle_calls": maximum_oracles,
                "reserved_postfit_objective_checks": 2,
                "initial_state_evaluated": initial is not None,
                "initial_preconditioner_succeeded": False,
                "terminal_evaluation_attempted": False,
                "terminal_point_recomputed": False,
                "last_accepted_state_preserved": True, "trace": [],
                "preconditioner_seconds": self.preconditioner_seconds,
                "fit_seconds_excluding_preconditioner": time.perf_counter() - start,
                "budget_scope": "Consumed oracle attempts are retained even when initialization fails; no terminal re-evaluation is claimed.",
                "scope": "Structured failed initialization only; unchanged parent parameters are not a qualified candidate."}
            return delta, report
        state = initial
        stopped = "maximum_newton_iterations"
        try:
            for iteration in range(maximum_iterations):
                norm = float(np.linalg.norm(state["gradient"]))
                if norm / denominator <= tolerance:
                    stopped = "original_external_gradient_gate"
                    break
                phase = "iteration_preconditioned_gradient"
                gradient_preconditioned_norm = math.sqrt(float(np.sum(state["gradient"] * self.precondition(state["gradient"]))))
                forcing = min(0.25, max(1e-10,
                    math.sqrt(gradient_preconditioned_norm / max(1.0, initial_preconditioned_norm))))
                record = {"iteration": iteration + 1, "before_objective": state["objective"],
                          "before_relative_gradient": norm / denominator}
                trace.append(record)
                phase = "pcg_direction"
                direction, cg = self.pcg_direction(state, forcing, maximum_cg_iterations, ledger)
                record["cg"] = cg
                phase = "descent_direction_check"
                slope = float(np.sum(state["gradient"] * direction))
                if slope >= 0 or not math.isfinite(slope):
                    raise ValueError("inexact Newton direction is not a descent direction")
                phase = "line_search"
                projected, qdirection = self.direction_data(direction, ledger)
                accepted = False
                for backtrack in range(maximum_backtracks):
                    alpha = math.ldexp(1.0, -backtrack)
                    difference = self.line_difference(state, direction, projected, qdirection, alpha, ledger)
                    if difference <= 1e-4 * alpha * slope:
                        candidate = delta + alpha * direction
                        if np.array_equal(candidate, delta):
                            raise ValueError("accepted step rounds to the unchanged parameter array")
                        phase = "candidate_objective_gradient"
                        candidate_state = self.state(candidate, ledger)
                        # Commit only after all computations of the candidate state succeed.
                        delta = candidate
                        state = candidate_state
                        record.update({"alpha": alpha, "backtracks": backtrack,
                                       "directional_derivative": slope,
                                       "local_objective_difference": difference,
                                       "after_objective": state["objective"],
                                       "after_relative_gradient": float(np.linalg.norm(state["gradient"])) / denominator,
                                       "accepted": True})
                        accepted = True
                        break
                if not accepted:
                    raise RuntimeError("Armijo backtracking limit")
            else:
                stopped = "maximum_newton_iterations"
        except (RuntimeError, ValueError, np.linalg.LinAlgError) as error:
            failure = type(error).__name__ + ": " + str(error)
            stopped = "failure_with_last_accepted_state_preserved"
        terminal_failure = None
        try:
            terminal = self.state(delta, ledger, final=True)
            final_norm = float(np.linalg.norm(terminal["gradient"]))
            final_value = terminal["objective"]
        except (RuntimeError, ValueError, np.linalg.LinAlgError) as error:
            terminal_failure = type(error).__name__ + ": " + str(error)
            final_norm = None
            final_value = None
        converged = bool(failure is None and terminal_failure is None
                         and final_norm / denominator <= tolerance)
        report = {"method": "supplementary_penalty_preconditioned_Newton_PCG_Armijo",
            "converged": converged, "failure": failure, "terminal_evaluation_failure": terminal_failure,
            "failure_stage": phase if failure is not None else None,
            "initial_state_evaluated": True, "initial_preconditioner_succeeded": True,
            "terminal_evaluation_attempted": True, "terminal_point_recomputed": terminal_failure is None,
            "stop_reason": stopped, "iterations_attempted": len(trace),
            "accepted_steps": sum(bool(row.get("accepted")) for row in trace),
            "initial_objective": initial["objective"], "final_objective": final_value,
            "initial_gradient_frobenius": initial_norm, "gradient_frobenius": final_norm,
            "relative_gradient": None if final_norm is None else final_norm / denominator,
            "strong_convexity_suboptimality_bound": None if final_norm is None else final_norm ** 2 / (2 * self.regularizer),
            "regularizer": self.regularizer, "beta": self.beta, "external_gradient_tolerance": tolerance,
            "maximum_iterations": maximum_iterations, "maximum_cg_iterations": maximum_cg_iterations,
            "maximum_backtracks": maximum_backtracks, "armijo_c1": 1e-4,
            "oracle_counts": dict(ledger.counts), "core_oracle_calls": sum(ledger.counts.values()),
            "maximum_total_oracle_calls": maximum_oracles, "reserved_postfit_objective_checks": 2,
            "last_accepted_state_preserved": True, "trace": trace,
            "preconditioner_seconds": self.preconditioner_seconds,
            "fit_seconds_excluding_preconditioner": time.perf_counter() - start,
            "budget_scope": "Initial/final gradient, all Hessian-vector products, direction projections, and line differences share one cap; two independent original-objective postchecks are reserved.",
            "scope": "NumPy FP64 reference for original full-vocabulary CE plus common quadratic penalties; no model inference, calibration or test selection."}
        return delta, report
