"""Continuous adjoint of the frozen HX ODE on its forward dense trajectory.

Observations occur at fixed segment ends. This numerically differentiates the
continuous ODE loss, not the adaptive solver program. Stored dense trajectory
memory grows with the number of accepted forward steps.
"""

import importlib.util
from pathlib import Path
import time

import numpy as np
from scipy.integrate import solve_ivp


HERE = Path(__file__).resolve().parent
FEATURE_SOURCE = HERE.parent / "phase_network_20261230/feature_chart.py"
_SPEC = importlib.util.spec_from_file_location("phase_adjoint_feature_chart", FEATURE_SOURCE)
FC = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(FC)
SEVEN_COLUMNS = np.r_[FC.SELECTED, 8 + FC.SELECTED]


def dense_numeric_storage(dense_paths):
    """Unique NumPy backing bytes, excluding Python/solver and peak memory."""
    seen, backing = set(), {}

    def visit(value):
        if id(value) in seen:
            return
        seen.add(id(value))
        if isinstance(value, np.ndarray):
            owner = value
            while isinstance(owner.base, np.ndarray):
                owner = owner.base
            backing[id(owner)] = owner.nbytes
        elif isinstance(value, dict):
            for child in value.values():
                visit(child)
        elif isinstance(value, (list, tuple)):
            for child in value:
                visit(child)
        elif type(value).__module__.startswith("scipy.integrate") and hasattr(value, "__dict__"):
            visit(vars(value))

    visit(dense_paths)
    return {"numpy_backing_array_count": len(backing),
            "numpy_backing_array_bytes": int(sum(backing.values())),
            "scope": "Retained dense interpolation objects only; excludes Python overhead, solver work arrays and process peak memory."}


