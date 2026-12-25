"""Observed-prefix fitting with unknown simplex states and explicit oracle separation."""

import time

import numpy as np
from scipy.optimize import minimize


FIT_FIELDS = ("bounds", "initial_parameters", "state_initializations", "logit_bounds", "boundary_bounds",
              "optimizer", "loss_scale", "gradient_difference_step", "gradient_absolute_tolerance", "gradient_qa_directions")


def numeric(value, shape, name):
    result = np.asarray(value)
    if result.dtype.kind not in "fiu" or result.shape != shape:
        raise ValueError(name + " has invalid real shape")
    result = result.astype(float, copy=True)
    if not np.isfinite(result).all():
        raise ValueError(name + " must be finite")
    return result


def geometry(training, template):
    config, layout, _mask, _geometry = training.model.checked(template)
    if len(layout) != 3 or np.any(config["W"][:, 2] != 0):
        raise ValueError("Three-cell chain with unobserved third initial boundary required")
    sizes = [stop - start for start, _end, stop in layout]
    return sizes, sum(sizes) - len(sizes) + 2


def decode_state(vector, sizes):
    vector = numeric(vector, (sum(sizes) - len(sizes) + 2,), "latent initial state")
    offset, blocks = 0, []
    for size in sizes:
        logits = np.append(vector[offset:offset + size - 1], 0.)
        weights = np.exp(logits - np.max(logits))
        blocks.append(weights / weights.sum())
        offset += size - 1
    return np.concatenate(blocks), np.append(vector[-2:], .6)


def encode_adjoint(initial, state_adjoint, boundary_adjoint, sizes):
    offset, blocks = 0, []
    for size in sizes:
        probability = initial[offset:offset + size]
        adjoint = state_adjoint[offset:offset + size]
        blocks.append((probability * (adjoint - probability @ adjoint))[:-1])
        offset += size
    return np.concatenate([*blocks, boundary_adjoint[:2]])


def observations(training, template, data, mode, target=True):
    if mode not in ("nominal", "latent", "oracle") or not isinstance(data, (list, tuple)) or not 1 <= len(data) <= 16:
        raise ValueError("Invalid observation mode or trajectory count")
    sizes, _width = geometry(training, template)
    required = {"u"} | ({"target"} if target else set()) | ({"x0", "b0"} if mode == "oracle" else set())
    rows = []
    for raw in data:
        if not isinstance(raw, dict) or set(raw) != required:
            raise ValueError("Observation fields violate learner/oracle separation")
        inputs = np.asarray(raw["u"])
        if inputs.ndim != 2 or not 1 <= len(inputs) <= 512:
            raise ValueError("Invalid observed time horizon")
        row = {"u": numeric(inputs, (len(inputs), 3), "inputs")}
        if target:
            row["target"] = numeric(raw["target"], (len(inputs), 2), "observed events")
        if mode == "oracle":
            row.update(x0=numeric(raw["x0"], (sum(sizes),), "oracle initial state"),
                       b0=numeric(raw["b0"], (3,), "oracle initial boundary"))
            offset = 0
            for size in sizes:
                block = row["x0"][offset:offset + size]
                if np.any(block < 0) or abs(block.sum() - 1.) > 1e-12:
                    raise ValueError("Oracle state must have unit nonnegative cell mass")
                offset += size
        rows.append(row)
    return rows


def unpack(training, template, vector, rows, mode, fixed_parameters=None):
    sizes, width = geometry(training, template)
    shared = 5 if fixed_parameters is None else 0
    if fixed_parameters is not None and mode != "latent":
        raise ValueError("Only latent-state calibration accepts frozen weights")
    vector = numeric(vector, (shared + (width * len(rows) if mode == "latent" else 0),), "fit vector")
    parameters = vector[:5] if shared else numeric(fixed_parameters, (5,), "frozen parameters")
    states = []
    for index, row in enumerate(rows):
        if mode == "oracle":
            states.append((row["x0"], row["b0"]))
        else:
            local = vector[shared + index * width:shared + (index + 1) * width] if mode == "latent" else np.r_[np.zeros(width - 2), .6, .6]
            states.append(decode_state(local, sizes))
    return parameters, states, sizes, width, shared


def counters(training):
    return dict(training.counters(), gradient_evaluations=0, loss_evaluations=0, optimizer_calls=0)


