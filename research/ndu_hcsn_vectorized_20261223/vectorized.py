"""Batched forward of the frozen fixed-H sample-and-hold RK4 bridge.

This module retains complete traces. It supplies no backward or training API.
The parent bridge and three physical reference sources are verified by the
qualification runner before import. Channels use the parent's analytic
formulae, including its small-difference branch and endpoint extensions.
"""
from dataclasses import dataclass
from types import MappingProxyType
import math
import numpy as np

from bridge import (CENTER, DT, RISK_WEIGHT, SCALE, SUBSTEPS, PhaseBridge,
                    encode, frozen, select_weights, sigmoid, softmax)


class ArrayChannels:
    def __init__(self, cell):
        expected = dict(mu=-.5, diffusion=.03125, discount=.5, reward=1.,
                        delay=.1, upper=1.75, reset=.2)
        if (vars(cell.model) != expected or cell.boundary != -.5
                or (cell.restoring, cell.damping, cell.epsilon, cell.gamma) != (1., .1, .1, 1.)
                or cell.scalar._precision_fields):
            raise ValueError("Only the source-bound default physical profile is supported")
        self.cell = cell
        self.f = cell.scalar
        self.term_numerator = -math.expm1(self.f.n*self.f.length)
        self.term_denominator = -math.expm1((self.f.n-self.f.p)*self.f.length)

    def __call__(self, value):
        x = np.asarray(value, np.float64)
        if not np.isfinite(x).all():
            raise ValueError("Finite phase states are required")
        flat, cell, f = x.reshape(-1), self.cell, self.f
        result = np.empty((len(flat), 4), np.float64)
        lower, upper = flat <= cell.boundary, flat >= cell.model.upper
        result[lower] = (0., cell.risk_amplitude, 0., 0.)
        result[upper] = (1., cell.risk_upper, 0., 0.)
        interior = ~(lower | upper)
        if interior.any():
            xi = flat[interior]
            y, distance = xi-cell.boundary, cell.model.upper-xi
            p, n, length = f.p, f.n, f.length
            exp_ny = np.exp(n*y)
            exp_upper = np.exp(n*length-p*distance)
            denominator = p-n*f.z
            hitting = (p*exp_ny-n*exp_upper)/denominator
            scaled_expm1 = exp_upper*-np.expm1(-p*y)
            gap = (-p*np.expm1(n*y)+n*scaled_expm1)/denominator
            hitting_slope = p*n*exp_ny*-np.expm1((n-p)*distance)/denominator
            call, slope = np.empty_like(y), np.empty_like(y)
            small = max(p, -n)*y < .01
            if small.any():
                ys = y[small]
                total, derivative = f.curvature*ys*ys/2, f.curvature*ys
                factorial_call, factorial_slope = 2., 1.
                scale = cell.model.reward/cell.model.discount
                for j in range(2, 11):
                    factorial_call *= j+1
                    factorial_slope *= j
                    powers = f.a*(p*ys)**j+f.b*(n*ys)**j
                    total -= scale*ys*powers/factorial_call
                    derivative -= scale*powers/factorial_slope
                call[small], slope[small] = total, derivative
            regular = ~small
            if regular.any():
                yr, dr = y[regular], distance[regular]
                ap = self.term_numerator*np.exp(-p*dr)/self.term_denominator
                bn = f.b*np.exp(n*yr)
                scale = cell.model.reward/cell.model.discount
                call[regular] = scale*(yr-ap*(-np.expm1(-p*yr))/p-f.b*np.expm1(n*yr)/n)
                slope[regular] = scale*(1-ap-bn)
            result[interior, 0] = call/cell.normalizer
            result[interior, 1] = cell.risk_amplitude*hitting*(2-hitting)
            result[interior, 2] = slope/cell.normalizer
            result[interior, 3] = 2*cell.risk_amplitude*gap*hitting_slope
        if not np.isfinite(result).all():
            raise ArithmeticError("Nonfinite analytic channel")
        return result.reshape(x.shape+(4,))


