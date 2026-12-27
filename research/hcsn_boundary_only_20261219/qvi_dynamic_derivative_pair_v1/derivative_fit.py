"""Paired differentiation attribution with the original L-BFGS-B optimizer.

Both modes use all noisy labels; neither is derivative-free or GPT-WSP.
No cross-request caching, teacher inputs, clipping, or fallback is used.
Returned model traces are counted; failed-call inner work remains unknown.
"""

import time

import numpy as np
from scipy.optimize import minimize


DIRECTIONS = (("W", (1, 0)), ("W", (2, 1)), ("H", (0, 0)), ("channels", (2, 0)), ("channels", (2, 1)))
FIT_FIELDS = ("initial_parameters", "bounds", "optimizer", "gradient_difference_step", "gradient_absolute_tolerance")


def counters(training):
    return dict(training.counters(), tangent_trajectories=0, local_tangent_steps=0,
                gradient_evaluations=0, loss_evaluations=0, optimizer_calls=0)


def array(value, name, shape=None):
    result = np.asarray(value)
    if result.dtype.kind not in "fiu":
        raise ValueError(name + " must be real numeric")
    result = result.astype(float, copy=True)
    if not np.isfinite(result).all() or (shape is not None and result.shape != shape):
        raise ValueError(name + " has invalid shape or nonfinite values")
    return result


def failure(error):
    return {"error_type": type(error).__name__, "message": str(error),
            "partial_trace": getattr(error, "partial_trace", None),
            "counts_scope": "Completed returned traces retained; failed-call internal work unknown."}


def objective_gradient(training, template, values, data, counts, mode):
    """Objective gradient: five JVP contractions or the frozen reverse objective."""
    if mode not in ("forward", "reverse"):
        raise ValueError("mode must be forward or reverse")
    values = array(values, "parameters", (5,))
    counts["gradient_evaluations"] += 1
    if mode == "reverse":
        output = training.objective(template, values, data, counts, True)
        return float(array(output["loss"], "loss", ())), array(output["gradient"], "gradient", (5,))
    config = training.with_parameters(template, values)
    denominator = training.PROTOCOL["loss_scale"] ** 2 * sum(row["target"].size for row in data)
    loss, gradient = 0., np.zeros(5)
    for row in data:
        trace = training.model.forward(config, row["u"], row["x0"], row["b0"])
        training.count_trace(counts, trace)
        residual = trace["e"][:, 1:] - row["target"]
        loss += .5 * float(np.sum(residual * residual)) / denominator
        for index, (name, coordinate) in enumerate(DIRECTIONS):
            direction = np.zeros((3, 2)) if name == "channels" else np.zeros_like(config[name])
            direction[coordinate] = 1.
            tangent = training.model.jvp(trace, {name: direction})
            counts["tangent_trajectories"] += 1
            for counter, amount in tangent["counts"].items():
                counts[counter] = counts.get(counter, 0) + amount
            gradient[index] += float(np.sum(tangent["de"][:, 1:] * (residual / denominator)))
    return float(array(loss, "loss", ())), array(gradient, "gradient", (5,))


def loss_only(training, template, values, data, counts):
    counts["loss_evaluations"] += 1
    return float(array(training.objective(template, values, data, counts)["loss"], "loss", ()))


