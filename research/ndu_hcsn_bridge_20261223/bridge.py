"""Encoder-initialized fixed-H dynamics with genuine token/image readouts.

All arithmetic is binary64. The phase reference remains unchanged. Only the
24 affine drive/coupling parameters are trainable dynamics here; the physical
fields, boundaries and risk weights are fixed. No reset or age law is implied.
"""
from dataclasses import dataclass
from types import MappingProxyType
import numpy as np

CENTER = -0.2
SCALE = 0.1
DT = 0.1
SUBSTEPS = 2
RISK_WEIGHT = 6.2594850859985565
TRAINABLE_BODY = ("bias_0", "U_1", "bias_1")
WEIGHT_SHAPES = {
    "encoder.0.weight": (32, 128), "encoder.0.bias": (32,),
    "encoder.2.weight": (16, 32), "encoder.2.bias": (16,),
    "text_head.weight": (10, 16), "text_head.bias": (10,),
    "image_head.weight": (64, 16), "image_head.bias": (64,),
}


def frozen(value):
    a = np.asarray(value, np.float64, order="C")
    if not np.isfinite(a).all():
        raise ValueError("Finite binary64 arrays are required")
    return np.frombuffer(a.tobytes(), np.float64).reshape(a.shape)


def select_weights(source):
    result = {name: frozen(source[name]) for name in WEIGHT_SHAPES}
    if any(result[name].shape != shape for name, shape in WEIGHT_SHAPES.items()):
        raise ValueError("Encoder/readout shapes differ from the original generator")
    return MappingProxyType(result)


def softmax(logits):
    values = np.exp(logits - np.max(logits, axis=-1, keepdims=True))
    return values / values.sum(axis=-1, keepdims=True)


def sigmoid(logits):
    values = np.exp(-np.abs(logits))
    return np.where(logits >= 0, 1.0 / (1.0 + values), values / (1.0 + values))


def encode(weights, x):
    first = np.tanh(x @ weights["encoder.0.weight"].T + weights["encoder.0.bias"])
    hidden = np.tanh(first @ weights["encoder.2.weight"].T + weights["encoder.2.bias"])
    return first, hidden


def initial_from_hidden(hidden):
    h = np.asarray(hidden, np.float64)
    if h.shape != (16,) or not np.isfinite(h).all() or np.max(np.abs(h)) > 1.0:
        raise ValueError("Initial mapping requires a bounded 16-coordinate encoder state")
    state = CENTER + SCALE * h.reshape(2, 4, 2)
    return tuple(frozen(layer) for layer in state)


def latent_from_state(state):
    return (np.concatenate([a.reshape(-1) for a in state]) - CENTER) / SCALE


@dataclass(frozen=True)
class Batch:
    weights: object
    body: object
    x: np.ndarray
    first: np.ndarray
    hidden: np.ndarray
    latent: np.ndarray
    probabilities: np.ndarray
    image: np.ndarray
    traces: tuple
    steps: int
    work: object