def objective(training, template, vector, rows, mode, counts, loss_scale, fixed_parameters=None, gradient=True):
    parameters, states, sizes, width, shared = unpack(training, template, vector, rows, mode, fixed_parameters)
    counts["gradient_evaluations" if gradient else "loss_evaluations"] += 1
    config = training.with_parameters(template, parameters)
    denominator = loss_scale ** 2 * sum(row["target"].size for row in rows)
    loss, derivative = 0., np.zeros(len(vector), dtype=float)
    for index, (row, (initial, boundary)) in enumerate(zip(rows, states)):
        trace = training.model.forward(config, row["u"], initial, boundary)
        training.count_trace(counts, trace)
        residual = trace["e"][:, 1:] - row["target"]
        loss += .5 * float(np.sum(residual ** 2)) / denominator
        if gradient:
            event_adjoint = np.zeros_like(trace["e"])
            event_adjoint[:, 1:] = residual / denominator
            adjoint = training.model.reverse(trace, np.zeros(len(initial)), np.zeros(3), event_adjoint)
            training.count_trace(counts, adjoint, True)
            if shared:
                derivative[:5] += [adjoint["W"][1, 0], adjoint["W"][2, 1], adjoint["H"][0, 0],
                                   adjoint["channels"][2, 0], adjoint["channels"][2, 1]]
            if mode == "latent":
                derivative[shared + index * width:shared + (index + 1) * width] = encode_adjoint(
                    initial, adjoint["x0"], adjoint["b0"], sizes)
    if not np.isfinite(loss) or not np.isfinite(derivative).all():
        raise ValueError("Nonfinite observed-prefix objective")
    return loss, derivative


def predict(training, template, vector, data, mode, counts, fixed_parameters=None):
    rows = observations(training, template, data, mode, target=False)
    parameters, states, _sizes, _width, _shared = unpack(training, template, vector, rows, mode, fixed_parameters)
    config = training.with_parameters(template, parameters)
    output = []
    for row, (initial, boundary) in zip(rows, states):
        trace = training.model.forward(config, row["u"], initial, boundary)
        training.count_trace(counts, trace)
        output.append({"prediction": trace["e"][:, 1:], "mass": trace["mass"], "x0": initial, "b0": boundary})
    return output


