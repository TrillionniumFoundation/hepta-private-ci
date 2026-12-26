"""Fixed-step sample-and-hold network built from the two-state PhaseCell.

The channels are analytic stationary fields; the time integrator is numerical.
At each macro step layers execute in order. Layer zero holds the external input;
later layers hold the current lower-layer endpoint margin x-b. This is a defined
discrete sample-and-hold system, not a simultaneous multilayer continuous ODE.
Only affine input U and bias are trainable. Physics, b, H and risk weights are fixed.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from types import MappingProxyType
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'fixed_upper_phase_20261222'))
from phase import PhaseCell


def frozen_array(value):
    """An independent byte-backed snapshot whose write flag cannot be enabled."""
    array = np.asarray(value, dtype=np.float64, order='C')
    return np.frombuffer(array.tobytes(), dtype=np.float64).reshape(array.shape)


def checked(value, shape, name):
    array = np.asarray(value, dtype=np.float64)
    if array.shape != tuple(shape) or not np.all(np.isfinite(array)):
        raise ValueError(f'{name} requires finite values of shape {tuple(shape)}')
    return frozen_array(array)


@dataclass(frozen=True)
class LayerStep:
    message: np.ndarray
    drive: np.ndarray
    stage_states: np.ndarray
    stage_rhs: np.ndarray
    stage_x_slopes: np.ndarray


@dataclass(frozen=True)
class Trace:
    signature: str
    inputs: np.ndarray
    parameters: object
    states: tuple
    layer_margins: tuple
    layer_channels: tuple
    channel_slopes: tuple
    steps: tuple
    work: object

    @property
    def margin(self):
        return self.layer_margins[-1]

    @property
    def channels(self):
        return self.layer_channels[-1]

    @property
    def final_state(self):
        return tuple(layer[-1] for layer in self.states)


@dataclass(frozen=True)
class Adjoint:
    parameters: object
    inputs: np.ndarray
    initial: tuple
    work: object


class PhaseNetwork:
    profile = 'hepta.hcsn.fixed-H.phase-network.sample-hold-rk4.v1'

    def __init__(self, *, widths=(3, 3), input_dim=2, dt=.1, substeps=2,
                 cells=None, risk_weights=6.2594850859985565):
        if not widths or any(isinstance(n, bool) or not isinstance(n, (int, np.integer))
                             or n < 1 for n in widths):
            raise ValueError('positive integer layer widths required')
        if isinstance(input_dim, bool) or not isinstance(input_dim, (int, np.integer)) or input_dim < 1:
            raise ValueError('positive integer input dimension required')
        if isinstance(substeps, bool) or not isinstance(substeps, (int, np.integer)) or substeps < 1:
            raise ValueError('positive integer RK4 substeps required')
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError('finite positive macro time step required')
        self.widths = tuple(int(n) for n in widths)
        self.input_dim, self.dt, self.substeps = int(input_dim), float(dt), int(substeps)
        if cells is None:
            cells = tuple(tuple(PhaseCell() for _ in range(n)) for n in self.widths)
        self.cells = tuple(tuple(layer) for layer in cells)
        if tuple(len(layer) for layer in self.cells) != self.widths:
            raise ValueError('cell counts must match layer widths')
        if not all(isinstance(cell, PhaseCell) for layer in self.cells for cell in layer):
            raise ValueError('all cells must be qualified PhaseCell objects')
        if np.isscalar(risk_weights):
            risk_weights = tuple(np.full(n, risk_weights, dtype=float) for n in self.widths)
        if len(risk_weights) != len(self.widths):
            raise ValueError('one risk-weight vector per layer required')
        self.risk_weights = tuple(checked(v, (n,), 'fixed risk weights')
                                  for v, n in zip(risk_weights, self.widths))
        if any(np.any(v < 0) for v in self.risk_weights):
            raise ValueError('nonnegative fixed risk weights required')

    def configuration(self):
        return dict(profile=self.profile, widths=self.widths, input_dim=self.input_dim,
                    dt=self.dt, substeps=self.substeps,
                    cells=[[c.configuration() for c in layer] for layer in self.cells],
                    risk_weights=[a.tolist() for a in self.risk_weights],
                    message='lower layer current macro-step endpoint x-b; b fixed',
                    schedule='ascending layers; each layer drive held across all RK4 substeps')

    def signature(self):
        return json.dumps(self.configuration(), sort_keys=True, separators=(',', ':'), allow_nan=False)

    def parameter_shapes(self):
        shapes = {}
        previous = self.input_dim
        for layer, n in enumerate(self.widths):
            shapes[f'U_{layer}'], shapes[f'bias_{layer}'] = (n, previous), (n,)
            previous = n
        return shapes

    def default_parameters(self):
        return {name: np.zeros(shape) for name, shape in self.parameter_shapes().items()}

    def _rhs(self, layer, state, drive):
        rhs, slopes = np.empty_like(state), np.empty(len(state))
        for j, (cell, weight) in enumerate(zip(self.cells[layer], self.risk_weights[layer])):
            x, v = state[j]
            c, p, c1, p1 = cell.channels(float(x))
            rhs[j] = (drive[j]-cell.damping*x-cell.restoring*c-weight*p-v,
                      cell.epsilon*(x-cell.gamma*v))
            slopes[j] = -cell.damping-cell.restoring*c1-weight*p1
        if not np.all(np.isfinite(rhs)) or not np.all(np.isfinite(slopes)):
            raise ArithmeticError('nonfinite RK4 field or derivative')
        return rhs, slopes

    def _step(self, layer, state, message, drive):
        h, n = self.dt/self.substeps, len(state)
        stages = np.empty((self.substeps, 4, n, 2))
        values = np.empty_like(stages)
        slopes = np.empty((self.substeps, 4, n))
        state = np.array(state, copy=True)
        for substep in range(self.substeps):
            stages[substep, 0] = state
            values[substep, 0], slopes[substep, 0] = self._rhs(layer, state, drive)
            for stage, factor in ((1, .5), (2, .5), (3, 1.)):
                stages[substep, stage] = state + factor*h*values[substep, stage-1]
                values[substep, stage], slopes[substep, stage] = self._rhs(
                    layer, stages[substep, stage], drive)
            k = values[substep]
            state += h/6*(k[0]+2*k[1]+2*k[2]+k[3])
            if not np.all(np.isfinite(state)):
                raise ArithmeticError('nonfinite RK4 endpoint')
        record = LayerStep(frozen_array(message), frozen_array(drive), frozen_array(stages),
                           frozen_array(values), frozen_array(slopes))
        return state, record

    def run(self, inputs, parameters, initial):
        values = np.asarray(inputs, dtype=np.float64)
        if values.ndim != 2 or values.shape[1] != self.input_dim:
            raise ValueError('inputs must have shape (time, input_dim)')
        inputs = checked(values, values.shape, 'inputs')
        shapes = self.parameter_shapes()
        if set(parameters) != set(shapes):
            raise ValueError('parameter names do not match this network')
        parameters = MappingProxyType({k: checked(parameters[k], shape, k)
                                       for k, shape in shapes.items()})
        if len(initial) != len(self.widths):
            raise ValueError('one initial two-state array per layer required')
        initial = tuple(checked(a, (n, 2), 'initial state') for a, n in zip(initial, self.widths))
        length = len(inputs)
        states = [np.empty((length+1, n, 2)) for n in self.widths]
        margins = [np.empty((length, n)) for n in self.widths]
        channels = [np.empty((length, n, 2)) for n in self.widths]
        channel_slopes = [np.empty_like(a) for a in channels]
        for layer, value in enumerate(initial):
            states[layer][0] = value
        steps = []
        for t in range(length):
            row = []
            for layer, n in enumerate(self.widths):
                message = inputs[t] if layer == 0 else margins[layer-1][t]
                drive = parameters[f'U_{layer}'] @ message + parameters[f'bias_{layer}']
                new, record = self._step(layer, states[layer][t], message, drive)
                states[layer][t+1] = new
                for j, cell in enumerate(self.cells[layer]):
                    margins[layer][t, j] = new[j, 0]-cell.boundary
                    fields = cell.channels(float(new[j, 0]))
                    channels[layer][t, j] = fields[:2]
                    channel_slopes[layer][t, j] = fields[2:]
                row.append(record)
            steps.append(tuple(row))
        stage_count = length*sum(self.widths)*self.substeps*4
        work = MappingProxyType(dict(cell_rhs_evaluations=stage_count,
                    scalar_channel_evaluations=stage_count+length*sum(self.widths),
                    rk4_cell_substeps=length*sum(self.widths)*self.substeps,
                    trainable_parameters=sum(np.prod(s).item() for s in shapes.values())))
        return Trace(self.signature(), inputs, parameters, tuple(map(frozen_array, states)),
                     tuple(map(frozen_array, margins)), tuple(map(frozen_array, channels)),
                     tuple(map(frozen_array, channel_slopes)), tuple(steps), work)

    def _field_pullback(self, layer, slope, cotangent):
        result = np.empty_like(cotangent)
        for j, cell in enumerate(self.cells[layer]):
            gx, gv = cotangent[j]
            result[j] = (slope[j]*gx+cell.epsilon*gv,
                         -gx-cell.epsilon*cell.gamma*gv)
        return result

    def _step_pullback(self, layer, record, cotangent):
        """Reverse the exact RK4 expression, including all held-drive uses."""
        h = self.dt/self.substeps
        carry = np.array(cotangent, copy=True)
        drive_bar = np.zeros(self.widths[layer])
        for substep in reversed(range(self.substeps)):
            old_bar = carry.copy()
            stage_bars = np.array([h/6*carry, h/3*carry, h/3*carry, h/6*carry])
            for stage in (3, 2, 1, 0):
                value_bar = stage_bars[stage]
                drive_bar += value_bar[:, 0]
                stage_bar = self._field_pullback(
                    layer, record.stage_x_slopes[substep, stage], value_bar)
                old_bar += stage_bar
                if stage:
                    stage_bars[stage-1] += (h if stage == 3 else h/2)*stage_bar
            carry = old_bar
        return carry, drive_bar

    def pullback(self, trace, *, margin=None, channels=None, terminal=None):
        """Top-output and all-layer terminal seeds; exact discrete VJP.

        terminal is one (width,2) cotangent per layer. Passing a later chunk's
        initial cotangents here reconnects the full temporal derivative.
        """
        if not isinstance(trace, Trace) or trace.signature != self.signature():
            raise ValueError('trace belongs to a different network configuration')
        length = len(trace.inputs)
        top = self.widths[-1]
        margin = checked(np.zeros((length, top)) if margin is None else margin,
                         (length, top), 'top margin cotangent')
        channels = checked(np.zeros((length, top, 2)) if channels is None else channels,
                           (length, top, 2), 'top channel cotangent')
        if terminal is None:
            terminal = tuple(np.zeros((n, 2)) for n in self.widths)
        if len(terminal) != len(self.widths):
            raise ValueError('one terminal cotangent per layer required')
        state_bars = [np.array(checked(a, (n, 2), 'terminal cotangent'), copy=True)
                      for a, n in zip(terminal, self.widths)]
        parameter_bars = {name: np.zeros_like(value) for name, value in trace.parameters.items()}
        input_bar = np.zeros_like(trace.inputs)
        for t in reversed(range(length)):
            state_bars[-1][:, 0] += margin[t] + np.sum(
                channels[t]*trace.channel_slopes[-1][t], axis=1)
            for layer in reversed(range(len(self.widths))):
                record = trace.steps[t][layer]
                old_bar, drive_bar = self._step_pullback(layer, record, state_bars[layer])
                parameter_bars[f'U_{layer}'] += np.outer(drive_bar, record.message)
                parameter_bars[f'bias_{layer}'] += drive_bar
                message_bar = trace.parameters[f'U_{layer}'].T @ drive_bar
                if layer:
                    state_bars[layer-1][:, 0] += message_bar
                else:
                    input_bar[t] += message_bar
                state_bars[layer] = old_bar
        if not all(np.all(np.isfinite(a)) for a in
                   [input_bar, *state_bars, *parameter_bars.values()]):
            raise ArithmeticError('nonfinite discrete adjoint')
        work = MappingProxyType(dict(cell_jacobian_transposes=
                    4*length*sum(self.widths)*self.substeps,
                    new_scalar_channel_evaluations=0,
                    affine_pullbacks=length*len(self.widths)))
        return Adjoint(MappingProxyType({k: frozen_array(v) for k, v in parameter_bars.items()}),
                       frozen_array(input_bar), tuple(map(frozen_array, state_bars)), work)