class PhaseBridge:
    def __init__(self, reference):
        self.network = reference.PhaseNetwork(
            widths=(4, 4), input_dim=1, dt=DT, substeps=SUBSTEPS,
            risk_weights=RISK_WEIGHT)

    def initial_body(self, generator_seed):
        rng = np.random.Generator(np.random.PCG64(2026122304 + int(generator_seed)))
        coupling = 0.02 * rng.standard_normal((4, 4))
        cell = self.network.cells[0][0]
        drive = cell.equilibrium_drive(CENTER, RISK_WEIGHT)
        return self.check_body({"U_0": np.zeros((4, 1)), "bias_0": np.full(4, drive),
            "U_1": coupling,
            "bias_1": np.full(4, drive) - coupling @ np.full(4, CENTER - cell.boundary)})

    def check_body(self, body):
        shapes = self.network.parameter_shapes()
        if set(body) != set(shapes):
            raise ValueError("The complete fixed phase body is required")
        result = {name: frozen(body[name]) for name in shapes}
        if any(result[name].shape != shape for name, shape in shapes.items()):
            raise ValueError("Phase affine shape differs")
        if np.any(result["U_0"] != 0):
            raise ValueError("External-input weights are fixed to zero")
        if (np.max(np.abs(result["U_1"])) > 1 or
                any(np.max(np.abs(result[name])) > 4 for name in ("bias_0", "bias_1"))):
            raise ValueError("Research affine parameter box exceeded")
        return MappingProxyType(result)

    def forward(self, weights, body, x, steps=4):
        if isinstance(steps, bool) or not isinstance(steps, (int, np.integer)) or not 0 <= steps <= 64:
            raise ValueError("Integer phase step count must be in [0,64]")
        weights, body = select_weights(weights), self.check_body(body)
        x = frozen(x)
        if x.ndim != 2 or x.shape[1] != 128 or not len(x):
            raise ValueError("Observed inputs must have shape [N,128]")
        first, hidden = encode(weights, x)
        traces, latents = [], []
        work = dict(cell_rhs_evaluations=0, scalar_channel_evaluations=0,
                    rk4_cell_substeps=0, registered_dense_forward_macs=len(x)*(5792+20*steps),
                    phase_forward_calls=0)
        external_inputs = np.zeros((steps, 1))
        for h in hidden:
            trace = self.network.run(external_inputs, body, initial_from_hidden(h))
            traces.append(trace)
            latents.append(latent_from_state(trace.final_state))
            work["phase_forward_calls"] += 1
            for key in ("cell_rhs_evaluations", "scalar_channel_evaluations", "rk4_cell_substeps"):
                work[key] += trace.work[key]
        latent = frozen(latents)
        probabilities = softmax(latent @ weights["text_head.weight"].T + weights["text_head.bias"])
        image = sigmoid(latent @ weights["image_head.weight"].T + weights["image_head.bias"])
        return Batch(weights, body, x, frozen(first), frozen(hidden), latent,
                     frozen(probabilities), frozen(image), tuple(traces), int(steps),
                     MappingProxyType(work))

    def loss_and_grad(self, weights, body, x, target, label, steps=4):
        batch = self.forward(weights, body, x, steps)
        loss, gl, gi, metrics = joint_terminal(batch.probabilities, batch.image, target, label)
        weight_grad = {name: np.zeros(shape) for name, shape in WEIGHT_SHAPES.items()}
        weight_grad["text_head.weight"] = gl.T @ batch.latent
        weight_grad["text_head.bias"] = gl.sum(axis=0)
        weight_grad["image_head.weight"] = gi.T @ batch.latent
        weight_grad["image_head.bias"] = gi.sum(axis=0)
        latent_bar = gl @ batch.weights["text_head.weight"] + gi @ batch.weights["image_head.weight"]
        body_grad = {name: np.zeros_like(batch.body[name]) for name in TRAINABLE_BODY}
        hidden_bar, adjoint_work = [], dict(cell_jacobian_transposes=0, affine_pullbacks=0)
        for trace, bar in zip(batch.traces, latent_bar):
            terminal = tuple((bar/SCALE).reshape(2, 4, 2))
            backward = self.network.pullback(trace, terminal=terminal)
            hidden_bar.append(SCALE*np.concatenate([a.reshape(-1) for a in backward.initial]))
            for name in TRAINABLE_BODY:
                body_grad[name] += backward.parameters[name]
            if np.any(backward.parameters["U_0"] != 0):
                raise AssertionError("Zero external input acquired a nonzero weight derivative")
            for key in adjoint_work:
                adjoint_work[key] += backward.work[key]
        hidden_bar = np.asarray(hidden_bar)
        second_bar = hidden_bar*(1-batch.hidden**2)
        weight_grad["encoder.2.weight"] = second_bar.T @ batch.first
        weight_grad["encoder.2.bias"] = second_bar.sum(axis=0)
        first_bar = (second_bar @ batch.weights["encoder.2.weight"])*(1-batch.first**2)
        weight_grad["encoder.0.weight"] = first_bar.T @ batch.x
        weight_grad["encoder.0.bias"] = first_bar.sum(axis=0)
        input_bar = first_bar @ batch.weights["encoder.0.weight"]
        if not all(np.isfinite(a).all() for a in [*weight_grad.values(), *body_grad.values(), input_bar]):
            raise ArithmeticError("Nonfinite joint terminal derivative")
        metrics.update(forward_work=dict(batch.work), adjoint_work=adjoint_work,
                       encoder_initial_cotangent_l2=float(np.linalg.norm(hidden_bar)),
                       trainable_encoder_head_parameters=5914, trainable_body_parameters=24)
        return loss, weight_grad, body_grad, input_bar, metrics


def joint_terminal(probabilities, image, target, label):
    """Negative expected original joint G; only this scoring function sees targets.

    Returned cotangents are with respect to text/image logits. Costs are fixed
    within each fixed-step training arm and have no parameter gradient here.
    Registered dense MACs do not price RK4 or full system cost.
    """
    target, label = np.asarray(target, np.float64), np.asarray(label)
    n = len(image)
    if (target.shape != image.shape or probabilities.shape != (n, 10)
            or label.shape != (n,) or not np.issubdtype(label.dtype, np.integer)
            or not np.isin(label, np.arange(10)).all() or not np.isfinite(target).all()
            or np.any(target < 0) or np.any(target > 1)):
        raise ValueError("Invalid fixed target/label scoring arrays")
    weights = 1+3*target
    error = image-target
    mse = (weights*error**2).sum(axis=1)/weights.sum(axis=1)
    correct = probabilities[np.arange(n), label]
    quality = correct*(1-mse)
    gl = probabilities.copy()
    gl[np.arange(n), label] -= 1
    gl *= (correct*(1-mse)/n)[:, None]
    gi = (2*correct/(weights.sum(axis=1)*n))[:, None]*weights*error*image*(1-image)
    metrics = dict(expected_accuracy=float(correct.mean()), weighted_pixel_mse=float(mse.mean()),
                   expected_joint_quality=float(quality.mean()), loss=float(-quality.mean()))
    return float(-quality.mean()), gl, gi, metrics
