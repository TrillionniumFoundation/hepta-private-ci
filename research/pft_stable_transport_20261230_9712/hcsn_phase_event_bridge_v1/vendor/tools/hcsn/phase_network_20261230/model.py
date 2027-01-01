"""Two continuously coupled HX/adaptation cells and their variational ODE.

Financial constants are cached per parameter tuple. Values and derivatives
reuse the existing full R11 kernel. This forced coupled system does not inherit
the separate autonomous cell's Hopf theorem.
"""

import importlib.util
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp


GAUGE_SOURCE = Path(__file__).resolve().parents[1] / "parameter_gauge_20261230/gauge.py"
_SPEC = importlib.util.spec_from_file_location("phase_network_gauge", GAUGE_SOURCE)
GAUGE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(GAUGE)
HX = GAUGE.HX
SCALES = np.array([.006, .004, .025, .04, .04, .002, .3, 2.])


class CachedFinancialCell:
    """Complete fixed-asset derivatives, including endogenous boundary motion."""

    def __init__(self, theta, chart, reference_asset, gradient, derivative_mode):
        self.gradient, self.derivative_mode = gradient, derivative_mode
        basis = np.eye(10) if gradient else np.zeros((10, 0))
        self.state_basis = basis[-1]
        self.model = HX.FullHX([HX.Dual(value, basis[index]) for index, value in enumerate(theta)])
        self.boundary = float(self.model.b.v)
        self.pull = np.zeros((9, 8))
        self.pull[GAUGE.SELECTED, np.arange(8)] = chart.scale
        self.boundary_gradient = self.model.b.g[:9] @ self.pull if gradient else None
        self.boundary_partial_model = None
        if gradient and derivative_mode == "frozen_boundary":
            self.boundary_partial_model = HX.FullHX([HX.Dual(value, np.zeros(1)) for value in theta])
            self.boundary_partial_model.b = HX.Dual(self.boundary, np.ones(1))
        self.reference = self.primitive(reference_asset)

    def primitive(self, asset):
        if not np.isfinite(asset) or asset <= self.boundary:
            raise ValueError("The continuous network requires V > b")
        model = self.model
        x = HX.log(HX.Dual(asset, self.state_basis) / model.b)
        equity = model.equity(x)
        _, risk = model.first_hit(x, model.m)
        if equity.v < 0:
            raise ValueError("Negative continuation equity")
        q = risk - equity / (equity + model.b)
        if not self.gradient:
            return float(q.v), None, None
        parameter = q.g[:9] @ self.pull
        if self.boundary_partial_model is not None:
            other = self.boundary_partial_model
            distance = HX.log(HX.Dual(asset, np.zeros(1)) / other.b)
            other_equity = other.equity(distance)
            _, other_risk = other.first_hit(distance, other.m)
            partial = other_risk - other_equity / (other_equity + other.b)
            parameter -= partial.g[0] * self.boundary_gradient
        return float(q.v), parameter, float(q.g[-1])


