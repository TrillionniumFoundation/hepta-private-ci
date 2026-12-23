"""Independent scalar trace adaptation, complete adjoints and numeric checks."""
from dataclasses import replace
from types import MappingProxyType
import numpy as np

from records import array_trace_arrays, header, sha


def freeze(value):
    value = np.asarray(value, np.float64, order="C")
    if not np.isfinite(value).all():
        raise ValueError("Nonfinite derivative record")
    return np.frombuffer(value.tobytes(), value.dtype).reshape(value.shape)


def dyadic(shape, offset):
    numerator = (np.arange(int(np.prod(shape)), dtype=np.int64) * 37 + offset) % 29 - 14
    numerator[numerator == 0] = 1
    return freeze((numerator / 16).reshape(shape))


def make_seeds(length, n):
    return dict(terminal=dyadic((n, 2, 4, 2), 1),
                margin=dyadic((length, n, 4), 7),
                channels=dyadic((length, n, 4, 2), 13))


def scalar_rows(context, trace):
    """Rebuild original Trace classes without recomputing a forward field."""
    Trace, Step = context.phase_globals["Trace"], context.phase_globals["LayerStep"]
    length, n, _ = trace.inputs.shape
    work = MappingProxyType(dict(cell_rhs_evaluations=64 * length,
        scalar_channel_evaluations=72 * length, rk4_cell_substeps=16 * length,
        trainable_parameters=28))
    rows = []
    for row in range(n):
        steps = tuple(tuple(Step(
            freeze(trace.messages[layer][t, row]), freeze(trace.drives[t, row, layer]),
            freeze(trace.stage_states[t, layer, :, :, row]),
            freeze(trace.stage_rhs[t, layer, :, :, row]),
            freeze(trace.stage_x_slopes[t, layer, :, :, row])) for layer in range(2))
            for t in range(length))
        rows.append(Trace(trace.signature, freeze(trace.inputs[:, row]), trace.parameters,
            tuple(freeze(trace.states[:, row, layer]) for layer in range(2)),
            tuple(freeze(trace.layer_margins[:, row, layer]) for layer in range(2)),
            tuple(freeze(trace.layer_channels[:, row, layer]) for layer in range(2)),
            tuple(freeze(trace.channel_slopes[:, row, layer]) for layer in range(2)), steps, work))
    return tuple(rows)


def scalar_vjp(context, traces, seeds):
    adjoints = tuple(context.scalar.network.pullback(trace,
        terminal=tuple(seeds["terminal"][row]), margin=seeds["margin"][:, row],
        channels=seeds["channels"][:, row]) for row, trace in enumerate(traces))
    arrays = dict(initial=freeze(np.asarray([a.initial for a in adjoints])),
                  inputs=freeze(np.stack([a.inputs for a in adjoints], axis=1)))
    for name in adjoints[0].parameters:
        values = freeze(np.stack([a.parameters[name] for a in adjoints]))
        arrays["per_sample/" + name] = values
        arrays["parameters/" + name] = freeze(values.sum(axis=0))
    work = {name: sum(a.work[name] for a in adjoints) for name in adjoints[0].work}
    return arrays, work, adjoints


def adjoint_arrays(adjoint):
    result = dict(initial=adjoint.initial, inputs=adjoint.inputs)
    result.update({"parameters/" + k: v for k, v in adjoint.parameters.items()})
    result.update({"per_sample/" + k: v for k, v in adjoint.parameters_per_sample.items()})
    return result


def bridge_arrays(result):
    loss, weights, body, inputs, metrics = result
    arrays = dict(loss=np.array([loss], np.float64), inputs=inputs,
        encoder_initial_cotangent_l2=np.array([metrics["encoder_initial_cotangent_l2"]], np.float64))
    arrays.update({"weights/" + k: v for k, v in weights.items()})
    arrays.update({"body/" + k: v for k, v in body.items()})
    return arrays


