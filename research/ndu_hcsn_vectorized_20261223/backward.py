"""Batched first-order discrete VJP of the unchanged fixed phase forward.

Consume saved forward coefficients; never evaluate channels in pullback.
U0 diagnostics match the ambient scalar API, but only 24 body coordinates
are trainable. No optimizer or second-order derivative is implemented.
"""
from dataclasses import dataclass
import sys
from types import MappingProxyType
import numpy as np

from bridge import SCALE, SUBSTEPS, TRAINABLE_BODY, WEIGHT_SHAPES, frozen, joint_terminal


def checked(value, shape, name):
    result = frozen(value)
    if result.shape != tuple(shape):
        raise ValueError(name + " shape differs")
    return result


def immutable_array(value, shape, name):
    if (not isinstance(value, np.ndarray) or value.dtype != np.dtype(np.float64)
            or value.shape != tuple(shape) or value.flags.writeable
            or not np.isfinite(value).all()):
        raise ValueError(name + " is not a finite immutable binary64 snapshot")
    owner = value
    while isinstance(owner, np.ndarray):
        owner = owner.base
    if not isinstance(owner, bytes):
        raise ValueError(name + " must have immutable byte-backed storage")


@dataclass(frozen=True)
class ArrayAdjoint:
    parameters: object
    parameters_per_sample: object
    inputs: np.ndarray
    initial: np.ndarray
    work: object


