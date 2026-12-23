"""Fixed independent scalar objectives and all predeclared difference stencils."""
import numpy as np

from records import array_trace_arrays, scalar_trace_arrays
from vjp_records import adjoint_arrays, bridge_arrays, dyadic, freeze, make_seeds


def direction(shape):
    value = dyadic(shape, 19)
    return freeze(value / np.linalg.norm(value))


def branches(context, traces):
    arrays = scalar_trace_arrays(traces)
    cell = context.scalar.network.cells[0][0]
    result = {}
    for name, value in (("state_x", arrays["states"][..., 0]),
                        ("stage_x", arrays["stage_states"][..., 0])):
        lower, upper = value <= cell.boundary, value >= cell.model.upper
        small = max(cell.scalar.p, -cell.scalar.n) * (value - cell.boundary) < 0.01
        label = np.where(lower, 0, np.where(upper, 3, np.where(small, 1, 2))).astype(np.uint8)
        result[name] = value
        result["branch/" + name] = label
    return result


def branch_record(context, arrays):
    cell = context.scalar.network.cells[0][0]
    cut = cell.boundary + 0.01 / max(cell.scalar.p, -cell.scalar.n)
    result = {}
    for name in ("state_x", "stage_x"):
        values, labels = arrays[name], arrays["branch/" + name]
        result[name] = dict(counts=[int(np.count_nonzero(labels == i)) for i in range(4)],
            minimum_distance_to_lower=float(np.min(np.abs(values - cell.boundary))),
            minimum_distance_to_upper=float(np.min(np.abs(values - cell.model.upper))),
            minimum_distance_to_series_cut=float(np.min(np.abs(values - cut))))
    return result


def kernel_objective(context, initial, body, seeds):
    body = context.scalar.check_body(body)
    length, n = len(seeds["margin"]), len(initial)
    traces = tuple(context.scalar.network.run(np.zeros((length, 1)), body, tuple(row)) for row in initial)
    terminal = np.asarray([trace.final_state for trace in traces], np.float64)
    margin = np.stack([trace.layer_margins[-1] for trace in traces], axis=1)
    channels = np.stack([trace.layer_channels[-1] for trace in traces], axis=1)
    value = float(np.sum(terminal * seeds["terminal"]) + np.sum(margin * seeds["margin"])
                  + np.sum(channels * seeds["channels"]))
    arrays = dict(terminal=terminal, margin=margin, channels=channels, initial=initial)
    arrays.update(branches(context, traces))
    return value, arrays


def bridge_objective(context, weights, body, x, target, label):
    batch = context.scalar.forward(weights, body, x, 4)
    mse = np.array([np.dot(1 + 3 * truth, (image - truth)**2) / np.sum(1 + 3 * truth)
                    for image, truth in zip(batch.image, target)], np.float64)
    correct = batch.probabilities[np.arange(len(x)), label]
    quality = correct * (1 - mse)
    arrays = dict(probabilities=batch.probabilities, image=batch.image, target=target, label=label,
                  weighted_mse=mse, correct_probability=correct, quality=quality, x=x)
    arrays.update(branches(context, batch.traces))
    return -float(np.mean(quality)), arrays


def safe_evaluation(call, changed):
    try:
        value, arrays = call()
        if not np.isfinite(value):
            raise ArithmeticError("Nonfinite independent objective")
        arrays.update(changed)
        return value, arrays, None
    except Exception as error:
        return None, changed, dict(type=type(error).__name__, message=str(error))


def stencil(context, store, case, baseline, vector, adjoint_dot, evaluate):
    specification = context.vjp_protocol["finite_difference"]
    store.pair(case + "/direction", dict(direction=vector, adjoint_dot=np.array([adjoint_dot])), {})
    values, records = {}, []
    for index, step in enumerate(specification["steps"]):
        for sign, name in ((1, "plus"), (-1, "minus")):
            value, arrays, error = evaluate(sign * step)
            # Both sides are original-scalar observations: baseline versus
            # perturbation. XOR is only lossless storage, not an equality test.
            bases = {key: baseline[key] for key in arrays if key in baseline}
            store.pair(case + f"/h{index}_{name}", bases, arrays)
            labels_same = error is None and all(
                arrays[name].shape == baseline[name].shape and np.array_equal(arrays[name], baseline[name])
                for name in ("branch/state_x", "branch/stage_x"))
            record = dict(step=step, sign=sign, value=value, error=error,
                          perturbed_array_side="candidate", baseline_array_side="reference",
                          branch_labels_unchanged=bool(labels_same))
            if error is None:
                record["branches"] = branch_record(context, arrays)
            records.append(record)
            values[index, sign] = value
    result = dict(case=case, adjoint_dot=float(adjoint_dot), stencils=records, passed=False)
    if any(item["error"] is not None for item in records):
        return result
    numerical = [(values[i, 1] - values[i, -1]) / (2 * step)
                 for i, step in enumerate(specification["steps"])]
    richardson = (4 * numerical[1] - numerical[0]) / 3
    errors = [abs(value - adjoint_dot) / (1 + abs(value) + abs(adjoint_dot))
              for value in numerical + [richardson]]
    result.update(centered=numerical, richardson=richardson, scaled_errors=errors,
        passed=bool(np.isfinite(adjoint_dot) and all(item["branch_labels_unchanged"] for item in records)
            and errors[0] <= specification["centered_limit"] and errors[1] <= specification["centered_limit"]
            and errors[2] <= specification["extrapolated_limit"]))
    store.pair(case + "/differences", dict(centered=np.array(numerical), richardson=np.array([richardson]),
        scaled_errors=np.array(errors), objective_values=np.array([[values[i, 1], values[i, -1]] for i in range(2)])), {})
    return result