def compare(reference, candidate, tolerance, aggregate=False):
    if set(reference) != set(candidate):
        return dict(passed=False, field_sets_differ=True,
                    reference_fields=sorted(reference), candidate_fields=sorted(candidate))
    fields = {}
    for name, left in reference.items():
        right = candidate[name]
        if (left.shape != right.shape or left.dtype != right.dtype
                or not np.isfinite(left).all() or not np.isfinite(right).all()):
            fields[name] = dict(passed=False, reason="shape_dtype_or_finite")
            continue
        scale = np.abs(left)
        if aggregate and name.startswith("parameters/"):
            scale = np.abs(reference["per_sample/" + name.split("/", 1)[1]]).sum(axis=0)
        allowed = tolerance["atol"] + tolerance["rtol"] * scale
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            difference = np.abs(left - right)
            ratio = float(np.max(difference / allowed, initial=0))
            absolute = float(np.max(difference, initial=0))
        fields[name] = dict(passed=bool(np.all(difference <= allowed)),
            max_absolute=absolute if np.isfinite(absolute) else None,
            max_tolerance_ratio=ratio if np.isfinite(ratio) else None,
            elements=int(left.size), unequal_values=int(np.count_nonzero(left != right)),
            reference_sha256=sha(left.tobytes()), candidate_sha256=sha(right.tobytes()))
    return dict(passed=all(item["passed"] for item in fields.values()), fields=fields)


def trace_fingerprint(trace):
    arrays = array_trace_arrays(trace)
    arrays.update({"body/" + k: v for k, v in trace.parameters.items()})
    return dict(signature=trace.signature, work=dict(trace.work), arrays={name:
        sha(header(value.dtype.str, value.shape) + value.tobytes()) for name, value in arrays.items()})


def trace_slice(trace, rows=None, start=0, stop=None):
    """Slice every saved coefficient; never rerun the forward map."""
    stop = len(trace.inputs) if stop is None else stop
    rows = np.arange(trace.inputs.shape[1]) if rows is None else np.asarray(rows, dtype=np.int64)
    length, n = stop - start, len(rows)
    if not 0 <= start <= stop <= len(trace.inputs) or n == 0:
        raise ValueError("Invalid saved trace slice")
    values = {}
    for name in ("inputs", "layer_margins", "layer_channels", "channel_slopes", "drives"):
        values[name] = freeze(np.take(getattr(trace, name)[start:stop], rows, axis=1))
    values["states"] = freeze(np.take(trace.states[start:stop + 1], rows, axis=1))
    values["messages"] = tuple(freeze(np.take(value[start:stop], rows, axis=1)) for value in trace.messages)
    for name in ("stage_states", "stage_rhs", "stage_x_slopes"):
        values[name] = freeze(np.take(getattr(trace, name)[start:stop], rows, axis=4))
    values["work"] = MappingProxyType(dict(cell_rhs_evaluations=64 * n * length,
        scalar_channel_evaluations=72 * n * length, rk4_cell_substeps=16 * n * length,
        trainable_parameters=28, held_external_weight_coordinates=4,
        eligible_body_parameter_coordinates=24, array_rhs_calls=16 * length,
        array_channel_calls=18 * length))
    return replace(trace, **values)


def seed_slice(seeds, rows=None, start=0, stop=None, terminal=None):
    stop = len(seeds["margin"]) if stop is None else stop
    rows = np.arange(len(seeds["terminal"])) if rows is None else np.asarray(rows, dtype=np.int64)
    return dict(terminal=freeze(np.take(seeds["terminal"], rows, axis=0) if terminal is None else terminal),
        margin=freeze(np.take(seeds["margin"][start:stop], rows, axis=1)),
        channels=freeze(np.take(seeds["channels"][start:stop], rows, axis=1)))


def exact_zero_inputs(arrays):
    return bool(np.all(arrays["inputs"] == 0) and np.all(arrays["per_sample/U_0"] == 0)
                and np.all(arrays["parameters/U_0"] == 0))


def work_check(reference_work, candidate_work, length, n):
    expected = dict(cell_jacobian_transposes=64 * length * n,
                    new_scalar_channel_evaluations=0, affine_pullbacks=2 * length * n)
    return dict(passed=all(reference_work.get(k) == v == candidate_work.get(k) for k, v in expected.items()),
                expected=expected, reference=reference_work, candidate=dict(candidate_work))