class BatchedPhaseVJP:
    def __init__(self, forward):
        # Resolve classes through their loaded owning module, including the
        # pinned loader's explicit name, without importing a second dataclass.
        module = sys.modules.get(type(forward).__module__)
        if module is None or getattr(module, "VectorizedPhaseBridge", None) is not type(forward):
            raise ValueError("The qualified VectorizedPhaseBridge instance is required")
        self.forward, self.network = forward, forward.network
        self.trace_type, self.batch_type = module.ArrayTrace, module.ArrayBatch
        self.signature = forward.signature
        if (self.signature != self.network.signature() or self.network.widths != (4, 4)
                or self.network.input_dim != 1 or self.network.substeps != SUBSTEPS):
            raise ValueError("The fixed two-layer profile is required")
        self.cell = forward.channels.cell
        self.h = self.network.dt / self.network.substeps

    def _trace(self, trace):
        if (self.forward.network is not self.network
                or self.forward.scalar.network is not self.network
                or self.forward.channels.cell is not self.cell
                or self.cell is not self.network.cells[0][0]
                or self.forward.signature != self.signature
                or self.network.signature() != self.signature):
            raise ValueError("Physical configuration changed after VJP binding")
        if type(trace) is not self.trace_type or trace.signature != self.signature:
            raise ValueError("Trace configuration or type differs")
        if trace.inputs.ndim != 3 or trace.inputs.shape[-1] != 1:
            raise ValueError("Trace input shape differs")
        length, n, _ = trace.inputs.shape
        if n < 1 or not 0 <= length <= 64:
            raise ValueError("Trace time/batch range differs")
        shapes = {
            "inputs": (length, n, 1), "states": (length + 1, n, 2, 4, 2),
            "layer_margins": (length, n, 2, 4), "layer_channels": (length, n, 2, 4, 2),
            "channel_slopes": (length, n, 2, 4, 2), "drives": (length, n, 2, 4),
            "stage_states": (length, 2, SUBSTEPS, 4, n, 4, 2),
            "stage_rhs": (length, 2, SUBSTEPS, 4, n, 4, 2),
            "stage_x_slopes": (length, 2, SUBSTEPS, 4, n, 4),
        }
        for name, shape in shapes.items():
            immutable_array(getattr(trace, name), shape, "trace " + name)
        if len(trace.messages) != 2:
            raise ValueError("Both held-message arrays are required")
        for layer, width in enumerate((1, 4)):
            immutable_array(trace.messages[layer], (length, n, width), "held message")
        self.forward.scalar.check_body(trace.parameters)
        for name, shape in self.network.parameter_shapes().items():
            immutable_array(trace.parameters[name], shape, "trace body " + name)
        return length, n

    def _field_pullback(self, slope, cotangent):
        result = np.empty_like(cotangent)
        gx, gv = cotangent[..., 0], cotangent[..., 1]
        result[..., 0] = slope * gx + self.cell.epsilon * gv
        result[..., 1] = -gx - self.cell.epsilon * self.cell.gamma * gv
        return result

    def _step_pullback(self, slopes, cotangent):
        h = self.h
        carry = np.array(cotangent, copy=True)
        drive_bar = np.zeros(carry.shape[:-1], np.float64)
        for substep in reversed(range(SUBSTEPS)):
            old_bar = carry.copy()
            stage_bars = np.array([h / 6 * carry, h / 3 * carry, h / 3 * carry, h / 6 * carry])
            for stage in (3, 2, 1, 0):
                value_bar = stage_bars[stage]
                drive_bar += value_bar[..., 0]
                stage_bar = self._field_pullback(slopes[substep, stage], value_bar)
                old_bar += stage_bar
                if stage:
                    stage_bars[stage - 1] += (h if stage == 3 else h / 2) * stage_bar
            carry = old_bar
        return carry, drive_bar

    def pullback(self, trace, *, terminal=None, margin=None, channels=None):
        """All-layer terminal and original scalar-compatible top-output seeds.

        Initial/input derivatives remain per sample. Shared-body derivatives
        are summed. No averaging is implicit; loss scaling belongs in seeds.
        """
        length, n = self._trace(trace)
        margin = checked(np.zeros((length, n, 4)) if margin is None else margin,
                         (length, n, 4), "margin cotangent")
        channels = checked(np.zeros((length, n, 4, 2)) if channels is None else channels,
                           (length, n, 4, 2), "channel cotangent")
        terminal = checked(np.zeros((n, 2, 4, 2)) if terminal is None else terminal,
                           (n, 2, 4, 2), "terminal cotangent")
        state_bars = np.array(terminal, copy=True)
        per_sample = {name: np.zeros((n,) + value.shape, np.float64)
                      for name, value in trace.parameters.items()}
        input_bar = np.zeros_like(trace.inputs)
        for t in reversed(range(length)):
            state_bars[:, -1, :, 0] += margin[t] + np.sum(
                channels[t] * trace.channel_slopes[t, :, -1], axis=-1)
            for layer in (1, 0):
                old_bar, drive_bar = self._step_pullback(
                    trace.stage_x_slopes[t, layer], state_bars[:, layer])
                per_sample[f"U_{layer}"] += drive_bar[..., None] * trace.messages[layer][t, :, None, :]
                per_sample[f"bias_{layer}"] += drive_bar
                message_bar = drive_bar @ trace.parameters[f"U_{layer}"]
                if layer:
                    state_bars[:, layer - 1, :, 0] += message_bar
                else:
                    input_bar[t] += message_bar
                state_bars[:, layer] = old_bar
        parameters = {name: frozen(value.sum(axis=0)) for name, value in per_sample.items()}
        per_sample = {name: frozen(value) for name, value in per_sample.items()}
        work = dict(cell_jacobian_transposes=4 * length * n * 8 * SUBSTEPS,
                    new_scalar_channel_evaluations=0, affine_pullbacks=length * n * 2,
                    array_field_pullbacks=length * 2 * SUBSTEPS * 4,
                    array_affine_pullbacks=length * 2, active_body_coordinates=24,
                    ambient_parameter_coordinates=28, batch_size=n)
        return ArrayAdjoint(MappingProxyType(parameters), MappingProxyType(per_sample),
                            frozen(input_bar), frozen(state_bars), MappingProxyType(work))

    def backward_logits(self, batch, text_logits_bar, image_logits_bar):
        """Full encoder/body/head chain from supplied readout-logit cotangents."""
        if type(batch) is not self.batch_type or batch.body is not batch.trace.parameters:
            raise ValueError("The actual frozen ArrayBatch is required")
        n = len(batch.x)
        for name, shape in (("x", (n, 128)), ("first", (n, 32)), ("hidden", (n, 16)),
                            ("latent", (n, 16)), ("probabilities", (n, 10)), ("image", (n, 64))):
            immutable_array(getattr(batch, name), shape, "batch " + name)
        if set(batch.weights) != set(WEIGHT_SHAPES):
            raise ValueError("All eight saved encoder/head blocks are required")
        for name, shape in WEIGHT_SHAPES.items():
            immutable_array(batch.weights[name], shape, "saved weight " + name)
        gl = checked(text_logits_bar, (n, 10), "text logit cotangent")
        gi = checked(image_logits_bar, (n, 64), "image logit cotangent")
        weight_grad = {"text_head.weight": gl.T @ batch.latent,
                       "text_head.bias": gl.sum(axis=0),
                       "image_head.weight": gi.T @ batch.latent,
                       "image_head.bias": gi.sum(axis=0)}
        latent_bar = gl @ batch.weights["text_head.weight"] + gi @ batch.weights["image_head.weight"]
        adjoint = self.pullback(batch.trace, terminal=(latent_bar / SCALE).reshape(n, 2, 4, 2))
        hidden_bar = SCALE * adjoint.initial.reshape(n, 16)
        second_bar = hidden_bar * (1 - batch.hidden**2)
        weight_grad["encoder.2.weight"] = second_bar.T @ batch.first
        weight_grad["encoder.2.bias"] = second_bar.sum(axis=0)
        first_bar = (second_bar @ batch.weights["encoder.2.weight"]) * (1 - batch.first**2)
        weight_grad["encoder.0.weight"] = first_bar.T @ batch.x
        weight_grad["encoder.0.bias"] = first_bar.sum(axis=0)
        input_bar = first_bar @ batch.weights["encoder.0.weight"]
        if np.any(adjoint.parameters["U_0"] != 0):
            raise AssertionError("Zero external input acquired an inactive U0 derivative")
        body_grad = {name: adjoint.parameters[name] for name in TRAINABLE_BODY}
        metrics = dict(forward_work=dict(batch.work), adjoint_work=dict(adjoint.work),
                       encoder_initial_cotangent_l2=float(np.linalg.norm(hidden_bar)),
                       trainable_encoder_head_parameters=5914, trainable_body_parameters=24)
        return ({name: frozen(value) for name, value in weight_grad.items()}, body_grad,
                frozen(input_bar), metrics)

    def loss_and_grad(self, weights, body, x, target, label, steps=4):
        batch = self.forward.forward(weights, body, x, steps)
        loss, gl, gi, metrics = joint_terminal(batch.probabilities, batch.image, target, label)
        weight_grad, body_grad, input_bar, derivative_metrics = self.backward_logits(batch, gl, gi)
        metrics.update(derivative_metrics)
        return loss, weight_grad, body_grad, input_bar, metrics
