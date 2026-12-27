"""Full-trajectory nonlinear least squares using five analytic forward tangents.

This is parameter-derivative optimization, not gradient-free or GPT-WSP.
No reverse pass, training.objective, teacher parameters, or heldout labels are
used. Only observed u,x0,b0,target enter the residual. Full replay and quality
gates are external. Failed-call internal work is unknown; wall time is retained.
"""

import time

import numpy as np
from scipy.optimize import least_squares


PARAMETER_ORDER = ("W[1,0]", "W[2,1]", "H[0,0]", "cell2.weight_call", "cell2.weight_risk")
DIRECTIONS = (("W", (1, 0)), ("W", (2, 1)), ("H", (0, 0)),
              ("channels", (2, 0)), ("channels", (2, 1)))


def _counts():
    return dict.fromkeys(("forward_trajectories", "forward_trajectory_calls",
        "scalar_qvi_solves", "scalar_root_iterations", "finite_cell_steps",
        "tangent_trajectories", "tangent_trajectory_calls", "local_tangent_steps",
        "reverse_trajectories", "residual_evaluations", "jacobian_evaluations",
        "least_squares_function_evaluations", "least_squares_jacobian_evaluations",
        "linear_least_square_evaluations", "optimizer_calls"), 0)


def _array(value, name, shape=None):
    result = np.asarray(value)
    if result.dtype.kind not in "fiu":
        raise ValueError(name + " must contain real numeric values")
    result = result.astype(float, copy=True)
    if not np.isfinite(result).all() or (shape is not None and result.shape != shape):
        raise ValueError(name + " has nonfinite values or invalid shape")
    return result


def _record(counts, trace, kind):
    counts[kind] += 1
    for name, amount in trace["counts"].items():
        counts[name] = counts.get(name, 0) + amount


class ForwardResiduals:
    """Cached analytic residual/Jacobian evaluator for the frozen five parameters.

    Row order is trajectory, event step, cell1/2; column order is PARAMETER_ORDER.
    Public fun/jac methods support independent derivative audits. Each cache is
    local to one start. Observations are copied and must have the four exact keys.
    """

    def __init__(self, training, template, data, counts=None):
        self.training, self.template = training, template
        self.counts = _counts() if counts is None else counts
        if not isinstance(data, (list, tuple)) or not 1 <= len(data) <= 64:
            raise ValueError("data must contain 1..64 trajectories")
        self.data = []
        for raw in data:
            if not isinstance(raw, dict) or set(raw) != {"u", "x0", "b0", "target"}:
                raise ValueError("each observation admits exactly u,x0,b0,target")
            row = {name: _array(values, name) for name, values in raw.items()}
            if row["u"].ndim != 2 or not 1 <= len(row["u"]) <= 4096:
                raise ValueError("u must contain 1..4096 event steps")
            steps = len(row["u"])
            if row["u"].shape != (steps, 3) or row["target"].shape != (steps, 2):
                raise ValueError("u/target require shapes (steps,3)/(steps,2)")
            if row["x0"].ndim != 1 or not 1 <= row["x0"].size <= 4096 or row["b0"].shape != (3,):
                raise ValueError("x0/b0 require nonempty state/(3,) shapes")
            self.data.append(row)
        loss_scale = _array(training.PROTOCOL["loss_scale"], "loss_scale", ())
        if loss_scale <= 0:
            raise ValueError("loss_scale must be positive")
        self.label_count = sum(row["target"].size for row in self.data)
        self.normalizer = float(loss_scale * np.sqrt(self.label_count))
        if not np.isfinite(self.normalizer) or self.normalizer <= 0:
            raise ValueError("loss normalization must be finite and positive")
        self.parameters, self.residual, self.jacobian, self.traces = None, None, None, []

    def _prepare(self, parameters):
        parameters = _array(parameters, "parameters", (5,))
        if self.parameters is not None and np.array_equal(parameters, self.parameters):
            return
        self.parameters, self.jacobian, self.traces = None, None, []
        config = self.training.with_parameters(self.template, parameters)
        residuals, traces = [], []
        for row in self.data:
            self.counts["forward_trajectory_calls"] += 1
            trace = self.training.model.forward(config, row["u"], row["x0"], row["b0"])
            _record(self.counts, trace, "forward_trajectories")
            events = _array(trace["e"], "events", (len(row["u"]), 3))
            residuals.append((events[:, 1:] - row["target"]).reshape(-1))
            traces.append(trace)
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            residual = _array(np.concatenate(residuals) / self.normalizer, "normalized residual")
        self.parameters, self.residual, self.traces = parameters, residual, traces
        self.counts["residual_evaluations"] += 1

    def fun(self, parameters):
        self._prepare(parameters)
        return self.residual.copy()

    def jac(self, parameters):
        self._prepare(parameters)
        if self.jacobian is None:
            blocks = []
            for trace, row in zip(self.traces, self.data):
                columns = []
                for name, coordinate in DIRECTIONS:
                    directions = {key: np.zeros_like(trace["config"][key]) for key in ("W", "Z", "H", "beta")}
                    directions.update(channels=np.zeros((3, 2)), u=np.zeros_like(trace["u"]),
                                      x0=np.zeros(trace["x"].shape[1]), b0=np.zeros(3))
                    directions[name][coordinate] = 1.
                    self.counts["tangent_trajectory_calls"] += 1
                    tangent = self.training.model.jvp(trace, directions)
                    _record(self.counts, tangent, "tangent_trajectories")
                    derivative = _array(tangent["de"], "event tangent", (len(row["u"]), 3))
                    columns.append(derivative[:, 1:].reshape(-1))
                blocks.append(np.column_stack(columns))
            with np.errstate(over="raise", divide="raise", invalid="raise"):
                self.jacobian = _array(np.concatenate(blocks) / self.normalizer, "normalized Jacobian")
            self.counts["jacobian_evaluations"] += 1
        return self.jacobian.copy()


