"""Full four-state phase-conditioned periodic shooting of the frozen HX ODE."""

import importlib.util
import json
from pathlib import Path
import time

import numpy as np


HERE = Path(__file__).resolve().parent
FEATURE_SOURCE = HERE.parent / "phase_network_20261230/feature_chart.py"
_SPEC = importlib.util.spec_from_file_location("phase_orbit_feature_chart", FEATURE_SOURCE)
FC = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(FC)
REFERENCE = HERE.parent / "phase_network_20261230/PERIODIC_TRAINING.json"
SCALES = FC.NETWORK.SCALES[FC.SELECTED]
PHASES = np.array([.25, .5, .75, 1.])
TARGET = np.array([[-.04, .01], [.03, -.015], [.06, .02], [-.01, .025]])
RESIDUAL_TOLERANCE = 2e-10
MAX_CORRECTIONS, MAX_BACKTRACKS = 8, 4


class OrbitFailure(RuntimeError):
    def __init__(self, message, trace):
        super().__init__(message)
        self.trace = trace


class IntegrationBudget:
    """Count every attempted complete flow integral; no silent budget extension."""

    def __init__(self, maximum_calls=180, maximum_seconds=480.):
        self.started = time.perf_counter()
        self.maximum_calls, self.maximum_seconds = maximum_calls, maximum_seconds
        self.calls = []

    def forward(self, adapter, eta, initial, period, *, segments=1, gradient=True, label=""):
        if (len(self.calls) >= self.maximum_calls
                or time.perf_counter() - self.started > self.maximum_seconds):
            raise RuntimeError("Declared integration budget exhausted before a flow call")
        started = time.perf_counter()
        net, old_duration = adapter.network, adapter.network.segment_duration
        row = {"label": label, "period": float(period), "segments": segments, "gradient": gradient}
        try:
            net.segment_duration = period / segments
            result = adapter.forward(eta, np.zeros(segments), initial=np.asarray(initial).reshape(2, 2),
                                     gradient=gradient)
            row.update(success=True, nfev=result["nfev"],
                       minimum_sampled_margin=result["minimum_sampled_log_distance"])
            return result
        except Exception as error:
            row.update(success=False, nfev=None, error=type(error).__name__ + ": " + str(error))
            raise
        finally:
            net.segment_duration = old_duration
            row["seconds"] = time.perf_counter() - started
            self.calls.append(row)