@dataclass(frozen=True)
class ArrayTrace:
    signature: str
    inputs: np.ndarray
    parameters: object
    states: np.ndarray
    layer_margins: np.ndarray
    layer_channels: np.ndarray
    channel_slopes: np.ndarray
    messages: tuple
    drives: np.ndarray
    stage_states: np.ndarray
    stage_rhs: np.ndarray
    stage_x_slopes: np.ndarray
    work: object

    @property
    def final_state(self):
        return self.states[-1]


@dataclass(frozen=True)
class ArrayBatch:
    weights: object
    body: object
    x: np.ndarray
    first: np.ndarray
    hidden: np.ndarray
    latent: np.ndarray
    probabilities: np.ndarray
    image: np.ndarray
    trace: ArrayTrace
    steps: int
    work: object


class VectorizedPhaseBridge:
    """Fixed-profile batched forward; a separate API from the scalar trainer."""
    def __init__(self, reference):
        self.scalar = PhaseBridge(reference)
        self.network = self.scalar.network
        first = self.network.cells[0][0]
        if (self.network.widths != (4, 4) or self.network.input_dim != 1
                or self.network.dt != DT or self.network.substeps != SUBSTEPS
                or any(c.configuration() != first.configuration()
                       for layer in self.network.cells for c in layer)
                or any(np.any(w != RISK_WEIGHT) for w in self.network.risk_weights)):
            raise ValueError("The frozen two-layer phase configuration is required")
        self.channels = ArrayChannels(first)
        self.signature = self.network.signature()

    def _rhs(self, state, drive):
        cell = self.channels.cell
        x, v = state[..., 0], state[..., 1]
        fields = self.channels(x)
        rhs = np.empty_like(state)
        rhs[..., 0] = (drive-cell.damping*x-cell.restoring*fields[..., 0]
                       -RISK_WEIGHT*fields[..., 1]-v)
        rhs[..., 1] = cell.epsilon*(x-cell.gamma*v)
        slopes = -cell.damping-cell.restoring*fields[..., 2]-RISK_WEIGHT*fields[..., 3]
        if not np.isfinite(rhs).all() or not np.isfinite(slopes).all():
            raise ArithmeticError("Nonfinite RK4 field or derivative")
        return rhs, slopes

    def run(self, inputs, body, initial):
        """Inputs [time,batch,1], initial [batch,2,4,2]; full frozen trace.

        The input and affine constraints are the parent bridge constraints:
        U0 is zero and the 24 affine body coordinates stay in its box.
        """
        body = self.scalar.check_body(body)
        initial, inputs = frozen(initial), frozen(inputs)
        if initial.ndim != 4 or initial.shape[1:] != (2, 4, 2) or not len(initial):
            raise ValueError("Initial states require shape [N,2,4,2]")
        n = len(initial)
        if inputs.ndim != 3 or inputs.shape[1:] != (n, 1) or len(inputs) > 64:
            raise ValueError("External inputs require shape [time,N,1], time <= 64")
        length = len(inputs)
        states = np.empty((length+1, n, 2, 4, 2))
        margins = np.empty((length, n, 2, 4))
        channels, slopes = np.empty(margins.shape+(2,)), np.empty(margins.shape+(2,))
        drives = np.empty_like(margins)
        messages = (np.empty((length, n, 1)), np.empty((length, n, 4)))
        stage_states = np.empty((length, 2, SUBSTEPS, 4, n, 4, 2))
        stage_rhs = np.empty_like(stage_states)
        stage_slopes = np.empty(stage_states.shape[:-1])
        states[0] = initial
        h, boundary = DT/SUBSTEPS, self.channels.cell.boundary
        for t in range(length):
            for layer in range(2):
                message = inputs[t] if layer == 0 else margins[t, :, layer-1]
                drive = message @ body[f"U_{layer}"].T+body[f"bias_{layer}"]
                messages[layer][t], drives[t, :, layer] = message, drive
                state = np.array(states[t, :, layer], copy=True)
                stages, values, xslopes = (stage_states[t, layer], stage_rhs[t, layer],
                                           stage_slopes[t, layer])
                for substep in range(SUBSTEPS):
                    stages[substep, 0] = state
                    values[substep, 0], xslopes[substep, 0] = self._rhs(state, drive)
                    for stage, factor in ((1, .5), (2, .5), (3, 1.)):
                        stages[substep, stage] = state+factor*h*values[substep, stage-1]
                        values[substep, stage], xslopes[substep, stage] = self._rhs(
                            stages[substep, stage], drive)
                    k = values[substep]
                    state += h/6*(k[0]+2*k[1]+2*k[2]+k[3])
                    if not np.isfinite(state).all():
                        raise ArithmeticError("Nonfinite RK4 endpoint")
                states[t+1, :, layer] = state
                margins[t, :, layer] = state[..., 0]-boundary
                fields = self.channels(state[..., 0])
                channels[t, :, layer], slopes[t, :, layer] = fields[..., :2], fields[..., 2:]
        work = dict(cell_rhs_evaluations=n*length*8*SUBSTEPS*4,
                    scalar_channel_evaluations=n*length*8*(SUBSTEPS*4+1),
                    rk4_cell_substeps=n*length*8*SUBSTEPS,
                    trainable_parameters=28, held_external_weight_coordinates=4,
                    eligible_body_parameter_coordinates=24, array_rhs_calls=length*2*SUBSTEPS*4,
                    array_channel_calls=length*2*(SUBSTEPS*4+1))
        return ArrayTrace(self.signature, inputs, body, frozen(states), frozen(margins),
                          frozen(channels), frozen(slopes), tuple(frozen(x) for x in messages),
                          frozen(drives), frozen(stage_states), frozen(stage_rhs),
                          frozen(stage_slopes), MappingProxyType(work))

    def forward(self, weights, body, x, steps=4):
        if (isinstance(steps, bool) or not isinstance(steps, (int, np.integer))
                or not 0 <= steps <= 64):
            raise ValueError("Integer phase step count must be in [0,64]")
        weights, x = select_weights(weights), frozen(x)
        if x.ndim != 2 or x.shape[1] != 128 or not len(x):
            raise ValueError("Observed inputs must have shape [N,128]")
        first, hidden = encode(weights, x)
        if not np.isfinite(hidden).all() or np.max(np.abs(hidden)) > 1:
            raise ValueError("Initial mapping requires bounded encoder states")
        initial = CENTER+SCALE*hidden.reshape(len(x), 2, 4, 2)
        trace = self.run(np.zeros((int(steps), len(x), 1)), body, initial)
        latent = frozen((trace.final_state.reshape(len(x), 16)-CENTER)/SCALE)
        probabilities = softmax(latent @ weights["text_head.weight"].T+weights["text_head.bias"])
        image = sigmoid(latent @ weights["image_head.weight"].T+weights["image_head.bias"])
        work = {name: trace.work[name] for name in
                ("cell_rhs_evaluations", "scalar_channel_evaluations", "rk4_cell_substeps")}
        # The legacy counter retains per-sample reference-equivalent units.
        # batch_calls records actual calls to this array implementation.
        work.update(registered_dense_forward_macs=len(x)*(5792+20*int(steps)),
                    phase_forward_calls=len(x), logical_phase_trajectories=len(x),
                    batch_calls=1,
                    array_rhs_calls=trace.work["array_rhs_calls"],
                    array_channel_calls=trace.work["array_channel_calls"])
        return ArrayBatch(weights, trace.parameters, x, frozen(first), frozen(hidden), latent,
                          frozen(probabilities), frozen(image), trace, int(steps),
                          MappingProxyType(work))