class PhaseNetwork:
    """Two cells, four signed states, piecewise-constant external input.

    A_ref is fixed at construction. Inputs change only at fixed segment times;
    states and sensitivities remain continuous across those times.
    """

    def __init__(self, *, maturity=1., segment_duration=.7, rtol=2e-9, atol=2e-11):
        if not np.isfinite([segment_duration, rtol, atol]).all() or min(segment_duration, rtol, atol) <= 0:
            raise ValueError("Positive finite durations and tolerances required")
        self.chart = GAUGE.FixedMaturity(maturity)
        self.segment_duration, self.rtol, self.atol = segment_duration, rtol, atol
        baseline_boundary = HX.evaluate(HX.BASE, .3, coordinate="log_distance")[0][0]
        self.reference_assets = baseline_boundary * np.exp([.30, .34])
        self.initial = np.array([[.08, -.02], [-.05, .01]])
        self.width, self.input_gain, self.coupling = .08, .04, .05
        self.gains = np.array([5.9, 5.2])
        self.epsilon, self.adaptation = .1, 1.

    def _flow(self, state, external, cells, gradient):
        signal_values, signal_y, signal_p, signal_u = [], [], [], []
        margins = []
        for layer, cell in enumerate(cells):
            z = state[2 * layer]
            log_asset = -self.width * np.tanh(z) + self.input_gain * external
            if layer:
                log_asset += self.coupling * signal_values[0]
            asset = self.reference_assets[layer] * np.exp(log_asset)
            value, parameter, asset_partial = cell.primitive(asset)
            signal_values.append(value - cell.reference[0])
            margins.append(np.log(asset / cell.boundary))
            if gradient:
                log_y = np.zeros(4)
                log_y[2 * layer] = -self.width * (1 - np.tanh(z) ** 2)
                log_p = np.zeros(16)
                log_u = self.input_gain
                if layer:
                    log_y += self.coupling * signal_y[0]
                    log_p += self.coupling * signal_p[0]
                    log_u += self.coupling * signal_u[0]
                signal_y.append(asset_partial * asset * log_y)
                parameter_partial = asset_partial * asset * log_p
                parameter_partial[8 * layer:8 * (layer + 1)] += parameter - cell.reference[1]
                signal_p.append(parameter_partial)
                signal_u.append(asset_partial * asset * log_u)
        flow = np.empty(4)
        fy, fp, fu = np.zeros((4, 4)), np.zeros((4, 16)), np.zeros(4)
        for layer in range(2):
            zi, ai = 2 * layer, 2 * layer + 1
            flow[zi] = -state[zi] + self.gains[layer] * signal_values[layer] - state[ai]
            flow[ai] = self.epsilon * (state[zi] - self.adaptation * state[ai])
            if gradient:
                fy[zi] = self.gains[layer] * signal_y[layer]
                fy[zi, zi] -= 1
                fy[zi, ai] -= 1
                fy[ai, zi], fy[ai, ai] = self.epsilon, -self.epsilon * self.adaptation
                fp[zi] = self.gains[layer] * signal_p[layer]
                fu[zi] = self.gains[layer] * signal_u[layer]
        return flow, fy, fp, fu, np.array(margins)

    def forward(self, eta, inputs, *, initial=None, gradient=False, derivative_mode="full"):
        if np.iscomplexobj(eta) or np.iscomplexobj(inputs) or (initial is not None and np.iscomplexobj(initial)):
            raise ValueError("Real parameters, inputs and initial states required")
        eta, inputs = np.asarray(eta, dtype=float), np.asarray(inputs, dtype=float)
        initial = self.initial.copy() if initial is None else np.asarray(initial, dtype=float)
        if eta.shape != (2, 8) or inputs.ndim != 1 or not len(inputs) or initial.shape != (2, 2):
            raise ValueError("Expected eta[2,8], a nonempty input vector and initial[2,2]")
        if not np.isfinite(inputs).all() or not np.isfinite(initial).all():
            raise ValueError("Finite real inputs and initial states required")
        if derivative_mode not in ("full", "frozen_boundary"):
            raise ValueError("Unknown derivative mode")
        theta = self.chart.to_theta(eta)
        cells = [CachedFinancialCell(row, self.chart, asset, gradient, derivative_mode)
                 for row, asset in zip(theta, self.reference_assets)]
        boundaries = np.array([cell.boundary for cell in cells])
        lower_bounds = np.log(self.reference_assets / boundaries) - self.width - self.input_gain * np.max(np.abs(inputs))
        lower_bounds[1] -= 2 * abs(self.coupling)
        if np.min(lower_bounds) <= .01:
            raise ValueError("The whole bounded asset chart must remain inside the declared continuation margin")
        columns = 16 + len(inputs) + 4
        sensitivity = np.zeros((4, columns))
        sensitivity[:, -4:] = np.eye(4)
        current = initial.reshape(4).copy()
        if gradient:
            current = np.concatenate([current, sensitivity.reshape(-1)])
        states, sensitivities, sampled_margins, nfev = [], [], [], 0
        duration = self.segment_duration
        for segment, external in enumerate(inputs):
            def rhs(_time, augmented):
                flow, fy, fp, fu, margins = self._flow(augmented[:4], external, cells, gradient)
                sampled_margins.append(margins)
                if not gradient:
                    return flow
                tangent = augmented[4:].reshape(4, columns)
                source = np.zeros((4, columns))
                source[:, :16] = fp
                source[:, 16 + segment] = fu
                return np.concatenate([flow, (fy @ tangent + source).reshape(-1)])

            solution = solve_ivp(rhs, (segment * duration, (segment + 1) * duration), current,
                                 method="DOP853", rtol=self.rtol, atol=self.atol,
                                 max_step=duration / 2, first_step=duration / 4)
            if not solution.success:
                raise RuntimeError(solution.message)
            current = solution.y[:, -1]
            nfev += solution.nfev
            states.append(current[:4].copy())
            if gradient:
                sensitivities.append(current[4:].reshape(4, columns).copy())
        return dict(states=np.array(states), sensitivities=np.array(sensitivities) if gradient else None,
                    canonical_theta=theta, boundaries=boundaries, nfev=nfev,
                    minimum_sampled_log_distance=float(np.min(sampled_margins)),
                    guaranteed_log_distance_lower_bounds=lower_bounds)

    def loss(self, eta, inputs, target, *, initial=None, gradient=False, derivative_mode="full"):
        if np.iscomplexobj(target):
            raise ValueError("Real target required")
        result = self.forward(eta, inputs, initial=initial, gradient=gradient, derivative_mode=derivative_mode)
        target = np.asarray(target, dtype=float)
        result["prediction"] = result["states"][:, 2:]
        if target.shape != result["prediction"].shape or not np.isfinite(target).all():
            raise ValueError("Finite target must match the second-layer segment-end trajectory")
        residual = result["prediction"] - target
        result["loss"] = .5 * float(np.mean(residual * residual))
        if gradient:
            pull = np.einsum("ti,tij->j", residual / residual.size, result["sensitivities"][:, 2:])
            result["gradient"] = pull[:16].reshape(2, 8)
            result["input_gradient"] = pull[16:16 + len(inputs)]
            result["initial_gradient"] = pull[-4:].reshape(2, 2)
        return result
