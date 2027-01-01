"""Coupled cost controller plus fixed-H ALE population dynamics.

The controller sees each cell's dimensionless active first moment. Its
equilibrium boundary is a target; the physical boundary relaxes toward it.
Observations use the actual boundary and FIFO clock. Physical parameters,
grid sizes, clocks and initialization are fixed.
"""
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
import sys
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "fixed_upper_cost_20261222"))
sys.path.insert(0, str(BASE / "fixed_upper_temporal_20261222"))
from coupled import CoupledLayer, frozen
from temporal import State, TemporalCell


@dataclass(frozen=True)
class Sequence:
    operator: tuple
    inputs: np.ndarray
    parameters: dict
    initial: tuple
    equilibria: tuple
    steps: tuple
    observations: tuple
    features: np.ndarray
    events: np.ndarray
    work: dict


class ClosedLoop:
    """Research population network with an analytic discrete-time reverse.

    A tanh parameterization keeps coupling within the proved cost budget.
    There is no straight-through derivative, mass clipping or renormalization.
    The reverse differentiates the stated time discretization and mathematical
    controller equilibrium, not the branches of their floating-point solvers.
    """
    profile = "hepta.hcsn.fixed-H.coupled-ale.closed-loop.research.v1"

    def __init__(self, *, models=None, bins=16, delay_bins=4, input_size=2,
                 relaxation=5.0):
        if not isinstance(delay_bins, int) or isinstance(delay_bins, bool) or delay_bins < 1:
            raise ValueError("positive integer delay grid required")
        self.controller = CoupledLayer(models=models, input_size=input_size)
        self.n, self.input_size = self.controller.n, input_size
        self.dt = self.controller.models[0].delay/delay_bins
        self.cells = tuple(TemporalCell(m, bins=bins, dt=self.dt, relaxation=relaxation)
                           for m in self.controller.models)
        # The target box and every relaxed boundary must admit the entire
        # reset stencil. The reset coordinate is monotone in the boundary,
        # so checking both endpoints covers their convex hull.
        for cell, model, lo, hi in zip(self.cells, self.controller.models,
                                       self.controller.lower, self.controller.upper):
            for cost in (lo, hi):
                cell.reset_deposit(self.controller.inverse(model, cost).boundary)
        self.initial = tuple(c.initial(self.controller.inverse(m, (lo+hi)/2).boundary)
                             for c, m, lo, hi in zip(self.cells, self.controller.models,
                                                   self.controller.lower, self.controller.upper))

    def default_parameters(self):
        p = self.controller.default_parameters()
        p["raw_coupling"] = np.arctanh(p.pop("W")/self.controller.coupling_cap)
        return {k: np.array(p[k], copy=True) for k in sorted(p)}

    def configuration(self):
        layer = self.controller
        return (self.profile, self.n, self.input_size,
                tuple(c.configuration() for c in self.cells),
                tuple(layer.lower), tuple(layer.upper), tuple(layer.x_lower),
                layer.bound_inflation, layer.rho_limit)

    def parameters(self, supplied):
        defaults = self.default_parameters()
        if set(supplied) != set(defaults):
            raise ValueError("closed-loop parameter names mismatch")
        out = {k: frozen(supplied[k]) for k in defaults}
        if any(out[k].shape != defaults[k].shape for k in defaults):
            raise ValueError("closed-loop parameter shapes mismatch")
        actual = {k: v for k, v in out.items() if k != "raw_coupling"}
        actual["W"] = self.controller.coupling_cap*np.tanh(out["raw_coupling"])
        self.controller.parameters(actual)
        return MappingProxyType(out), actual

    def run(self, inputs, parameters=None, *, initial=None):
        u = frozen(inputs)
        if u.ndim != 2 or u.shape[1] != self.input_size or len(u) < 1:
            raise ValueError("inputs must be a nonempty time-by-input matrix")
        p, actual = self.parameters(self.default_parameters() if parameters is None else parameters)
        states = self.initial if initial is None else tuple(initial)
        if len(states) != self.n:
            raise ValueError("one population state per cell required")
        states = tuple(c.state(s.boundary, s.active, s.refractory) for c, s in zip(self.cells, states))
        start_states = states
        totals = np.array([s.active.sum()+s.refractory.sum() for s in states])
        scalar_start = self.controller.scalar_solves_total
        solve_start = sum(c.forward_solves for c in self.cells)
        eqs, steps, observations, features, events = [], [], [], [], []
        mass_error, iteration_count = 0.0, 0
        for sample in u:
            controller_state = np.array([c.y@s.active for c, s in zip(self.cells, states)])
            eq = self.controller.solve(controller_state, sample, actual)
            stage = tuple(c.step(s, b) for c, s, b in zip(self.cells, states, eq.fields.boundary))
            states = tuple(t.after for t in stage)
            obs = tuple(c.observations(s) for c, s in zip(self.cells, states))
            mass_error = max(mass_error, float(np.max(np.abs(
                [s.active.sum()+s.refractory.sum()-total for s, total in zip(states, totals)]))))
            iteration_count += eq.iterations
            eqs.append(eq)
            steps.append(stage)
            observations.append(obs)
            features.append([o.value for o in obs])
            events.append([t.events for t in stage])
        work = dict(timesteps=len(u), cells=self.n,
                    scalar_inverse_calls=self.controller.scalar_solves_total-scalar_start,
                    population_linear_solves=sum(c.forward_solves for c in self.cells)-solve_start,
                    controller_iterations=iteration_count, maximum_mass_error=mass_error,
                    maximum_controller_residual=max(q.residual for q in eqs),
                    maximum_population_residual=max(t.forward_residual for st in steps for t in st))
        return Sequence(self.configuration(), u, p, start_states, tuple(eqs), tuple(steps), tuple(observations),
                        frozen(features), frozen(events), work)

    def vjp(self, sequence, *, observations=None, events=None, terminal=None):
        if sequence.operator != self.configuration():
            raise ValueError("sequence belongs to a different closed-loop operator configuration")
        t_count = len(sequence.inputs)
        obs_bar = frozen(np.zeros((t_count, self.n, 2)) if observations is None else observations)
        event_bar = frozen(np.zeros((t_count, self.n)) if events is None else events)
        if obs_bar.shape != sequence.features.shape or event_bar.shape != sequence.events.shape:
            raise ValueError("sequence cotangent shapes mismatch")
        if terminal is None:
            bars = [dict(boundary=0.0, active=np.zeros(c.bins), refractory=np.zeros(c.ages))
                    for c in self.cells]
        else:
            if len(terminal) != self.n:
                raise ValueError("one terminal cotangent per cell required")
            bars = [dict(boundary=float(q.boundary), active=frozen(q.active).copy(),
                         refractory=frozen(q.refractory).copy()) for q in terminal]
            if any(not np.isfinite(q["boundary"]) or q["active"].shape != (c.bins,)
                   or q["refractory"].shape != (c.ages,) for q, c in zip(bars, self.cells)):
                raise ValueError("invalid terminal cotangent")
        gradients = {k: np.zeros_like(v) for k, v in sequence.parameters.items()}
        input_bar = np.zeros_like(sequence.inputs)
        temporal_max, coupled_max, coupled_condition = 0.0, 0.0, 0.0
        solve_start = sum(c.adjoint_solves for c in self.cells)
        for index in reversed(range(t_count)):
            target_bar = np.zeros(self.n)
            old_bars = []
            for i, (cell, step, obs, bar) in enumerate(zip(
                    self.cells, sequence.steps[index], sequence.observations[index], bars)):
                addition = cell.observation_pullback(obs, obs_bar[index, i])
                seed = {k: bar[k]+addition[k] for k in ("boundary", "active", "refractory")}
                old = cell.pullback(step, **seed, events=event_bar[index, i])
                target_bar[i] = old.pop("target_boundary")
                temporal_max = max(temporal_max, old.pop("adjoint_residual"))
                old_bars.append(old)
            controller = self.controller.vjp(sequence.equilibria[index], boundary=target_bar)
            cg = controller["gradients"]
            for key in gradients:
                if key == "raw_coupling":
                    gradients[key] += (cg["W"]*self.controller.coupling_cap
                                       *(1-np.tanh(sequence.parameters[key])**2))
                else:
                    gradients[key] += cg[key]
            for i, cell in enumerate(self.cells):
                old_bars[i]["active"] += cell.y*cg["s"][i]
            input_bar[index] = cg["u"]
            bars = old_bars
            coupled_max = max(coupled_max, controller["adjoint_residual_l1"])
            coupled_condition = max(coupled_condition, controller["matrix_condition_inf"])
        if any(not np.isfinite(g).all() for g in [input_bar, *gradients.values()]):
            raise ArithmeticError("closed-loop reverse exceeded floating-point range")
        return dict(parameters=gradients, inputs=input_bar,
                    initial=tuple(State(q["boundary"], frozen(q["active"]), frozen(q["refractory"]))
                                  for q in bars),
                    work=dict(population_adjoint_solves=sum(c.adjoint_solves for c in self.cells)-solve_start,
                              controller_adjoint_solves=t_count,
                              maximum_population_adjoint_residual=temporal_max,
                              maximum_controller_adjoint_residual=coupled_max,
                              maximum_controller_condition_inf=coupled_condition))
