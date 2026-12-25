"""Analytic forward sensitivities for the separately pinned real operators."""

import numpy as np

HEADS = ("Wh", "bh", "Wy", "by")


def parameter_layout(params, keys):
    offsets, coordinates, start = {}, [], 0
    for key in sorted(keys):
        value = params[key]
        offsets[key] = slice(start, start + value.size)
        coordinates.extend((key, index) for index in np.ndindex(value.shape))
        start += value.size
    return offsets, coordinates


def flatten(values, coordinates):
    return np.array([values[key][index] for key, index in coordinates])


def independent_loss(logits, allowed, weights):
    """Ordinary probability formula, restricted to the declared moderate domain.

    Does not call the production loss or any production backward function.
    The finite-difference oracle differentiates only this scalar plus real forward.
    """
    mass = np.exp(logits - logits.max(axis=1, keepdims=True))
    total = mass.sum(axis=1)
    accepted = (mass * allowed).sum(axis=1)
    weight = weights / weights.max()
    weight = weight / weight.sum()
    loss = float(-weight @ np.log(accepted / total))
    derivative = weight[:, None] * (
        mass / total[:, None] - mass * allowed / accepted[:, None]
    )
    return loss, derivative


def immediate_partials(model, item, row, offsets, count):
    """Return J[output,input] and B[output,parameter]; h @ U uses U.T."""
    p, h = model.params, model.h
    direct = np.zeros((h, count))

    def affine(name, vector, output_gate):
        direct[:, offsets["W" + name]] = np.einsum(
            "jk,i->jik", output_gate, vector
        ).reshape(h, -1)
        direct[:, offsets["b" + name]] = output_gate

    if model.kind == "diag_ssm":
        x, previous, n, alpha = item
        gate = np.diag((1 - alpha) * (1 - n[row] ** 2))
        affine("x", x[row], gate)
        direct[:, offsets["decay"]] = np.diag(
            (previous[row] - n[row]) * alpha * (1 - alpha)
        )
        return np.diag(alpha), direct
    if model.kind == "gru":
        x, previous, z, r, n = (value[row] for value in item)
        gates = {
            "n": np.diag(z * (1 - n**2)),
            "z": np.diag((n - previous) * z * (1 - z)),
        }
        gates["r"] = gates["n"] @ p["Un"].T @ np.diag(
            previous * r * (1 - r)
        )
        jacobian = (
            np.diag(1 - z)
            + gates["z"] @ p["Uz"].T
            + gates["r"] @ p["Ur"].T
            + gates["n"] @ p["Un"].T @ np.diag(r)
        )
        for name, gate in gates.items():
            affine(name, x, gate)
            recurrent = r * previous if name == "n" else previous
            direct[:, offsets["U" + name]] = np.einsum(
                "jk,i->jik", gate, recurrent
            ).reshape(h, -1)
        return jacobian, direct
    if model.kind == "cfc":
        u, dt, f1, f2, gate = (value[row] for value in item)
        gate_derivative = (f2 - f1) * gate * (1 - gate)
        gates = {
            "f1": np.diag((1 - gate) * (1 - f1**2)),
            "f2": np.diag(gate * (1 - f2**2)),
            "ta": np.diag(gate_derivative * dt[0]),
            "tb": np.diag(gate_derivative),
        }
        jacobian = np.zeros((h, h))
        for name, derivative in gates.items():
            affine(name, u, derivative)
            jacobian += derivative @ p["W" + name][model.d :, :].T
        return jacobian, direct
    raise ValueError("operator outside frozen study")


def forward_sensitivities(model, x, action, allowed, weights, record_step):
    offsets, coordinates = parameter_layout(
        model.params, set(model.params).difference(HEADS)
    )
    batch, width, count = len(x), model.h, len(coordinates)
    exact = np.zeros((batch, width, count))
    local = np.zeros_like(exact)
    owner = np.array([index[-1] for _, index in coordinates])
    compressed = np.zeros((batch, count)) if model.kind == "diag_ssm" else None
    state = model.initial_state(batch)
    for time in range(x.shape[1]):
        state, item = model._step(x[:, time], state)
        jacobians, direct = [], []
        for row in range(batch):
            jacobian, partial = immediate_partials(model, item, row, offsets, count)
            exact[row] = jacobian @ exact[row] + partial
            local[row] = np.diag(jacobian)[:, None] * local[row] + partial
            if compressed is not None:
                compressed[row] = (
                    np.diag(jacobian)[owner] * compressed[row]
                    + partial[owner, np.arange(count)]
                )
            jacobians.append(jacobian)
            direct.append(partial)
        record_step(time, state, np.array(jacobians), np.array(direct), exact, local, compressed)
    logits, (features, hidden) = model._head(state, action)
    loss, dl = independent_loss(logits, allowed, weights)
    hidden_gradient = (dl @ model.params["Wy"].T) * (1 - hidden**2)
    teacher = (hidden_gradient @ model.params["Wh"].T)[:, :width]
    heads = {
        "Wy": hidden.T @ dl,
        "by": dl.sum(axis=0),
        "Wh": features.T @ hidden_gradient,
        "bh": hidden_gradient.sum(axis=0),
    }
    values = {
        "exact": np.einsum("bh,bhp->p", teacher, exact),
        "local": np.einsum("bh,bhp->p", teacher, local),
    }
    if compressed is not None:
        values["compressed"] = (teacher[:, owner] * compressed).sum(axis=0)
    gradients = {}
    for arm, vector in values.items():
        gradient = {key: value.copy() for key, value in heads.items()}
        for key, part in offsets.items():
            gradient[key] = vector[part].reshape(model.params[key].shape)
        gradients[arm] = gradient
    return {"loss": loss, "logits": logits, "teacher": teacher,
            "coordinates": coordinates, "terminal_exact": exact,
            "terminal_local": local, "gradients": gradients}
