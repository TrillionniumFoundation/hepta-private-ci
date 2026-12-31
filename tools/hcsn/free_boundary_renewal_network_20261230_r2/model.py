"""Two frozen renewal windows with complete endogenous-boundary derivatives.

The stochastic events are real first passages followed by a deterministic hold.
The network transfers expectation/current summaries between sequential windows.
Its finite composition is not an exact closure for arbitrary streaming states.
"""
import hashlib
import importlib.util
import math
from numbers import Real
from pathlib import Path
import time

import numpy as np

HERE = Path(__file__).resolve().parents[1]
FINANCIAL_PATH = HERE / "calibrated_operator_r11_20261031/numerics/kernel.py"
FINANCIAL_SHA256 = "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"
REFRACTORY_PATH = HERE / "first_passage_refractory_20261230_r2/model.py"
REFRACTORY_SHA256 = "5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8"


def _load(path, identity, name):
    if hashlib.sha256(path.read_bytes()).hexdigest() != identity:
        raise RuntimeError("Frozen dependency differs: " + str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HX = _load(FINANCIAL_PATH, FINANCIAL_SHA256, "window_network_frozen_hx")
RF = _load(REFRACTORY_PATH, REFRACTORY_SHA256, "window_network_frozen_refractory")
FINANCIAL_COLUMNS = np.array([0, 1, 2, 3, 4, 5, 8])
PARAMETERS = ("r", "delta", "sigma_f", "alpha", "tax", "liquidity",
              "principal", "a", "sigma_n", "h")
SCALES = np.tile([.01, .01, .1, .1, .1, .01, 10., .2, .2, .1], 2)
COUPLING = np.array([.4, .25, .2])
RENEWAL_LABELS = ("x0", "a", "mu", "sigma", "h", "T")


def real_array(value, shape, name):
    """Reject booleans, complex values and nonfinite input before conversion."""
    try:
        source = np.asarray(value, dtype=object)
    except (ValueError, TypeError) as error:
        raise ValueError(name + " must be a finite real array") from error
    if source.shape != shape:
        raise ValueError(name + " must have shape " + str(shape))
    converted = []
    for entry in source.flat:
        if isinstance(entry, (bool, np.bool_)) or not isinstance(entry, Real):
            raise ValueError(name + " must contain real numbers, excluding bool")
        try:
            number = float(entry)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(name + " must contain finite real numbers") from error
        if not math.isfinite(number):
            raise ValueError(name + " must contain finite real numbers")
        converted.append(number)
    return np.asarray(converted, dtype=np.float64).reshape(shape)


def _snapshot(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: _snapshot(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_snapshot(item) for item in value]
    return value


def baseline():
    row = np.concatenate([HX.BASE[FINANCIAL_COLUMNS], [.85, .8, .2]])
    return np.tile(row, (2, 1))


class Budget(RF.Budget):
    LIMITS = {"forward": 160, "financial": 400, "interval_terms": 2500,
              "edit": 40, "counterexample": 3}

    def __init__(self, seconds=180.):
        seconds = float(real_array(seconds, (), "seconds"))
        if not 0 < seconds <= 180.:
            raise ValueError("Scientific wall-time budget must be in (0,180]")
        super().__init__(seconds=seconds)


def _local_pull(context, bar):
    """Local reverse map, separate from the assembled forward Jacobian."""
    renewal_bar = context["renewal_jacobian"].T @ bar[:2]
    renewal_bar[0] += bar[2]
    financial_bar = context["channel_jacobian"].T @ renewal_bar[[0, 2]]
    parameters = np.zeros(10)
    parameters[:7] = financial_bar[:7]
    parameters[7:] = renewal_bar[[1, 3, 4]]
    return parameters, float(financial_bar[7]), float(renewal_bar[5])


def vjp(result, cotangent):
    """Reverse the two local graphs; return columns [20 parameters,u,T]."""
    bar = real_array(cotangent, (2,), "cotangent")
    if result.get("status") != "completed" or len(result.get("contexts", [])) != 2:
        raise ValueError("A completed two-window forward result is required")
    lower, upper = result["contexts"]
    upper_parameters, upper_log_asset, upper_time = _local_pull(
        upper, np.array([bar[0], bar[1], 0.]))
    signal_bar = upper_log_asset * upper["asset_signal_derivative"]
    lower_bar = COUPLING * signal_bar
    lower_parameters, lower_log_asset, lower_time = _local_pull(lower, lower_bar)
    gradient = np.concatenate([lower_parameters, upper_parameters,
                               [.6 * signal_bar + lower_log_asset *
                                lower["asset_signal_derivative"],
                                lower_time + upper_time]])
    if not np.isfinite(gradient).all():
        raise ArithmeticError("Nonfinite reverse derivative")
    return gradient


class WindowNetwork:
    """Fixed physical assets; no parameter-dependent reference recentering.

    Construction makes one counted financial call to fix the BASE references.
    Each full forward makes two financial calls and two renewal queries.
    The frozen-boundary control makes two additional counted financial partials.
    All attempted calls retain started/completed/failed records in events/calls.
    """

    def __init__(self, budget=None):
        self.budget = Budget() if budget is None else budget
        if not all(name in self.budget.counts for name in Budget.LIMITS):
            raise ValueError("Budget must provide all declared window counters")
        self.events = []
        self.calls = self.events
        self.last_result = None
        self.last_oracle_result = None
        self.oracle = RF.RefractoryOperator(self.budget)
        reference = self._financial(HX.BASE.copy(), .3, "log_distance", "reference")
        boundary = float(reference[0][0])
        self.reference_assets = boundary * np.exp([.45, .50])
        self.reference_assets.flags.writeable = False
        self.reference_boundary = boundary

    def _execute(self, kind, operation, inputs, function, counter=None):
        started = time.perf_counter()
        event = {"index": len(self.events), "kind": kind, "operation": operation,
                 "status": "started", "input_repr": repr(inputs),
                 "elapsed_started": started - self.budget.started,
                 "counts_before": dict(self.budget.counts), "budget_counted": False}
        self.events.append(event)
        try:
            if counter is None:
                self.budget.check()
            else:
                self.budget.tick(counter)
                event["budget_counted"] = True
            output = function(event)
            event["result"] = _snapshot(output)
            self.budget.check()
            event["status"] = "completed"
            return output
        except Exception as error:
            event.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            event["seconds"] = time.perf_counter() - started
            event["counts_after"] = dict(self.budget.counts)

    def _financial(self, theta, state, coordinate, operation="channels"):
        def calculate(event):
            values, jacobian = HX.evaluate(theta, state, coordinate=coordinate)
            event["result"] = _snapshot({"values": values, "jacobian": jacobian})
            if (values.shape != (5,) or jacobian.shape != (5, 10)
                    or not np.isfinite(values).all() or not np.isfinite(jacobian).all()):
                raise ArithmeticError("Nonfinite or malformed financial output")
            return values, jacobian
        return self._execute("financial", operation, (theta, state, coordinate),
                             calculate, "financial")

    def _boundary_partial(self, theta, asset):
        def calculate(event):
            model = HX.FullHX([HX.Dual(value, np.zeros(1)) for value in theta])
            model.b = HX.Dual(model.b.v, np.ones(1))
            distance = HX.log(HX.Dual(asset, np.zeros(1)) / model.b)
            equity = model.equity(distance)
            hit, risk = model.first_hit(distance, model.m)
            debt = model.c / model.R + model.discount * model.q * (1 - hit)
            debt += (model.alpha * model.b / model.m - model.c / model.R) * risk
            partial = np.array([value.g[0] for value in
                                (model.b, equity, hit, risk, debt)])
            event["result"] = _snapshot(partial)
            if not np.isfinite(partial).all():
                raise ArithmeticError("Nonfinite boundary partial")
            return partial
        return self._execute("financial", "boundary_partial_control", (theta, asset),
                             calculate, "financial")

    def oracle_point(self, values, kind="renewal"):
        if kind not in ("renewal", "edit", "counterexample"):
            raise ValueError("Unknown renewal query kind")
        def calculate(event):
            result = self.oracle.evaluate(values, tolerance="1e-12")
            event["result"] = result
            self.last_oracle_result = result
            outputs, errors = result["outputs"], result["absolute_error_upper"]
            if (result["status"] != "accepted" or set(outputs) != set(RF.LABELS)
                    or set(errors) != set(RF.LABELS)
                    or any(not math.isfinite(outputs[name]) or
                           not math.isfinite(errors[name]) or
                           not 0 <= errors[name] <= 1e-12 for name in RF.LABELS)):
                raise ArithmeticError("Renewal domain or precision gate failed")
            return result
        return self._execute(kind, "refractory_point", values, calculate,
                             None if kind == "renewal" else kind)

    def _layer(self, phi, asset, final, derivative_mode):
        theta = HX.BASE.copy()
        theta[FINANCIAL_COLUMNS] = phi[:7]
        values, jacobian = self._financial(theta, asset, "asset")
        boundary, equity, hit, risk, _ = values
        if asset <= boundary or equity < 0 or boundary <= 0 or equity + boundary <= 0:
            raise ValueError("Strict positive continuation state required")
        recovery = theta[3] * boundary
        discounted_recovery = (theta[0] + theta[5]) * recovery
        margins = np.array([theta[8] - recovery, theta[7] - discounted_recovery])
        scales = np.array([max(1., abs(theta[8]), abs(recovery)),
                           max(1., abs(theta[7]), abs(discounted_recovery))])
        if np.any(margins <= 128 * np.finfo(float).eps * scales):
            raise ValueError("Sufficient stopping-admission margins are not strict")
        call = equity / (equity + boundary)
        if not (0 <= call <= 1 and 0 <= risk <= 1 and 0 <= hit <= 1):
            raise ArithmeticError("Financial channels outside their probability/value range")
        if derivative_mode == "frozen_boundary":
            jacobian = jacobian - np.outer(
                self._boundary_partial(theta, asset), jacobian[0].copy())
        selected = jacobian[:, list(FINANCIAL_COLUMNS) + [9]].copy()
        selected[:, -1] *= asset
        gap_jacobian = -selected[0] / boundary
        gap_jacobian[-1] += 1.
        call_jacobian = (boundary * selected[1] - equity * selected[0])
        call_jacobian /= (equity + boundary) ** 2
        drift_jacobian = .5 * (call_jacobian - selected[3])
        channel_jacobian = np.stack([gap_jacobian, drift_jacobian])
        gap, drift = math.log(asset / boundary), .5 * (call - risk) - .1
        parameters = np.array([gap, phi[7], drift, phi[8], phi[9], final])
        renewal = self.oracle_point(parameters)
        renewal_jacobian = np.array([[renewal["outputs"][prefix + "_" + name]
                                     for name in RENEWAL_LABELS] for prefix in ("m", "j")])
        # Local columns: this layer's ten physical parameters, log(V), and T.
        parameter_map = np.zeros((6, 12))
        parameter_map[0, :7], parameter_map[0, 10] = gap_jacobian[:7], gap_jacobian[7]
        parameter_map[2, :7], parameter_map[2, 10] = drift_jacobian[:7], drift_jacobian[7]
        parameter_map[1, 7] = parameter_map[3, 8] = parameter_map[4, 9] = 1.
        parameter_map[5, 11] = 1.
        local_jacobian = np.vstack([renewal_jacobian @ parameter_map, parameter_map[0]])
        output = np.array([renewal["outputs"]["m"], renewal["outputs"]["j"], gap])
        context = {"parameters": parameters, "renewal": renewal,
                   "financial_parameters": theta, "financial_values": values,
                   "asset": float(asset), "boundary": float(boundary),
                   "call": float(call), "risk": float(risk), "stopping_margins": margins,
                   "channel_jacobian": channel_jacobian,
                   "renewal_jacobian": renewal_jacobian, "local_jacobian": local_jacobian,
                   "derivative_mode": derivative_mode}
        if not np.isfinite(local_jacobian).all():
            raise ArithmeticError("Nonfinite composed local derivative")
        return output, context

    def forward(self, phi, u, final=1.2, derivative_mode="full"):
        result = {"status": "started", "contexts": []}
        self.last_result = result
        def calculate(event):
            event["result"] = result
            parameters = real_array(phi, (2, 10), "phi")
            external = float(real_array(u, (), "u"))
            duration = float(real_array(final, (), "T"))
            if not isinstance(derivative_mode, str) or derivative_mode not in ("full", "frozen_boundary"):
                raise ValueError("Unknown derivative mode")
            result.update(parameters=parameters.copy(), input=external, final=duration,
                          derivative_mode=derivative_mode,
                          reference_assets=self.reference_assets.copy())
            lower_tanh = math.tanh(external)
            lower_asset = self.reference_assets[0] * math.exp(.08 * lower_tanh)
            lower, lower_context = self._layer(parameters[0], lower_asset, duration, derivative_mode)
            lower_context["asset_signal_derivative"] = .08 * (1 - lower_tanh ** 2)
            result["contexts"].append(lower_context)
            lower_jacobian = np.zeros((3, 22))
            local = lower_context["local_jacobian"]
            lower_jacobian[:, :10] = local[:, :10]
            lower_jacobian[:, 20] = local[:, 10] * lower_context["asset_signal_derivative"]
            lower_jacobian[:, 21] = local[:, 11]
            signal = .6 * external + float(COUPLING @ lower) - .35
            upper_tanh = math.tanh(signal)
            upper_asset = self.reference_assets[1] * math.exp(.08 * upper_tanh)
            upper, upper_context = self._layer(parameters[1], upper_asset, duration, derivative_mode)
            upper_context["asset_signal_derivative"] = .08 * (1 - upper_tanh ** 2)
            result["contexts"].append(upper_context)
            signal_jacobian = COUPLING @ lower_jacobian
            signal_jacobian[20] += .6
            log_asset_jacobian = upper_context["asset_signal_derivative"] * signal_jacobian
            local = upper_context["local_jacobian"]
            upper_jacobian = np.outer(local[:, 10], log_asset_jacobian)
            upper_jacobian[:, 10:20] += local[:, :10]
            upper_jacobian[:, 21] += local[:, 11]
            result.update(outputs=np.stack([lower, upper]), prediction=upper[:2].copy(),
                          jacobian=upper_jacobian[:2].copy(),
                          output_jacobians=np.stack([lower_jacobian, upper_jacobian]))
            if not np.isfinite(result["jacobian"]).all():
                raise ArithmeticError("Nonfinite network derivative")
            result["status"] = "completed"
            return result
        try:
            return self._execute("forward", "two_window", (phi, u, final, derivative_mode),
                                 calculate, "forward")
        except Exception as error:
            result.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise

    @staticmethod
    def vjp(result, cotangent):
        return vjp(result, cotangent)

    def loss(self, phi, u, target, final=1.2, derivative_mode="full"):
        target = real_array(target, (2,), "target")
        result = self.forward(phi, u, final, derivative_mode)
        residual = result["prediction"] - target
        gradient = vjp(result, residual)
        result.update(loss=.5 * float(residual @ residual), residual=residual,
                      gradient=gradient, parameter_gradient=gradient[:20].reshape(2, 10),
                      input_gradient=float(gradient[20]), time_gradient=float(gradient[21]))
        return result

