"""Train-only numerical qualification; never updates or selects a model."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import time
import types
import zipfile

import numpy as np
import scipy

from bridge import (CENTER, SCALE, TRAINABLE_BODY, WEIGHT_SHAPES, PhaseBridge,
                    encode, initial_from_hidden, joint_terminal, select_weights,
                    sigmoid, softmax)
from source_loader import load_reference


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def distribution(values):
    values = np.asarray(values)
    return dict(min=float(values.min()), max=float(values.max()),
                quantiles=np.quantile(values, [0, .01, .5, .99, 1]).tolist())


def difference(a, b):
    a, b = np.asarray(a), np.asarray(b)
    absolute = np.abs(a-b)
    scaled = absolute/np.maximum(1, np.maximum(np.abs(a), np.abs(b)))
    return dict(max_absolute=float(absolute.max(initial=0)),
                max_scaled=float(scaled.max(initial=0)))


def load_arrays(archive, name, identities):
    raw = archive.read(name)
    identities[name] = dict(bytes=len(raw), sha256=sha(raw))
    with np.load(io.BytesIO(raw), allow_pickle=False) as value:
        return {key: value[key].copy() for key in value.files}


def terminal_value(network, initial, body, inputs, terminal):
    trace = network.run(inputs, body, initial)
    return float(sum(np.sum(a*b) for a, b in zip(trace.final_state, terminal)))


def coordinate_checks(bridge, body, hidden, rng):
    network = bridge.network
    initial = initial_from_hidden(hidden)
    inputs = np.zeros((4, 1))
    terminal = tuple(rng.standard_normal((2, 4, 2)))
    trace = network.run(inputs, body, initial)
    adjoint = network.pullback(trace, terminal=terminal)
    records = []
    for layer in range(2):
        for coordinate in range(8):
            index = np.unravel_index(coordinate, (4, 2))
            step = 2e-6*(1+abs(initial[layer][index]))
            plus, minus = [a.copy() for a in initial], [a.copy() for a in initial]
            plus[layer][index] += step
            minus[layer][index] -= step
            fd = (terminal_value(network, plus, body, inputs, terminal)
                  - terminal_value(network, minus, body, inputs, terminal))/(2*step)
            analytic = float(adjoint.initial[layer][index])
            records.append(dict(kind="initial", layer=layer, coordinate=coordinate,
                analytic=analytic, central=fd, **difference(analytic, fd)))
    for name in TRAINABLE_BODY:
        for index in np.ndindex(body[name].shape):
            step = 2e-6*(1+abs(body[name][index]))
            plus, minus = dict(body), dict(body)
            plus[name], minus[name] = body[name].copy(), body[name].copy()
            plus[name][index] += step
            minus[name][index] -= step
            fd = (terminal_value(network, initial, plus, inputs, terminal)
                  - terminal_value(network, initial, minus, inputs, terminal))/(2*step)
            analytic = float(adjoint.parameters[name][index])
            records.append(dict(kind="body", name=name, coordinate=list(index),
                analytic=analytic, central=fd, **difference(analytic, fd)))
    direction = rng.standard_normal(inputs.shape)
    step = 2e-5
    fd = (terminal_value(network, initial, body, inputs+step*direction, terminal)
          - terminal_value(network, initial, body, inputs-step*direction, terminal))/(2*step)
    held = dict(analytic=float(np.sum(adjoint.inputs*direction)), central=fd,
                explanation="Held-input gradient is zero because U_0=0; encoder uses adjoint.initial.")
    left = network.run(inputs[:2], body, initial)
    right = network.run(inputs[2:], body, left.final_state)
    right_bar = network.pullback(right, terminal=terminal)
    left_bar = network.pullback(left, terminal=right_bar.initial)
    stream = dict(
        primal_bitwise_equal=all(np.array_equal(a, np.concatenate((b, c[1:])))
                                for a, b, c in zip(trace.states, left.states, right.states)),
        initial=difference(np.asarray(adjoint.initial), np.asarray(left_bar.initial)),
        inputs=difference(adjoint.inputs, np.concatenate((left_bar.inputs, right_bar.inputs))),
        parameters={name: difference(adjoint.parameters[name], left_bar.parameters[name]
                     + right_bar.parameters[name]) for name in body})
    return records, held, stream, dict(trace.work)


def joint_checks(bridge, weights, body, x, target, label, rng):
    start = time.perf_counter()
    loss, weight_grad, body_grad, input_grad, metrics = bridge.loss_and_grad(
        weights, body, x, target, label)
    initial_wall = time.perf_counter()-start
    records = []
    step = 2e-5
    for family, values, gradient in (("encoder_head", weights, weight_grad),
                                     ("body", body, body_grad)):
        names = tuple(WEIGHT_SHAPES) if family == "encoder_head" else TRAINABLE_BODY
        for name in names:
            direction = rng.standard_normal(values[name].shape)
            direction /= np.linalg.norm(direction)
            plus, minus = dict(values), dict(values)
            plus[name] = values[name]+step*direction
            minus[name] = values[name]-step*direction
            kwargs = (plus, body) if family == "encoder_head" else (weights, plus)
            p = bridge.forward(*kwargs, x)
            kwargs = (minus, body) if family == "encoder_head" else (weights, minus)
            m = bridge.forward(*kwargs, x)
            fd = (joint_terminal(p.probabilities, p.image, target, label)[0]
                  - joint_terminal(m.probabilities, m.image, target, label)[0])/(2*step)
            analytic = float(np.sum(gradient[name]*direction))
            records.append(dict(family=family, name=name, analytic=analytic,
                                central=fd, **difference(analytic, fd)))
    direction = np.zeros_like(x, dtype=np.float64)
    direction[:, :64] = rng.standard_normal((len(x), 64))
    direction /= np.linalg.norm(direction)
    p, m = (bridge.forward(weights, body, x+sign*step*direction) for sign in (1, -1))
    fd = (joint_terminal(p.probabilities, p.image, target, label)[0]
          - joint_terminal(m.probabilities, m.image, target, label)[0])/(2*step)
    analytic = float(np.sum(input_grad*direction))
    records.append(dict(family="observed_input_pixels", name="first_64_coordinates",
                        analytic=analytic, central=fd, **difference(analytic, fd)))
    norm = lambda arrays: float(np.sqrt(sum(np.sum(a*a) for a in arrays)))
    norms = dict(encoder=norm(weight_grad[k] for k in weight_grad if k.startswith("encoder")),
                 head=norm(weight_grad[k] for k in weight_grad if not k.startswith("encoder")),
                 body=norm(body_grad.values()), input=float(np.linalg.norm(input_grad)),
                 encoder_initial=metrics["encoder_initial_cotangent_l2"])
    return dict(loss=loss, metrics=metrics, directional_checks=records,
                gradient_norms=norms, first_forward_backward_wall_seconds=initial_wall)


def run(args):
    here = Path(__file__).resolve().parent
    protocol_bytes = (here/"QUALIFICATION_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    tolerance = protocol["predeclared_checks"]
    raw_archive = Path(args.archive).read_bytes()
    if sha(raw_archive) != protocol["archive_sha256"]:
        raise ValueError("Input archive identity differs")
    identities = {}
    archive = zipfile.ZipFile(io.BytesIO(raw_archive))
    data = load_arrays(archive, protocol["read_data_member"], identities)
    if (data["x"].shape != (1078, 128) or data["target"].shape != (1078, 64)
            or data["label"].shape != (1078,) or len(np.unique(data["id"])) != 1078):
        raise ValueError("Original training split differs")
    legacy_source = archive.read("source/numpy_model.py")
    identities["source/numpy_model.py"] = dict(bytes=len(legacy_source), sha256=sha(legacy_source))
    legacy = types.ModuleType("unchanged_frozen_numpy_model")
    exec(compile(legacy_source, "unchanged_frozen_numpy_model.py", "exec"), legacy.__dict__)
    bridge = PhaseBridge(load_reference(args.reference_root))
    result = dict(schema="hepta.ndu.hcsn-bridge.qualification.v1", passed=False,
        protocol_sha256=sha(protocol_bytes), source_ref=json.loads(
            (here/"SOURCE_MANIFEST.json").read_text())["source_ref"],
        local_source_sha256={name: sha((here/name).read_bytes()) for name in
            ("bridge.py", "source_loader.py", "qualify_bridge.py", "SOURCE_MANIFEST.json")},
        archive_sha256=sha(raw_archive), read_archive_members=identities,
        train_rows=1078, training_row_ids_sha256=sha(data["id"].tobytes()),
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        network_configuration=bridge.network.configuration(),
        no_optimizer_or_parameter_updates=True, validation_or_test_scoring=False,
        seeds={}, checks={})
    for seed in protocol["seeds"]:
        source = load_arrays(archive, f"old_bundle/run/training/seed_{seed}/joint.npz", identities)
        weights, body = select_weights(source), bridge.initial_body(seed)
        first, hidden = encode(weights, data["x"].astype(np.float64))
        states = CENTER+SCALE*hidden.reshape(-1, 2, 4, 2)
        cell = bridge.network.cells[0][0]
        xs, vs = states[..., 0], states[..., 1]
        channels = np.array([cell.channels(float(value)) for value in xs.ravel()])
        ranges = dict(hidden=distribution(hidden), initial_x=distribution(xs),
            initial_v=distribution(vs), field_boundary=cell.boundary, field_upper=cell.model.upper,
            constant_extension_count=int(np.count_nonzero((xs <= cell.boundary) | (xs >= cell.model.upper))),
            channel={name: distribution(channels[:, k]) for k, name in
                     enumerate(("call", "risk", "call_slope", "risk_slope"))},
            both_channel_slopes_zero=int(np.count_nonzero(np.all(channels[:, 2:] == 0, axis=1))))
        zero = bridge.forward(weights, body, data["x"], steps=0)
        plain_p = softmax(hidden @ weights["text_head.weight"].T+weights["text_head.bias"])
        plain_i = sigmoid(hidden @ weights["image_head.weight"].T+weights["image_head.bias"])
        old_h, old_t, old_i = legacy._draft(source, data["x"])
        zero_step = dict(rows=len(hidden),
            binary64={"latent": difference(zero.latent, hidden),
                      "probabilities": difference(zero.probabilities, plain_p),
                      "image": difference(zero.image, plain_i)},
            original_binary32={"latent": difference(zero.latent, old_h),
                "probabilities": difference(zero.probabilities, legacy._softmax(old_t)),
                "image": difference(zero.image, legacy._sigmoid(old_i))},
            bitwise_identity_claimed=False, work=dict(zero.work))
        rng = np.random.Generator(np.random.PCG64(2026122323+seed))
        coordinate, held, stream, work = coordinate_checks(bridge, body, hidden[0], rng)
        joint = joint_checks(bridge, weights, body, data["x"][:2].astype(np.float64),
                             data["target"][:2], data["label"][:2], rng)
        records = dict(initial_ranges=ranges, body_initial={k: v.tolist() for k, v in body.items()},
            zero_step=zero_step, coordinate_vjps=coordinate, held_drive_direction=held,
            streaming=stream, one_row_fixed_k4_work=work, joint_terminal=joint)
        result["seeds"][str(seed)] = records
        result["checks"][str(seed)] = dict(
            initial_interior=ranges["constant_extension_count"] == 0,
            all_channels_interior_slopes=ranges["both_channel_slopes_zero"] == 0,
            zero_step_f64=max(a["max_absolute"] for a in zero_step["binary64"].values())
                <= tolerance["zero_step_f64_absolute_tolerance"],
            zero_step_f32=max(a["max_absolute"] for a in zero_step["original_binary32"].values())
                <= tolerance["zero_step_original_f32_absolute_tolerance"],
            coordinates=len(coordinate) == 40 and max(a["max_scaled"] for a in coordinate)
                <= tolerance["coordinate_vjp_scaled_tolerance"],
            held_drive_zero=held["analytic"] == 0 and held["central"] == 0,
            stream_primal=stream["primal_bitwise_equal"],
            stream_adjoint=max(a["max_scaled"] for a in [stream["initial"], stream["inputs"],
                              *stream["parameters"].values()])
                <= tolerance["stream_adjoint_scaled_tolerance"],
            joint_directions=max(a["max_scaled"] for a in joint["directional_checks"])
                <= tolerance["joint_directional_vjp_scaled_tolerance"],
            nonzero_joint_grads=min(joint["gradient_norms"].values())
                > tolerance["nonzero_encoder_body_head_gradient_l2_minimum"],
            work=work["cell_rhs_evaluations"] == 256 and work["scalar_channel_evaluations"] == 288
                and work["rk4_cell_substeps"] == 64)
    result["passed"] = all(all(check.values()) for check in result["checks"].values())
    result["scope"] = protocol["scope"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--reference-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Preserve previous qualification evidence")
    start = time.perf_counter()
    try:
        result = run(args)
    except Exception as error:
        result = dict(schema="hepta.ndu.hcsn-bridge.qualification.v1", passed=False,
                      error_type=type(error).__name__, error=str(error))
    result["qualification_wall_seconds"] = time.perf_counter()-start
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(passed=result["passed"], report_sha256=sha(output.read_bytes()),
                         wall_seconds=result["qualification_wall_seconds"])))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
