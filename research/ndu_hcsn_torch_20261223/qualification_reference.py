"""Unchanged scalar physics and actual-storage casts, independent of Torch VJP."""
import numpy as np

BODY_NAMES = ("bias_0", "U_1", "bias_1")


def cotangent(n, offset=1):
    index = np.arange(n*16, dtype=np.int64)
    values = ((37*index+offset) % 29)-14
    values[values == 0] = 1
    return values.reshape(n, 16).astype(np.float64)/16


def storage(value, dtype):
    return np.array(value, dtype=np.dtype(dtype), order="C", copy=True)


def stored_body(body, dtype):
    return {name: storage(value, dtype).astype(np.float64)
            for name, value in body.items()}


def preactivation(context, model, n):
    weights, _ = context.models[model]
    x = context.x[:n]
    first = np.tanh(x @ weights["encoder.0.weight"].T+weights["encoder.0.bias"])
    return first @ weights["encoder.2.weight"].T+weights["encoder.2.bias"]


def actual_inputs(context, model, n, dtype):
    z = preactivation(context, model, n)
    hidden = storage(np.tanh(z), dtype)
    return z, hidden, stored_body(context.models[model][1], dtype)


def body_arrays(body, prefix="body"):
    return {prefix+"_"+name: np.array(value, copy=True)
            for name, value in body.items()}


def scalar_forward(context, hidden, body, steps):
    network, bridge = context.scalar.network, context.bridge
    h = np.asarray(hidden, np.float64)
    checked = context.scalar.check_body(body)
    traces, latent = [], []
    for row in h:
        initial = bridge.initial_from_hidden(row)
        trace = network.run(np.zeros((steps, 1)), checked, initial)
        traces.append(trace)
        latent.append(bridge.latent_from_state(trace.final_state))
    return np.asarray(latent, np.float64), tuple(traces)


def scalar_value_and_grad(context, hidden, body, steps, seed, dtype, capture=None):
    observed = {} if capture is None else capture
    latent, traces = scalar_forward(context, hidden, body, steps)
    observed["latent"] = storage(latent, dtype)
    result = {name: np.zeros_like(body[name], dtype=np.float64)
              for name in BODY_NAMES}
    hidden_bar, input_bar, inactive_bar = [], [], []
    for trace, row_seed in zip(traces, np.asarray(seed, np.float64)):
        terminal = tuple((row_seed/context.bridge.SCALE).reshape(2, 4, 2))
        adjoint = context.scalar.network.pullback(trace, terminal=terminal)
        hidden_bar.append(context.bridge.SCALE*np.concatenate(
            [layer.reshape(-1) for layer in adjoint.initial]))
        for name in BODY_NAMES:
            result[name] += adjoint.parameters[name]
        input_bar.append(adjoint.inputs)
        inactive_bar.append(adjoint.parameters["U_0"])
    observed["hidden_grad"] = storage(hidden_bar, dtype)
    observed.update({name+"_grad": storage(result[name], dtype)
                     for name in BODY_NAMES})
    inactive = dict(external_input_grad=np.asarray(input_bar),
                    inactive_U0_grad=np.asarray(inactive_bar))
    if any(np.any(value != 0) for value in inactive.values()):
        raise AssertionError("Scalar zero-input interface acquired a nonzero inactive derivative")
    return observed, traces, inactive


def branch_observables(context, traces):
    """Every original scalar stage and endpoint, including initial endpoints."""
    network = context.scalar.network
    n, length = len(traces), len(traces[0].inputs)
    states = np.empty((n, length+1, 2, 4), np.float64)
    stages = np.empty((n, length, 2, 2, 4, 4), np.float64)
    for row, trace in enumerate(traces):
        for layer in range(2):
            states[row, :, layer] = trace.states[layer][..., 0]
            for time in range(length):
                stages[row, time, layer] = trace.steps[time][layer].stage_states[..., 0]
    def labels(values, layer_axis):
        result = np.empty(values.shape, np.uint8)
        for layer in range(2):
            selector = [slice(None)]*values.ndim
            selector[layer_axis] = layer
            for coordinate in range(4):
                selector[-1] = coordinate
                key = tuple(selector)
                cell = network.cells[layer][coordinate]
                x = values[key]
                lower = x <= cell.boundary
                upper = x >= cell.model.upper
                interior = ~(lower | upper)
                small = np.maximum(cell.scalar.p, -cell.scalar.n)*(x-cell.boundary) < .01
                labels_for_cell = np.full(x.shape, 2, np.uint8)
                labels_for_cell[lower] = 0
                labels_for_cell[upper] = 3
                labels_for_cell[interior & small] = 1
                result[key] = labels_for_cell
        return result
    return dict(endpoint_x=states, stage_x=stages,
                endpoint_branch=labels(states, 2), stage_branch=labels(stages, 2))


def branch_equal(left, right):
    return all(left[name].shape == right[name].shape
               and np.array_equal(left[name], right[name])
               for name in ("endpoint_branch", "stage_branch"))
