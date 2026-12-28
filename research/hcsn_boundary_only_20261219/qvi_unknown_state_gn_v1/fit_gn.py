"""Bounded TRF fitting with exact batched forward Jacobians and retained work.

QA differences are diagnostics only. No reverse-mode or numerical Jacobian is
used by the optimizer; legitimate rank deficiency is not an admission failure.
"""

import hashlib
import importlib.util
from pathlib import Path
import time

import numpy as np
from scipy.optimize import least_squares


def _load(name):
    path = Path(__file__).resolve().parents[1] / "qvi_unknown_state_v1" / (name + ".py")
    specification = importlib.util.spec_from_file_location("_hcsn_gn_" + name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


latent = _load("latent_fit")
block = _load("block_jacobian")
FIT_FIELDS = latent.FIT_FIELDS
ERRORS = (Exception,)


def counters(training):
    return dict(training.counters(), evaluation_requests=0, cache_hits=0, paired_evaluations=0,
                forward_calls=0, block_jacobian_calls=0, block_jacobian_trajectories=0,
                local_tangent_steps=0, batched_cell_steps=0, incomplete_work_calls=0, optimizer_calls=0)


def _forward(training, config, inputs, initial, boundary, counts):
    counts["forward_calls"] += 1
    try:
        trace = training.model.forward(config, inputs, initial, boundary)
    except ERRORS:
        counts["incomplete_work_calls"] += 1
        raise
    training.count_trace(counts, trace)
    return trace


def predict(training, template, vector, data, mode, counts, fixed_parameters=None):
    """Match the legacy prediction interface and retain actual forward-call counts."""
    rows = latent.observations(training, template, data, mode, target=False)
    parameters, states, sizes, width, shared = latent.unpack(training, template, vector, rows, mode, fixed_parameters)
    config, outputs = training.with_parameters(template, parameters), []
    for row, (initial, boundary) in zip(rows, states):
        trace = _forward(training, config, row["u"], initial, boundary, counts)
        outputs.append({"prediction": trace["e"][:, 1:], "mass": trace["mass"], "x0": initial, "b0": boundary})
    return outputs


def residual_jacobian(training, template, vector, rows, mode, counts, loss_scale,
                      fixed_parameters=None, record=None):
    """Assemble normalized observed-event residuals and their exact block Jacobian."""
    parameters, states, sizes, width, shared = latent.unpack(training, template, vector, rows, mode, fixed_parameters)
    normalization = float(loss_scale) * np.sqrt(sum(row["target"].size for row in rows))
    if not np.isfinite(normalization) or normalization <= 0:
        raise ValueError("Residual normalization must be finite and positive")
    config = training.with_parameters(template, parameters)
    residual = np.empty(sum(row["target"].size for row in rows))
    jacobian = np.zeros((len(residual), len(vector)))
    details, offset = [] if record is None else record.setdefault("rows", []), 0
    for row_index, (row, (initial, boundary)) in enumerate(zip(rows, states)):
        detail = {"row": row_index, "phase": "forward"}
        details.append(detail)
        try:
            trace = _forward(training, config, row["u"], initial, boundary, counts)
            detail.update(phase="block_jacobian", forward_counts=dict(trace["counts"]))
            counts["block_jacobian_calls"] += 1
            differentiated = block.event_jacobian(trace, include_shared=bool(shared), include_initial_state=mode == "latent")
            counts["block_jacobian_trajectories"] += 1
            for name, amount in differentiated["counts"].items():
                counts[name] += amount
            detail.update(phase="assembly", tangent_counts=dict(differentiated["counts"]))
            local = latent.numeric(differentiated["jacobian"], (row["target"].size, shared + (width if mode == "latent" else 0)), "block Jacobian")
            segment = slice(offset, offset + row["target"].size)
            residual[segment] = (trace["e"][:, 1:] - row["target"]).ravel() / normalization
            jacobian[segment, :shared] = local[:, :shared] / normalization
            if mode == "latent":
                jacobian[segment, shared + row_index * width:shared + (row_index + 1) * width] = local[:, shared:] / normalization
            offset = segment.stop
            detail["phase"] = "complete"
        except ERRORS as error:
            if detail["phase"] == "block_jacobian":
                counts["incomplete_work_calls"] += 1
            detail.update(error=type(error).__name__ + ": " + str(error), partial_trace=getattr(error, "partial_trace", None))
            raise
    if not np.isfinite(residual).all() or not np.isfinite(jacobian).all():
        raise ValueError("Nonfinite normalized residual or Jacobian")
    return residual, jacobian


class Evaluator:
    """Cache only the last exact point; history never retains full Jacobians."""

    def __init__(self, training, template, rows, mode, loss_scale, fixed_parameters=None):
        self.arguments = training, template, rows, mode, loss_scale, fixed_parameters
        self.counts, self.history, self.cache = counters(training), [], None

    def __call__(self, vector, request="evaluate"):
        clock, before = time.perf_counter(), dict(self.counts)
        entry = {"vector": np.array(vector, copy=True), "request": request, "status": "started"}
        self.history.append(entry)
        self.counts["evaluation_requests"] += 1
        try:
            vector = latent.numeric(vector, np.shape(vector), "evaluation vector")
            if vector.ndim != 1:
                raise ValueError("Evaluation vector must be one-dimensional")
            key = vector.tobytes()
            if self.cache is not None and key == self.cache[0]:
                self.counts["cache_hits"] += 1
                residual, jacobian, metadata = self.cache[1:]
                entry.update(status="cached", **metadata)
                return residual.copy(), jacobian.copy()
            self.cache = None
            self.counts["paired_evaluations"] += 1
            training, template, rows, mode, loss_scale, frozen = self.arguments
            residual, jacobian = residual_jacobian(training, template, vector, rows, mode, self.counts, loss_scale, frozen, entry)
            loss, gradient = .5 * float(residual @ residual), jacobian.T @ residual
            if not np.isfinite(loss) or not np.isfinite(gradient).all():
                raise ValueError("Nonfinite least-squares objective")
            metadata = {"loss": loss, "gradient": gradient, "jacobian_shape": jacobian.shape,
                        "jacobian_sha256": hashlib.sha256(memoryview(jacobian)).hexdigest()}
            entry.update(status="evaluated", **metadata)
            self.cache = key, residual, jacobian, metadata
            return residual.copy(), jacobian.copy()
        except ERRORS as error:
            entry.update(status="rejected", error=type(error).__name__ + ": " + str(error), partial_trace=getattr(error, "partial_trace", None))
            raise
        finally:
            entry.update(wall_seconds=time.perf_counter() - clock,
                         counts={name: amount - before[name] for name, amount in self.counts.items()})


def _settings(training, template, data, mode, protocol, fixed_parameters):
    if not isinstance(protocol, dict) or set(protocol) != set(FIT_FIELDS):
        raise ValueError("Only fit settings are admitted; teacher and experiment fields are forbidden")
    rows = latent.observations(training, template, data, mode)
    sizes, width = latent.geometry(training, template)
    if width != 20 or (fixed_parameters is not None and mode != "latent"):
        raise ValueError("Twenty state coordinates required; frozen weights require latent mode")
    parameter_bounds = latent.numeric(protocol["bounds"], (5, 2), "parameter bounds")
    parameters = latent.numeric(protocol["initial_parameters"], (2, 5), "parameter starts")
    state_bounds = np.array([latent.numeric(protocol["logit_bounds"], (2,), "logit bounds")] * (width - 2)
                            + [latent.numeric(protocol["boundary_bounds"], (2,), "boundary bounds")] * 2)
    frozen = None if fixed_parameters is None else latent.numeric(fixed_parameters, (5,), "frozen weights")
    if np.any(parameter_bounds[:, 0] >= parameter_bounds[:, 1]) or np.any(state_bounds[:, 0] >= state_bounds[:, 1]):
        raise ValueError("Finite strictly ordered bounds required")
    if frozen is not None and (np.any(frozen < parameter_bounds[:, 0]) or np.any(frozen > parameter_bounds[:, 1])):
        raise ValueError("Frozen weights leave admitted bounds")
    bounds = parameter_bounds if mode != "latent" else np.vstack(([parameter_bounds] if frozen is None else []) + [state_bounds] * len(rows))
    initializations = protocol["state_initializations"]
    if not isinstance(initializations, list) or len(initializations) != 2:
        raise ValueError("Exactly two state starts required")
    starts = []
    for index, initialization in enumerate(initializations):
        if not isinstance(initialization, dict) or set(initialization) != {"logit", "boundary"}:
            raise ValueError("Unexpected state-start fields")
        logit = latent.numeric(initialization["logit"], (), "start logit")
        boundary = latent.numeric(initialization["boundary"], (), "start boundary")
        local = np.r_[np.full(width - 2, logit), [boundary] * 2]
        start = parameters[index] if mode != "latent" else np.concatenate(([parameters[index]] if frozen is None else []) + [local] * len(rows))
        starts.append(latent.numeric(start, (len(bounds),), "start"))
    options = dict(protocol["optimizer"])
    if set(options) != {"method", "ftol", "xtol", "gtol", "max_nfev"} or options["method"] != "trf":
        raise ValueError("Only explicit TRF settings are admitted")
    for name in ("ftol", "xtol", "gtol"):
        if latent.numeric(options[name], (), name) <= np.finfo(float).eps:
            raise ValueError("TRF tolerances must exceed machine epsilon")
    budget = options["max_nfev"]
    if isinstance(budget, (bool, np.bool_)) or not isinstance(budget, (int, np.integer)) or budget < 1:
        raise ValueError("max_nfev must be a positive integer")
    for name in ("loss_scale", "gradient_difference_step", "gradient_absolute_tolerance"):
        if latent.numeric(protocol[name], (), name) <= 0:
            raise ValueError("Positive finite loss scale and QA settings required")
    directions = protocol["gradient_qa_directions"]
    if isinstance(directions, (bool, np.bool_)) or not isinstance(directions, (int, np.integer)) or not 1 <= directions <= 16:
        raise ValueError("QA direction count must be an integer in [1,16]")
    if any(np.any(start <= bounds[:, 0]) or np.any(start >= bounds[:, 1]) for start in starts):
        raise ValueError("Starts must be interior without clipping")
    step = protocol["gradient_difference_step"]
    if np.any(starts[0] - step <= bounds[:, 0]) or np.any(starts[0] + step >= bounds[:, 1]):
        raise ValueError("Central QA probes must be interior")
    return rows, frozen, bounds, starts, options


def fit(training, template, data, mode, protocol, fixed_parameters=None):
    """Fit prefix observations from two starts; select the lowest endpoint loss."""
    clock = time.perf_counter()
    rows, frozen, bounds, starts, options = _settings(training, template, data, mode, protocol, fixed_parameters)
    arguments = training, template, rows, mode, protocol["loss_scale"], frozen
    result = {"status": "rejected", "mode": mode, "fixed_parameters": frozen, "vector": None,
              "attempts": [], "counts": counters(training), "gradient_free": False,
              "derivative_mode": "batched_forward", "teacher_initial_state_access": mode == "oracle"}
    evaluator = Evaluator(*arguments)
    qa_clock = time.perf_counter()
    qa = {"status": "rejected", "history": evaluator.history, "counts": evaluator.counts, "probes": []}
    try:
        residual, jacobian = evaluator(starts[0], "qa_base")
        qa["loss"] = .5 * float(residual @ residual)
        step = protocol["gradient_difference_step"]
        for index in range(protocol["gradient_qa_directions"]):
            direction = np.cos((np.arange(len(starts[0])) + 1) * (index + 1))
            direction /= np.linalg.norm(direction)
            probes = [evaluator(starts[0] + sign * step * direction, "qa_probe")[0] for sign in (1., -1.)]
            analytic, numerical = jacobian @ direction, (probes[0] - probes[1]) / (2 * step)
            qa["probes"].append({"direction": direction, "analytic": analytic, "central_difference": numerical,
                                  "maximum_error": float(np.max(np.abs(analytic - numerical)))})
        qa["maximum_error"] = max(probe["maximum_error"] for probe in qa["probes"])
        qa["status"] = "passed" if qa["maximum_error"] <= protocol["gradient_absolute_tolerance"] else "rejected"
    except ERRORS as error:
        qa.update(error=type(error).__name__ + ": " + str(error), partial_trace=getattr(error, "partial_trace", None))
    qa["wall_seconds"] = time.perf_counter() - qa_clock
    result["gradient_qa"] = qa
    for start in starts:
        attempt_clock, evaluator = time.perf_counter(), Evaluator(*arguments)
        attempt = {"status": "not_run", "initial_vector": start.copy(), "counts": evaluator.counts, "history": evaluator.history}
        if qa["status"] == "passed":
            try:
                evaluator.counts["optimizer_calls"] += 1
                optimized = least_squares(lambda vector: evaluator(vector, "residual")[0], start.copy(),
                                          jac=lambda vector: evaluator(vector, "jacobian")[1],
                                          bounds=(bounds[:, 0], bounds[:, 1]), loss="linear", x_scale=1., tr_solver="exact", **options)
                attempt["returned_vector"] = np.array(optimized.x, copy=True)
                endpoint = latent.numeric(optimized.x, start.shape, "candidate")
                if np.any(endpoint < bounds[:, 0]) or np.any(endpoint > bounds[:, 1]):
                    raise ValueError("Candidate leaves bounds")
                residual, jacobian = evaluator(endpoint, "endpoint")
                attempt.update(status="candidate", vector=endpoint, train_loss=.5 * float(residual @ residual),
                               optimizer_success=bool(optimized.success), optimizer_status=int(optimized.status),
                               message=str(optimized.message), nfev=int(optimized.nfev), njev=int(optimized.njev))
            except ERRORS as error:
                attempt.update(status="rejected", error=type(error).__name__ + ": " + str(error), partial_trace=getattr(error, "partial_trace", None))
        attempt["wall_seconds"] = time.perf_counter() - attempt_clock
        result["attempts"].append(attempt)
    for report in (qa, *result["attempts"]):
        for name, amount in report["counts"].items():
            result["counts"][name] += amount
    candidates = [index for index, attempt in enumerate(result["attempts"]) if attempt["status"] == "candidate"]
    if candidates:
        selected = min(candidates, key=lambda index: result["attempts"][index]["train_loss"])
        result.update(status="candidate", selected_attempt=selected, vector=result["attempts"][selected]["vector"].copy(),
                      train_loss=result["attempts"][selected]["train_loss"])
    result.update(wall_seconds=time.perf_counter() - clock,
                  primitive_work_complete=result["counts"]["incomplete_work_calls"] == 0)
    return result