def kernel_differences(context, store, prefix, weights, body):
    batch = context.scalar.forward(weights, body, context.x[:2], 4)
    initial = freeze(np.asarray([np.stack([layer[0] for layer in trace.states]) for trace in batch.traces]))
    seeds = make_seeds(4, 2)
    baseline_value, baseline = kernel_objective(context, initial, body, seeds)
    baseline.update({"seed/" + k: v for k, v in seeds.items()})
    baseline["objective"] = np.array([baseline_value])
    store.pair(prefix + "/kernel_baseline", baseline, {})
    trace = context.candidate.run(np.zeros((4, 2, 1)), body, initial)
    adjoint = context.vjp.pullback(trace, **seeds)
    store.pair(prefix + "/kernel_candidate_forward", {}, array_trace_arrays(trace))
    store.pair(prefix + "/kernel_candidate_adjoint", {}, adjoint_arrays(adjoint))
    results = []
    for row in range(2):
        vector = np.zeros_like(initial)
        vector[row] = direction(initial[row].shape)
        dot = float(np.sum(adjoint.initial * vector))
        def evaluate(amount):
            changed = initial + amount * vector
            return safe_evaluation(lambda: kernel_objective(context, changed, body, seeds), {"perturbed/initial": changed})
        results.append(stencil(context, store, prefix + f"/initial_row_{row}", baseline, vector, dot, evaluate))
    for name in context.bridge.TRAINABLE_BODY:
        vector = direction(body[name].shape)
        dot = float(np.sum(adjoint.parameters[name] * vector))
        def evaluate(amount):
            changed = dict(body)
            changed[name] = body[name] + amount * vector
            return safe_evaluation(lambda: kernel_objective(context, initial, changed, seeds),
                                   {"perturbed/" + name: changed[name]})
        results.append(stencil(context, store, prefix + "/kernel_body/" + name, baseline, vector, dot, evaluate))
    return results


def bridge_differences(context, store, prefix, weights, body):
    x, target, label = context.x[:2], context.target[:2], context.label[:2]
    baseline_value, baseline = bridge_objective(context, weights, body, x, target, label)
    baseline["objective"] = np.array([baseline_value])
    store.pair(prefix + "/bridge_baseline", baseline, {})
    adjoint = context.vjp.loss_and_grad(weights, body, x, target, label, 4)
    store.pair(prefix + "/bridge_candidate_adjoint", {}, bridge_arrays(adjoint))
    results = []
    for name in context.bridge.WEIGHT_SHAPES:
        vector = direction(weights[name].shape)
        dot = float(np.sum(adjoint[1][name] * vector))
        def evaluate(amount):
            changed = dict(weights)
            changed[name] = weights[name] + amount * vector
            return safe_evaluation(lambda: bridge_objective(context, changed, body, x, target, label),
                                   {"perturbed/" + name: changed[name]})
        results.append(stencil(context, store, prefix + "/bridge_weights/" + name, baseline, vector, dot, evaluate))
    for name in context.bridge.TRAINABLE_BODY:
        vector = direction(body[name].shape)
        dot = float(np.sum(adjoint[2][name] * vector))
        def evaluate(amount):
            changed = dict(body)
            changed[name] = body[name] + amount * vector
            return safe_evaluation(lambda: bridge_objective(context, weights, changed, x, target, label),
                                   {"perturbed/" + name: changed[name]})
        results.append(stencil(context, store, prefix + "/bridge_body/" + name, baseline, vector, dot, evaluate))
    vector = direction(x.shape)
    dot = float(np.sum(adjoint[3] * vector))
    def evaluate(amount):
        changed = x + amount * vector
        return safe_evaluation(lambda: bridge_objective(context, weights, body, changed, target, label),
                               {"perturbed/x": changed})
    results.append(stencil(context, store, prefix + "/bridge_inputs", baseline, vector, dot, evaluate))
    return results


def finite_difference_cases(context, store, report_progress=None):
    models = []
    for key, (weights, body) in context.models.items():
        prefix = "finite_difference/" + "/".join(map(str, key))
        sections, errors = {}, {}
        for name, operation in (("kernel", kernel_differences), ("bridge", bridge_differences)):
            try:
                sections[name] = operation(context, store, prefix, weights, body)
            except Exception as error:
                sections[name] = []
                errors[name] = dict(type=type(error).__name__, message=str(error))
        passed = (len(sections["kernel"]) == 5 and len(sections["bridge"]) == 12 and not errors
                  and all(item["passed"] for values in sections.values() for item in values))
        models.append(dict(model=list(key), passed=bool(passed), errors=errors, **sections))
        if report_progress:
            report_progress(dict(section="finite_difference", completed_models=len(models)))
    return dict(passed=len(models) == 12 and all(item["passed"] for item in models), models=models,
                planned_directions=204, directions_retained=sum(len(m[s]) for m in models for s in ("kernel", "bridge")))