def fit(training, template, data, mode, protocol, fixed_parameters=None):
    started = time.perf_counter()
    if not isinstance(protocol, dict) or set(protocol) != set(FIT_FIELDS):
        raise ValueError("Only fit settings are admitted; teacher and experiment fields are forbidden")
    rows = observations(training, template, data, mode)
    _sizes, width = geometry(training, template)
    base_bounds = numeric(protocol["bounds"], (5, 2), "parameter bounds")
    initial_parameters = numeric(protocol["initial_parameters"], (2, 5), "parameter starts")
    state_bounds = np.asarray([protocol["logit_bounds"]] * (width - 2) + [protocol["boundary_bounds"]] * 2, dtype=float)
    bounds = base_bounds if mode != "latent" else np.vstack(([base_bounds] if fixed_parameters is None else []) + [state_bounds] * len(rows))
    if not isinstance(protocol["state_initializations"], list) or len(protocol["state_initializations"]) != 2:
        raise ValueError("Exactly two state initializations required")
    starts = []
    for index, initialization in enumerate(protocol["state_initializations"]):
        local = np.r_[np.full(width - 2, initialization["logit"]), [initialization["boundary"]] * 2]
        start = initial_parameters[index] if mode != "latent" else np.concatenate(
            ([initial_parameters[index]] if fixed_parameters is None else []) + [local] * len(rows))
        starts.append(numeric(start, (len(bounds),), "initial vector"))
    options = dict(protocol["optimizer"])
    if options.pop("method") != "L-BFGS-B" or set(options) != {"maxiter", "ftol", "gtol", "maxls"}:
        raise ValueError("Only declared L-BFGS-B options accepted")
    for name, value in options.items():
        if numeric(value, (), name) <= 0 or (name in ("maxiter", "maxls") and
                (isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)))):
            raise ValueError("Optimizer limits and tolerances must be positive")
    for name in ("loss_scale", "gradient_difference_step", "gradient_absolute_tolerance"):
        if numeric(protocol[name], (), name) <= 0:
            raise ValueError("Loss scale and QA settings must be positive")
    directions = protocol["gradient_qa_directions"]
    if isinstance(directions, (bool, np.bool_)) or not isinstance(directions, (int, np.integer)) or not 1 <= directions <= 16:
        raise ValueError("Bounded positive integer QA direction count required")
    if len(starts) != 2 or not np.isfinite(bounds).all() or np.any(bounds[:, 0] >= bounds[:, 1]):
        raise ValueError("Two starts and finite ordered bounds required")
    if any(np.any(start <= bounds[:, 0]) or np.any(start >= bounds[:, 1]) for start in starts):
        raise ValueError("Starts must be interior without clipping")
    if np.any(starts[0] - protocol["gradient_difference_step"] <= bounds[:, 0]) or np.any(starts[0] + protocol["gradient_difference_step"] >= bounds[:, 1]):
        raise ValueError("Central QA probes must stay inside the admitted bounds")
    if fixed_parameters is not None:
        frozen = numeric(fixed_parameters, (5,), "frozen weights")
        if np.any(frozen < base_bounds[:, 0]) or np.any(frozen > base_bounds[:, 1]):
            raise ValueError("Frozen weights leave admitted domain")
    result = {"status": "rejected", "mode": mode, "fixed_parameters": fixed_parameters, "vector": None,
              "attempts": [], "counts": counters(training), "gradient_free": False, "teacher_initial_state_access": mode == "oracle"}
    qa_started, qa_counts = time.perf_counter(), result["counts"]
    try:
        loss, analytic = objective(training, template, starts[0], rows, mode, qa_counts, protocol["loss_scale"], fixed_parameters)
        probes = []
        step = float(protocol["gradient_difference_step"])
        for index in range(protocol["gradient_qa_directions"]):
            direction = np.cos((np.arange(len(starts[0])) + 1) * (index + 1))
            direction /= np.linalg.norm(direction)
            values = [objective(training, template, starts[0] + sign * step * direction, rows, mode, qa_counts,
                                protocol["loss_scale"], fixed_parameters, gradient=False)[0] for sign in (1., -1.)]
            probes.append({"analytic": float(analytic @ direction), "central_difference": (values[0] - values[1]) / (2 * step)})
        error = max(abs(probe["analytic"] - probe["central_difference"]) for probe in probes)
        result["gradient_qa"] = {"status": "passed" if error <= protocol["gradient_absolute_tolerance"] else "rejected",
                                 "maximum_error": error, "loss": loss, "probes": probes}
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        result["gradient_qa"] = {"status": "rejected", "error": type(error).__name__ + ": " + str(error),
                                 "partial_trace": getattr(error, "partial_trace", None)}
    result["gradient_qa"].update(counts=dict(qa_counts), wall_seconds=time.perf_counter() - qa_started)
    for start in starts:
        clock, counts, history = time.perf_counter(), counters(training), []
        attempt = {"status": "not_run", "initial_vector": start, "counts": counts, "history": history}
        if result["gradient_qa"]["status"] == "passed":
            def evaluate(vector):
                entry = {"vector": vector.copy()}
                history.append(entry)
                loss, derivative = objective(training, template, vector, rows, mode, counts, protocol["loss_scale"], fixed_parameters)
                entry.update(loss=loss, gradient=derivative)
                return loss, derivative
            try:
                counts["optimizer_calls"] += 1
                optimized = minimize(evaluate, start.copy(), jac=True, method="L-BFGS-B", bounds=bounds, options=options)
                endpoint = numeric(optimized.x, start.shape, "candidate")
                if np.any(endpoint < bounds[:, 0]) or np.any(endpoint > bounds[:, 1]):
                    raise ValueError("Candidate leaves bounds")
                loss = objective(training, template, endpoint, rows, mode, counts, protocol["loss_scale"], fixed_parameters, gradient=False)[0]
                attempt.update(status="candidate", vector=endpoint, train_loss=loss, optimizer_success=bool(optimized.success),
                               message=str(optimized.message), iterations=int(optimized.nit), nfev=int(optimized.nfev), njev=int(optimized.njev))
            except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
                attempt.update(status="rejected", error=type(error).__name__ + ": " + str(error),
                               partial_trace=getattr(error, "partial_trace", None))
        attempt["wall_seconds"] = time.perf_counter() - clock
        result["attempts"].append(attempt)
        for name, amount in counts.items():
            result["counts"][name] += amount
    candidates = [index for index, attempt in enumerate(result["attempts"]) if attempt["status"] == "candidate"]
    if candidates:
        selected = min(candidates, key=lambda index: result["attempts"][index]["train_loss"])
        result.update(status="candidate", selected_attempt=selected, vector=result["attempts"][selected]["vector"],
                      train_loss=result["attempts"][selected]["train_loss"])
    result["wall_seconds"] = time.perf_counter() - started
    return result