def fit(training, template, data, mode, protocol):
    """Charge per-arm central FD QA and every fixed start; select by train loss.

    Invalid options/observations raise ValueError before model work. QA failures
    explicitly skip starts; optimizer failures retain counts, history and timing.
    Optimizer success is separate from finite in-bounds candidate status.
    """
    started = time.perf_counter()
    if not isinstance(protocol, dict) or set(protocol) != set(FIT_FIELDS):
        raise ValueError("fit protocol admits only starts, bounds, optimizer and FD QA fields")
    if mode not in ("forward", "reverse") or not isinstance(data, (list, tuple)) or not 1 <= len(data) <= 64:
        raise ValueError("invalid mode or trajectory count")
    rows = []
    for raw in data:
        if not isinstance(raw, dict) or set(raw) != {"u", "x0", "b0", "target"}:
            raise ValueError("observations admit exactly u,x0,b0,target")
        row = {name: array(value, name) for name, value in raw.items()}
        if row["u"].ndim != 2 or not 1 <= len(row["u"]) <= 4096:
            raise ValueError("invalid event steps")
        steps = len(row["u"])
        if row["u"].shape != (steps, 3) or row["target"].shape != (steps, 2) or row["b0"].shape != (3,):
            raise ValueError("invalid trajectory shape")
        if row["x0"].ndim != 1 or not 1 <= row["x0"].size <= 4096 or (rows and steps != len(rows[0]["u"])):
            raise ValueError("nonempty states and equal trajectory lengths required")
        rows.append(row)
    bounds = array(protocol["bounds"], "bounds", (5, 2))
    starts = array(protocol["initial_parameters"], "starts")
    if np.any(bounds[:, 0] >= bounds[:, 1]) or starts.ndim != 2 or starts.shape[1] != 5 or not 1 <= len(starts) <= 64:
        raise ValueError("invalid bounds or starts")
    if np.any(starts < bounds[:, 0]) or np.any(starts > bounds[:, 1]):
        raise ValueError("starts must lie inside bounds; no clipping")
    options = dict(protocol["optimizer"])
    if set(options) != {"method", "maxiter", "ftol", "gtol", "maxls"} or options.pop("method") != "L-BFGS-B":
        raise ValueError("only original L-BFGS-B option fields are admitted")
    for name, value in options.items():
        numeric = array(value, name, ())
        if numeric <= 0 or (name in ("maxiter", "maxls") and not isinstance(value, (int, np.integer))):
            raise ValueError("optimizer limits/tolerances must be positive")
    step = float(array(protocol["gradient_difference_step"], "FD step", ()))
    tolerance = float(array(protocol["gradient_absolute_tolerance"], "FD tolerance", ()))
    if step <= 0 or tolerance <= 0 or np.any(starts[0] - step < bounds[:, 0]) or np.any(starts[0] + step > bounds[:, 1]):
        raise ValueError("central FD probes must be positive-step and inside bounds")
    result = {"status": "rejected", "mode": mode, "parameters": None, "selected_attempt": None,
              "attempts": [], "counts": counters(training), "gradient_free": False, "gpt_wsp": False}
    qa_started, qa_counts = time.perf_counter(), result["counts"]
    try:
        initial_loss, analytic = objective_gradient(training, template, starts[0], rows, qa_counts, mode)
        differences = np.zeros(5)
        for index in range(5):
            shift = np.eye(5)[index] * step
            differences[index] = (loss_only(training, template, starts[0] + shift, rows, qa_counts)
                                  - loss_only(training, template, starts[0] - shift, rows, qa_counts)) / (2 * step)
        error = float(np.max(np.abs(analytic - differences)))
        result["gradient_qa"] = {"status": "passed" if np.isfinite(error) and error <= tolerance else "rejected",
            "loss": initial_loss, "analytic": analytic, "finite_difference": differences, "maximum_error": error}
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        result["gradient_qa"] = {"status": "rejected", **failure(error)}
    result["gradient_qa"].update(counts=dict(qa_counts), wall_seconds=time.perf_counter() - qa_started)
    for index, start in enumerate(starts):
        clock, counts, history = time.perf_counter(), counters(training), []
        attempt = {"status": "rejected", "start_index": index, "initial_parameters": start, "counts": counts, "history": history}
        if result["gradient_qa"]["status"] != "passed":
            attempt.update(status="not_run", reason="gradient_qa_rejected")
        else:
            def objective(values):
                entry = {"parameters": np.asarray(values).copy()}
                history.append(entry)
                loss, gradient = objective_gradient(training, template, values, rows, counts, mode)
                entry.update(loss=loss, gradient=gradient)
                return loss, gradient
            try:
                counts["optimizer_calls"] += 1
                optimized = minimize(objective, start.copy(), jac=True, method="L-BFGS-B", bounds=bounds, options=options)
                parameters = array(optimized.x, "endpoint", (5,))
                if np.any(parameters < bounds[:, 0]) or np.any(parameters > bounds[:, 1]):
                    raise ValueError("optimizer endpoint leaves bounds")
                final_loss = loss_only(training, template, parameters, rows, counts)
                attempt.update(status="candidate", parameters=parameters, train_loss=final_loss,
                    optimizer_success=bool(optimized.success), message=str(optimized.message),
                    iterations=int(optimized.nit), nfev=int(optimized.nfev), njev=int(optimized.njev))
            except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
                attempt.update(failure(error))
        attempt["wall_seconds"] = time.perf_counter() - clock
        result["attempts"].append(attempt)
        for name, amount in counts.items():
            result["counts"][name] += amount
    available = [index for index, attempt in enumerate(result["attempts"]) if attempt["status"] == "candidate"]
    if available:
        selected = min(available, key=lambda index: result["attempts"][index]["train_loss"])
        result.update(status="candidate", selected_attempt=selected,
                      parameters=result["attempts"][selected]["parameters"], train_loss=result["attempts"][selected]["train_loss"])
    result["wall_seconds"] = time.perf_counter() - started
    return result