class PeriodicOrbit:
    """The fixed u=0 model; phase z1(0)=0 and upward crossing select a branch."""

    def __init__(self, budget=None, *, tolerance_factor=1.):
        self.budget = IntegrationBudget() if budget is None else budget
        reference = json.loads(REFERENCE.read_text())
        self.adapter = FC.FeaturePhaseNetwork(maturity=1., coupon_ref=6.39,
                                              rtol=3e-12 * tolerance_factor,
                                              atol=3e-14 * tolerance_factor)
        self.adapter.network.gains = np.array(reference["gains"])
        self.base_eta = np.array(reference["baseline_eta"])
        self.reference_seed = np.r_[np.array(reference["initial_state"]).reshape(4),
                                    reference["reference_cycle"]["period"]]
        self.point_flow_calls = 0

    def cells(self, eta):
        net = self.adapter.network
        theta = net.chart.to_theta(self.adapter._expand(eta))
        return [FC.NETWORK.CachedFinancialCell(row, net.chart, asset, False, "full")
                for row, asset in zip(theta, net.reference_assets)]

    def flow(self, state, cells):
        self.point_flow_calls += 1
        return self.adapter.network._flow(state, 0., cells, False)[0]

    @staticmethod
    def inside_branch(unknown):
        return bool(np.isfinite(unknown).all() and 20. <= unknown[4] <= 22.
                    and np.max(abs(unknown[:4])) <= 2.)

    def solve(self, eta, seed=None, *, label="orbit"):
        if np.iscomplexobj(eta) or (seed is not None and np.iscomplexobj(seed)):
            raise ValueError("Real orbit coordinates and seed required")
        eta = np.asarray(eta, dtype=float)
        unknown = self.reference_seed.copy() if seed is None else np.asarray(seed, dtype=float).copy()
        if eta.shape != (2, 7) or unknown.shape != (5,) or not np.isfinite(eta).all():
            raise ValueError("Expected eta[2,7] and finite seed[5]")
        cells, trace = self.cells(eta), []
        for iteration in range(MAX_CORRECTIONS + 1):
            if not self.inside_branch(unknown):
                raise OrbitFailure("Initial state or period left the declared branch", trace)
            flow0 = self.flow(unknown[:4], cells)
            if flow0[0] <= .02:
                raise OrbitFailure("Phase section lost the declared positive crossing", trace)
            result = self.budget.forward(self.adapter, eta, unknown[:4], unknown[4],
                                         gradient=True, label=label + ":jacobian")
            endpoint = result["states"][-1]
            residual = np.r_[endpoint - unknown[:4], unknown[0]]
            sensitivity = result["sensitivities"][-1]
            monodromy, parameter = sensitivity[:, -4:], sensitivity[:, :14]
            final_flow = self.flow(endpoint, cells)
            bordered = np.zeros((5, 5))
            bordered[:4, :4], bordered[:4, 4], bordered[4, 0] = monodromy - np.eye(4), final_flow, 1.
            singular_values = np.linalg.svd(bordered, compute_uv=False)
            norm = float(np.max(abs(residual)))
            record = {"iteration": iteration, "unknown": unknown.copy(), "residual": residual.copy(),
                      "residual_max_abs": norm, "phase_crossing": float(flow0[0]),
                      "smallest_bordered_singular_value": float(singular_values[-1]),
                      "bordered_condition_number": float(singular_values[0] / singular_values[-1]),
                      "trials": []}
            trace.append(record)
            if singular_values[-1] <= 1e-8:
                raise OrbitFailure("Bordered shooting Jacobian is numerically unresolved", trace)
            if norm <= RESIDUAL_TOLERANCE:
                derivatives = np.linalg.solve(bordered, -np.vstack([parameter, np.zeros((1, 14))]))
                multipliers = np.linalg.eigvals(monodromy)
                return {"eta": eta.copy(), "unknown": unknown.copy(), "initial": unknown[:4].reshape(2, 2),
                        "period": float(unknown[4]), "endpoint": endpoint.copy(), "residual": residual,
                        "residual_max_abs": norm, "phase_crossing": float(flow0[0]),
                        "bordered": bordered, "monodromy": monodromy, "parameter_flow": parameter,
                        "initial_jacobian": derivatives[:4], "period_gradient": derivatives[4].reshape(2, 7),
                        "implicit_linear_residual": float(np.max(abs(bordered @ derivatives
                                                                     + np.vstack([parameter, np.zeros((1, 14))])))),
                        "singular_values": singular_values,
                        "floquet": [{"real": float(x.real), "imag": float(x.imag), "modulus": float(abs(x)),
                                     "distance_to_one": float(abs(x - 1))} for x in multipliers],
                        "guaranteed_lower_bounds": result["guaranteed_log_distance_lower_bounds"],
                        "minimum_sampled_log_distance": result["minimum_sampled_log_distance"],
                        "trace": trace}
            if iteration == MAX_CORRECTIONS:
                raise OrbitFailure("Declared Newton correction budget exhausted", trace)
            direction = np.linalg.solve(bordered, -residual)
            accepted = False
            for backtrack in range(MAX_BACKTRACKS + 1):
                step = 2. ** -backtrack
                candidate = unknown + step * direction
                trial = {"step": step, "unknown": candidate.copy(), "accepted": False}
                record["trials"].append(trial)
                if not self.inside_branch(candidate):
                    trial["rejection"] = "outside_declared_branch"
                    continue
                if self.flow(candidate[:4], cells)[0] <= .02:
                    trial["rejection"] = "phase_crossing"
                    continue
                try:
                    forward = self.budget.forward(self.adapter, eta, candidate[:4], candidate[4],
                                                   gradient=False, label=label + ":trial")
                except ValueError as error:
                    trial["rejection"] = str(error)
                    continue
                new_residual = np.r_[forward["states"][-1] - candidate[:4], candidate[0]]
                new_norm = float(np.max(abs(new_residual)))
                trial["residual_max_abs"] = new_norm
                if new_norm <= (1 - 1e-4 * step) * norm:
                    unknown, accepted, trial["accepted"] = candidate, True, True
                    break
                trial["rejection"] = "insufficient_residual_decrease"
            if not accepted:
                raise OrbitFailure("All declared Newton backtracking steps rejected", trace)

    def sample(self, eta, orbit, *, gradient=True, label="phase_samples"):
        """At fixed normalized phases, include initial-state and period motion."""
        result = self.budget.forward(self.adapter, eta, orbit["initial"], orbit["period"],
                                     segments=4, gradient=gradient, label=label)
        states = result["states"]
        residual = states[:, 2:] - TARGET
        output = {"states": states, "loss": .5 * float(np.mean(residual ** 2)),
                  "phase_sample_closure_max_abs": float(np.max(abs(states[-1] - orbit["initial"].reshape(4)))),
                  "minimum_sampled_log_distance": result["minimum_sampled_log_distance"],
                  "guaranteed_lower_bounds": result["guaranteed_log_distance_lower_bounds"]}
        if not gradient:
            return output
        cells = self.cells(eta)
        full, fixed_initial, fixed_period, fixed_both = [], [], [], []
        period_gradient = orbit["period_gradient"].reshape(14)
        for phase, state, sensitivity in zip(PHASES, states, result["sensitivities"]):
            direct = sensitivity[:, :14]
            initial_term = sensitivity[:, -4:] @ orbit["initial_jacobian"]
            period_term = np.outer(phase * self.flow(state, cells), period_gradient)
            full.append(direct + initial_term + period_term)
            fixed_initial.append(direct + period_term)
            fixed_period.append(direct + initial_term)
            fixed_both.append(direct)
        full = np.array(full)

        def pull(jacobian):
            return np.einsum("ti,tij->j", residual / residual.size,
                             np.asarray(jacobian)[:, 2:]).reshape(2, 7)

        output.update(phase_jacobian=full, gradient=pull(full),
                      frozen_initial_gradient=pull(fixed_initial),
                      frozen_period_gradient=pull(fixed_period),
                      frozen_initial_and_period_gradient=pull(fixed_both))
        return output
