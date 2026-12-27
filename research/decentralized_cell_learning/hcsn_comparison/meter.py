"""Count the original HCSN implementation without changing its source files."""
from collections import Counter

import numpy as np
import tangent
from fixed_upper import FixedUpperModel


class BudgetExhausted(RuntimeError):
    pass


class Monitor:
    def __init__(self, rollout_limit):
        self.work = tangent.Work()
        self.extra = {}
        self.events = []
        self.independent = Counter()
        self.role = "model_setup"
        self.training = False
        self.training_rollouts = 0
        self.rollout_limit = rollout_limit
        self.maximum_root_residual = 0.0
        self.minimum_root_slope = float("inf")

    def add(self, role, **values):
        self.extra.setdefault(role, Counter()).update(values)

    def __enter__(self):
        self.originals = (tangent.forward, tangent.MovingImplicit.step,
                          tangent.MovingImplicit.pullback, FixedUpperModel.solve_cost,
                          FixedUpperModel.cost_excess_from_gap)
        forward, step, _, solve_cost, cost_excess = self.originals

        def counted_forward(task, theta, work, **options):
            if self.training:
                if self.training_rollouts >= self.rollout_limit:
                    self.add("training/budget", rejected_rollout_admissions=1)
                    raise BudgetExhausted("fixed training rollout budget exhausted")
                self.training_rollouts += 1
            previous = self.role
            self.role = options.get("role", "forward")
            event = {"role": self.role, "training": self.training,
                     "theta": np.asarray(theta).tolist(), "linearize": options.get("linearize", False)}
            try:
                trace = forward(task, theta, work, **options)
                size = sum(x.nbytes for x in vars(trace).values() if isinstance(x, np.ndarray))
                record = self.extra.setdefault(self.role, Counter())
                record["maximum_retained_trace_array_bytes"] = max(
                    record["maximum_retained_trace_array_bytes"], size)
                event.update(status="completed", loss=trace.loss,
                             maximum_root_residual=trace.maximum_root_residual)
                return trace
            except Exception as error:
                event.update(status="failed", error=f"{type(error).__name__}: {error}")
                raise
            finally:
                self.events.append(event)
                self.role = previous

        def counted_step(operator, *args, **kwargs):
            self.independent["step_calls"] += 1
            try:
                value = step(operator, *args, **kwargs)
            except Exception:
                self.independent["failed_steps"] += 1
                raise
            self.independent["completed_steps"] += 1
            self.independent["successful_step_root_evaluations"] += value.function_evaluations
            self.maximum_root_residual = max(self.maximum_root_residual, abs(value.root_residual))
            self.minimum_root_slope = min(self.minimum_root_slope, value.root_slope)
            return value

        def forbidden_pullback(*args, **kwargs):
            self.independent["existing_cell_pullback_calls"] += 1
            raise AssertionError("use explicit adjoint, not the existing cell pullback")

        def counted_cost(model, *args, **kwargs):
            self.add(self.role, cost_inverse_calls=1)
            return solve_cost(model, *args, **kwargs)

        def counted_excess(model, *args, **kwargs):
            self.add(self.role, cost_excess_evaluations=1)
            return cost_excess(model, *args, **kwargs)

        tangent.forward = counted_forward
        tangent.MovingImplicit.step = counted_step
        tangent.MovingImplicit.pullback = forbidden_pullback
        FixedUpperModel.solve_cost = counted_cost
        FixedUpperModel.cost_excess_from_gap = counted_excess
        return self

    def __exit__(self, *args):
        (tangent.forward, tangent.MovingImplicit.step, tangent.MovingImplicit.pullback,
         FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap) = self.originals

    def snapshot(self):
        totals = self.work.totals()
        return {
            "roles": self.work.snapshot(), "totals": totals,
            "extra_roles": {k: dict(v) for k, v in self.extra.items()},
            "independent_step_meter": dict(self.independent),
            "ledger_matches": all(totals[k] == self.independent[k] for k in (
                "step_calls", "completed_steps", "failed_steps", "successful_step_root_evaluations")),
            "root_accounting": self.work.root_accounting(),
            "training_rollouts": self.training_rollouts,
            "maximum_root_residual": self.maximum_root_residual,
            "minimum_root_slope": self.minimum_root_slope if np.isfinite(self.minimum_root_slope) else None,
        }