class PhaseAdjoint:
    """Seven parameters per cell, all segment inputs, and four initial states.

    An existing FeaturePhaseNetwork preserves fixed gains, maturity, coupon,
    reference assets and solver tolerances. No original source is modified.
    """

    def __init__(self, adapter=None, **network_options):
        if adapter is not None and network_options:
            raise ValueError("Use either an existing adapter or constructor options")
        self.adapter = FC.FeaturePhaseNetwork(**network_options) if adapter is None else adapter
        self.network, self.chart = self.adapter.network, self.adapter.chart

    def loss(self, eta, inputs, target, *, initial=None):
        started = time.perf_counter()
        net = self.network
        if (np.iscomplexobj(eta) or np.iscomplexobj(inputs) or np.iscomplexobj(target)
                or (initial is not None and np.iscomplexobj(initial))):
            raise ValueError("Real parameters, inputs, targets and initial states required")
        eta = np.asarray(eta, dtype=float)
        inputs, target = np.asarray(inputs, dtype=float), np.asarray(target, dtype=float)
        initial = net.initial.copy() if initial is None else np.asarray(initial, dtype=float)
        if (eta.shape != (2, 7) or inputs.ndim != 1 or not len(inputs)
                or initial.shape != (2, 2) or target.shape != (len(inputs), 2)):
            raise ValueError("Expected eta[2,7], nonempty inputs[N], target[N,2], initial[2,2]")
        if not all(np.isfinite(value).all() for value in (eta, inputs, target, initial)):
            raise ValueError("All numeric inputs must be finite")
        theta = net.chart.to_theta(self.adapter._expand(eta))
        cells = [FC.NETWORK.CachedFinancialCell(row, net.chart, asset, False, "full")
                 for row, asset in zip(theta, net.reference_assets)]
        boundaries = np.array([cell.boundary for cell in cells])
        lower = np.log(net.reference_assets / boundaries) - net.width - net.input_gain * np.max(abs(inputs))
        lower[1] -= 2 * abs(net.coupling)
        if np.min(lower) <= .01:
            raise ValueError("The whole bounded asset chart must remain inside the declared continuation margin")
        setup_seconds = time.perf_counter() - started
        duration, current = net.segment_duration, initial.reshape(4).copy()
        dense_paths, states, forward_rows = [], [], []
        forward_minimum = np.inf
        forward_started = time.perf_counter()
        for segment, external in enumerate(inputs):
            def rhs(_time, state):
                nonlocal forward_minimum
                flow, _, _, _, margins = net._flow(state, external, cells, False)
                forward_minimum = min(forward_minimum, float(np.min(margins)))
                return flow

            left, right = segment * duration, (segment + 1) * duration
            solution = solve_ivp(rhs, (left, right), current, method="DOP853", dense_output=True,
                                 rtol=net.rtol, atol=net.atol, max_step=duration / 2,
                                 first_step=duration / 4)
            if not solution.success or not np.isfinite(solution.y).all():
                raise RuntimeError("Forward dense solve failed: " + solution.message)
            current = solution.y[:, -1].copy()
            dense_paths.append(solution.sol)
            states.append(current)
            forward_rows.append({"segment": segment, "nfev": solution.nfev,
                                 "accepted_steps": len(solution.t) - 1})
        states = np.array(states)
        forward_seconds = time.perf_counter() - forward_started
        residual = states[:, 2:] - target
        jumps = np.zeros((len(inputs), 4))
        jumps[:, 2:] = residual / residual.size
        storage = dense_numeric_storage(dense_paths)
        setup_started = time.perf_counter()
        cells = [FC.NETWORK.CachedFinancialCell(row, net.chart, asset, True, "full")
                 for row, asset in zip(theta, net.reference_assets)]
        backward_setup_seconds = time.perf_counter() - setup_started
        adjoint, parameter_gradient = np.zeros(4), np.zeros(14)
        input_gradient = np.zeros(len(inputs))
        backward_rows, jump_rows = [], []
        backward_minimum = np.inf
        backward_started = time.perf_counter()
        for segment in range(len(inputs) - 1, -1, -1):
            right_adjoint = adjoint.copy()
            adjoint += jumps[segment]
            jump_rows.append({"observation": segment, "time": (segment + 1) * duration,
                              "lambda_right": right_adjoint.copy(), "jump": jumps[segment].copy(),
                              "lambda_left": adjoint.copy()})
            dense, external = dense_paths[segment], inputs[segment]

            def rhs(time_point, augmented):
                nonlocal backward_minimum
                # Interpolate the stored forward state, never reconstruct it backward.
                _, fy, fp, fu, margins = net._flow(dense(time_point), external, cells, True)
                backward_minimum = min(backward_minimum, float(np.min(margins)))
                lam = augmented[:4]
                return np.r_[-fy.T @ lam, -fp[:, SEVEN_COLUMNS].T @ lam, -fu @ lam]

            right, left = (segment + 1) * duration, segment * duration
            # Right-to-left integration cancels these negative integrand signs.
            # Segment integrals start at zero; lambda carries all future observations.
            start = np.r_[adjoint, np.zeros(15)]
            solution = solve_ivp(rhs, (right, left), start, method="DOP853",
                                 rtol=net.rtol, atol=net.atol, max_step=duration / 2,
                                 first_step=duration / 4)
            if not solution.success or not np.isfinite(solution.y).all():
                raise RuntimeError("Backward adjoint solve failed: " + solution.message)
            endpoint = solution.y[:, -1]
            adjoint = endpoint[:4].copy()
            parameter_gradient += endpoint[4:18]
            input_gradient[segment] = endpoint[18]
            backward_rows.append({"segment": segment, "nfev": solution.nfev,
                                  "accepted_steps": len(solution.t) - 1})
        backward_seconds = time.perf_counter() - backward_started
        forward_nfev = sum(row["nfev"] for row in forward_rows)
        backward_nfev = sum(row["nfev"] for row in backward_rows)
        metrics = {"forward_setup_seconds": setup_seconds,
                   "backward_setup_seconds": backward_setup_seconds,
                   "forward_seconds": forward_seconds, "backward_seconds": backward_seconds,
                   "total_seconds": time.perf_counter() - started,
                   "forward_nfev": forward_nfev, "backward_nfev": backward_nfev,
                   "total_flow_evaluations": forward_nfev + backward_nfev,
                   "forward_dense_evaluations_during_adjoint": backward_nfev,
                   "forward_integrated_state_dimension": 4,
                   "backward_integrated_state_dimension": 19,
                   "original_forward_variational_integrated_dimension": 4 * (1 + 16 + len(inputs) + 4),
                   "forward_rows": forward_rows, "backward_rows": list(reversed(backward_rows)),
                   "dense_storage": storage, "retained_endpoint_state_bytes": states.nbytes}
        return {"loss": .5 * float(np.mean(residual * residual)), "states": states,
                "prediction": states[:, 2:], "gradient": parameter_gradient.reshape(2, 7),
                "input_gradient": input_gradient, "initial_gradient": adjoint.reshape(2, 2),
                "canonical_theta": theta, "boundaries": boundaries,
                "guaranteed_log_distance_lower_bounds": lower,
                "minimum_sampled_log_distance": min(forward_minimum, backward_minimum),
                "observation_jumps": list(reversed(jump_rows)), "metrics": metrics}