def fit_forward(training, template, data, starts, bounds, options):
    """Fit all fixed starts independently; select only by final observed train loss.

    bounds is finite ordered (5,2); starts contains 1..64 parameter vectors.
    Invalid bounds/options raise ValueError; invalid starts or model failures are
    retained as rejected attempts. A finite in-bounds optimizer endpoint remains
    a candidate even at max_nfev; optimizer_success is reported separately.
    options admits max_nfev,ftol,xtol,gtol; defaults are 40 and 1e-12 tolerances.
    Residual and Jacobian divide by training.PROTOCOL['loss_scale']*sqrt(labels).
    Linear-subproblem evaluations count TRF trial residual requests after the
    initial request. Internal factorization/root iterations are not exposed.
    """
    started = time.perf_counter()
    bounds = _array(bounds, "bounds", (5, 2))
    with np.errstate(over="ignore"):
        scales = _array(bounds[:, 1] - bounds[:, 0], "bound widths", (5,))
    if np.any(scales <= 0):
        raise ValueError("bounds must be strictly ordered")
    settings = {"max_nfev": 40, "ftol": 1e-12, "xtol": 1e-12, "gtol": 1e-12}
    if not isinstance(options, dict) or set(options) - set(settings):
        raise ValueError("options admits only max_nfev,ftol,xtol,gtol")
    settings.update(options)
    if isinstance(settings["max_nfev"], (bool, np.bool_)) or not isinstance(settings["max_nfev"], (int, np.integer)) or settings["max_nfev"] < 1:
        raise ValueError("max_nfev must be a positive integer")
    for name in ("ftol", "xtol", "gtol"):
        tolerance = _array(settings[name], name, ())
        if tolerance <= np.finfo(float).eps:
            raise ValueError(name + " must exceed machine epsilon")
        settings[name] = float(tolerance)
    if (not isinstance(starts, (list, tuple, np.ndarray)) or (isinstance(starts, np.ndarray) and starts.ndim == 0)
            or not 1 <= len(starts) <= 64):
        raise ValueError("starts must contain 1..64 parameter vectors")
    result = {"status": "rejected", "parameters": None, "selected_attempt": None,
        "train_loss": None, "attempts": [], "counts": _counts(), "parameter_order": PARAMETER_ORDER,
        "method": "full_trajectory_forward_mode_least_squares", "gradient_free": False, "gpt_wsp": False,
        "automatic_adoption_allowed": False, "finite_noise_guarantee": False,
        "counts_scope": "Returned traces counted exactly; failed-call internal work unknown; wall time retained.",
        "linear_least_square_evaluations_scope": "TRF trial residual requests after initialization; internal linear algebra work unreported."}
    for index, initial in enumerate(starts):
        attempt_started = time.perf_counter()
        counts, history = _counts(), []
        attempt = {"status": "rejected", "start_index": index, "initial_parameters": repr(initial),
                   "counts": counts, "history": history}
        try:
            initial = _array(initial, "start", (5,))
            attempt["initial_parameters"] = initial
            if np.any(initial < bounds[:, 0]) or np.any(initial > bounds[:, 1]):
                raise ValueError("start leaves bounds; no clipping")
            evaluator = ForwardResiduals(training, template, data, counts)

            def residual(parameters):
                counts["least_squares_function_evaluations"] += 1
                counts["linear_least_square_evaluations"] += int(counts["least_squares_function_evaluations"] > 1)
                entry = {"parameters": np.asarray(parameters).copy()}
                history.append(entry)
                values = evaluator.fun(parameters)
                with np.errstate(over="raise", invalid="raise"):
                    entry["train_loss"] = .5 * float(values @ values)
                return values

            def jacobian(parameters):
                counts["least_squares_jacobian_evaluations"] += 1
                return evaluator.jac(parameters)

            counts["optimizer_calls"] += 1
            optimized = least_squares(residual, initial, jac=jacobian, method="trf", tr_solver="exact",
                                      bounds=(bounds[:, 0], bounds[:, 1]), x_scale=scales, loss="linear", **settings)
            parameters = _array(optimized.x, "optimized parameters", (5,))
            if np.any(parameters < bounds[:, 0]) or np.any(parameters > bounds[:, 1]):
                raise ValueError("optimizer endpoint leaves bounds")
            final_residual = evaluator.fun(parameters)
            with np.errstate(over="raise", invalid="raise"):
                loss = .5 * float(final_residual @ final_residual)
            if not np.isfinite(loss):
                raise ValueError("nonfinite final training loss")
            optimality = float(_array(optimized.optimality, "optimizer optimality", ()))
            attempt.update(status="candidate", parameters=parameters, train_loss=loss,
                optimizer_success=bool(optimized.success), optimizer_status=int(optimized.status),
                message=str(optimized.message), nfev=int(optimized.nfev), njev=int(optimized.njev),
                optimality=optimality, label_count=evaluator.label_count)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            attempt.update(error_type=type(error).__name__, message=str(error),
                           partial_trace=getattr(error, "partial_trace", None))
        attempt["wall_seconds"] = time.perf_counter() - attempt_started
        result["attempts"].append(attempt)
        for name, amount in counts.items():
            result["counts"][name] = result["counts"].get(name, 0) + amount
    available = [index for index, attempt in enumerate(result["attempts"]) if attempt["status"] == "candidate"]
    if available:
        selected = min(available, key=lambda index: result["attempts"][index]["train_loss"])
        winner = result["attempts"][selected]
        result.update(status="candidate", parameters=winner["parameters"].copy(),
                      selected_attempt=selected, train_loss=winner["train_loss"])
    else:
        result["code"] = "all_forward_attempts_failed"
    result["wall_seconds"] = time.perf_counter() - started
    return result
