"""Failure-accounted runner for subsequent panels; does not rewrite the frozen panel."""
from time import perf_counter, process_time
import numpy as np
from scipy.optimize import minimize
from torch_backend import TorchCoupled


class BudgetStop(RuntimeError):
    pass


class Budget:
    def __init__(self, model, protocol):
        self.model, self.protocol = model, protocol
        self.start, self.cpu = perf_counter(), process_time()
        self.calls = self.completed = self.q_calls = self.q_completed = 0
        self.best, self.theta = float("inf"), None
        self.history, self.q_history = [], []

    def guard(self, filtering=True):
        if filtering and self.calls >= self.protocol["max_full_filter_calls"]:
            raise BudgetStop("full_filter_cap")
        if perf_counter()-self.start >= self.protocol["max_train_seconds"]:
            raise BudgetStop("training_wall_cap")

    def evaluate(self, function, weights, kind):
        self.guard()
        self.calls += 1
        started, cpu = perf_counter(), process_time()
        row = dict(attempt=self.calls, kind=kind, status="failed")
        try:
            result = function(weights)
            if kind == "counts":
                value = float(-np.log(result["evidence"]).sum()+.5*self.model.lam*np.dot(weights,weights))
            else:
                value = float(result[0] if kind == "gradient" else result)
            if not np.isfinite(value):
                raise ArithmeticError("non-finite completed objective")
            self.completed += 1
            if value < self.best:
                self.best, self.theta = value, np.array(weights,copy=True)
            row.update(status="completed", objective=value, best_objective=self.best)
            return result
        except Exception as error:
            row.update(error_type=type(error).__name__, error=str(error))
            raise
        finally:
            row.update(seconds=perf_counter()-self.start, call_seconds=perf_counter()-started,
                       call_cpu_seconds=process_time()-cpu)
            self.history.append(row)

    def conditional(self, function, weights, counts):
        self.guard(False)
        self.q_calls += 1
        started, cpu = perf_counter(), process_time()
        row = dict(attempt=self.q_calls, status="failed")
        try:
            result = function(weights, counts)
            if not np.isfinite(result[0]) or not np.isfinite(result[1]).all():
                raise ArithmeticError("non-finite conditional result")
            self.q_completed += 1
            row.update(status="completed", objective=float(result[0]))
            return result
        except Exception as error:
            row.update(error_type=type(error).__name__, error=str(error))
            raise
        finally:
            row.update(call_seconds=perf_counter()-started, call_cpu_seconds=process_time()-cpu)
            self.q_history.append(row)


def fit(current, method, initial, protocol):
    """Preserve best completed state and incurred work even when a native call fails."""
    setup_start = perf_counter()
    backend = TorchCoupled(current) if method == "torch_lbfgsb" else current
    objective, counts, surrogate = current.objective, current.source_counts, current.surrogate
    tracker = Budget(current, protocol)
    setup = tracker.start-setup_start
    weights = np.array(initial,dtype=float)
    lower, upper = np.array(protocol["lower"]), np.array(protocol["upper"])
    iterations, status, updates, failure = 0, "outer_iteration_cap", [], None
    try:
        if method == "source_em":
            current.objective = lambda w: tracker.evaluate(objective,w,"value")
            current.source_counts = lambda w: tracker.evaluate(counts,w,"counts")
            current.surrogate = lambda w,c: tracker.conditional(surrogate,w,c)
            for _ in range(protocol["max_outer_iterations"]):
                weights, audit = current.em_step(weights,lower,upper,**protocol["conditional_mstep"])
                updates.append(audit)
                iterations += 1
        elif method in ("analytic_lbfgsb", "torch_lbfgsb"):
            function = backend.evaluate if method == "torch_lbfgsb" else backend.objective_gradient
            answer = minimize(lambda w: tracker.evaluate(function,w,"gradient"),weights,jac=True,
                method="L-BFGS-B",bounds=list(zip(lower,upper)),
                options={**protocol["lbfgsb"],"maxiter":protocol["max_outer_iterations"]})
            iterations,status = int(answer.nit),str(answer.message)
        else:
            raise ValueError("explicit supported optimizer required")
    except BudgetStop as stop:
        status = str(stop)
    except Exception as error:
        status = "failed"
        failure = dict(error_type=type(error).__name__, error=str(error))
    finally:
        if method == "source_em":
            current.objective, current.source_counts, current.surrogate = objective, counts, surrogate
    return dict(method=method, parameters=None if tracker.theta is None else tracker.theta.tolist(),
        objective=None if tracker.theta is None else tracker.best,
        full_filter_attempts=tracker.calls,full_filter_completed=tracker.completed,
        conditional_q_attempts=tracker.q_calls,conditional_q_completed=tracker.q_completed,
        training_seconds=perf_counter()-tracker.start,training_cpu_seconds=process_time()-tracker.cpu,
        setup_seconds=setup,iterations=iterations,status=status,failure=failure,
        history=tracker.history,q_history=tracker.q_history,updates=updates)
