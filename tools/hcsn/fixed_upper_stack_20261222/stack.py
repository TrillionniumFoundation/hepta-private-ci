"""Causal depth composition through actual, moving free boundaries.

Each layer consumes the same-clock output of the layer below it. Its own
population state persists across time. No science source from the sealed
five-seed pilot is modified by this separate composition operator.
"""
from dataclasses import dataclass
from pathlib import Path
import sys
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'fixed_upper_closed_loop_20261222'))
from closed_loop import ClosedLoop, Sequence, State, frozen


@dataclass(frozen=True)
class StackTrace:
    operator: tuple
    layers: tuple
    messages: tuple
    features: np.ndarray
    events: np.ndarray


class BoundaryStack:
    """Differentiable depth/time graph, with a boundary-only default message.

    Boundary messages are (b-b_lo)/(b_hi-b_lo), where b is the actual post-step
    boundary, not its instantaneous target. Optional dual messages append the
    actual population Call/Risk observations, in cell-major order.
    """
    profile = 'hepta.hcsn.fixed-H.boundary-stack.research.v1'

    def __init__(self, *, depth=2, input_size=2, message='boundary',
                 bins=16, delay_bins=4, relaxation=5.0):
        if not isinstance(depth, int) or isinstance(depth, bool) or depth < 1:
            raise ValueError('depth must be a positive integer')
        if message not in ('boundary', 'dual', 'boundary_dual'):
            raise ValueError('unknown continuous message contract')
        self.message = message
        layers, boxes = [], []
        width = input_size
        for _ in range(depth):
            layer = ClosedLoop(input_size=width, bins=bins, delay_bins=delay_bins,
                               relaxation=relaxation)
            ctl = layer.controller
            low = np.array([ctl.inverse(m, k).boundary for m, k in zip(ctl.models, ctl.upper)])
            high = np.array([ctl.inverse(m, k).boundary for m, k in zip(ctl.models, ctl.lower)])
            boxes.append((frozen(low), frozen(high-low)))
            layers.append(layer)
            width = layer.n*{'boundary': 1, 'dual': 2, 'boundary_dual': 3}[message]
        self.layers, self.boxes = tuple(layers), tuple(boxes)

    def configuration(self):
        return (self.profile, self.message, tuple(layer.configuration() for layer in self.layers),
                tuple((tuple(low), tuple(span)) for low, span in self.boxes))

    def default_parameters(self):
        return tuple(layer.default_parameters() for layer in self.layers)

    def run(self, inputs, parameters=None, *, initial=None):
        params = self.default_parameters() if parameters is None else tuple(parameters)
        starts = (None,)*len(self.layers) if initial is None else tuple(initial)
        if len(params) != len(self.layers) or len(starts) != len(self.layers):
            raise ValueError('one parameter/state group per layer required')
        sequences, messages = [], []
        value = inputs
        for layer, box, p, state in zip(self.layers, self.boxes, params, starts):
            trace = layer.run(value, p, initial=state)
            boundary = np.array([[step.after.boundary for step in row] for row in trace.steps])
            normalized = (boundary-box[0])/box[1]
            dual = trace.features.reshape(len(trace.inputs), 2*layer.n)
            value = frozen(normalized if self.message == 'boundary' else dual if self.message == 'dual'
                           else np.column_stack((normalized, dual)))
            sequences.append(trace)
            messages.append(value)
        return StackTrace(self.configuration(), tuple(sequences), tuple(messages),
                          sequences[-1].features, sequences[-1].events)

    def vjp(self, trace, *, observations=None, events=None, messages=None, terminal=None):
        if trace.operator != self.configuration():
            raise ValueError('trace belongs to a different stack configuration')
        depth = len(self.layers)
        obs = frozen(np.zeros_like(trace.features) if observations is None else observations)
        evt = frozen(np.zeros_like(trace.events) if events is None else events)
        msg = tuple(np.zeros_like(m) for m in trace.messages) if messages is None else tuple(frozen(m) for m in messages)
        ends = (None,)*depth if terminal is None else tuple(terminal)
        if obs.shape != trace.features.shape or evt.shape != trace.events.shape:
            raise ValueError('output cotangent shape mismatch')
        if len(msg) != depth or len(ends) != depth or any(m.shape != saved.shape for m, saved in zip(msg, trace.messages)):
            raise ValueError('one conforming message/terminal cotangent group per layer required')
        parameters, starts, work = [None]*depth, [None]*depth, [None]*depth
        incoming = None
        for index in reversed(range(depth)):
            layer, saved = self.layers[index], trace.layers[index]
            count, n = len(saved.inputs), layer.n
            signal = msg[index]+(0 if incoming is None else incoming)
            observation_bar = obs.copy() if index == depth-1 else np.zeros_like(saved.features)
            event_bar = evt if index == depth-1 else np.zeros_like(saved.events)
            boundary_bar = np.zeros((count, n))
            if self.message != 'dual':
                boundary_bar = signal[:, :n]/self.boxes[index][1]
            if self.message != 'boundary':
                dual = signal if self.message == 'dual' else signal[:, n:]
                observation_bar += dual.reshape(count, n, 2)
            bars = ends[index]
            if bars is None:
                bars = tuple(State(0., np.zeros(c.bins), np.zeros(c.ages)) for c in layer.cells)
            gradient = {key: np.zeros_like(value) for key, value in saved.parameters.items()}
            incoming = np.zeros_like(saved.inputs)
            diagnostics = []
            for time in reversed(range(count)):
                terminal_bar = tuple(State(b.boundary+boundary_bar[time, i], b.active, b.refractory)
                                     for i, b in enumerate(bars))
                initial = saved.initial if time == 0 else tuple(s.after for s in saved.steps[time-1])
                one = Sequence(saved.operator, saved.inputs[time:time+1], saved.parameters, initial,
                    (saved.equilibria[time],), (saved.steps[time],), (saved.observations[time],),
                    saved.features[time:time+1], saved.events[time:time+1], {})
                pull = layer.vjp(one, observations=observation_bar[time:time+1],
                                 events=event_bar[time:time+1], terminal=terminal_bar)
                for key in gradient:
                    gradient[key] += pull['parameters'][key]
                incoming[time] = pull['inputs'][0]
                bars = pull['initial']
                diagnostics.append(pull['work'])
            parameters[index], starts[index] = gradient, bars
            work[index] = {key: (max(row[key] for row in diagnostics) if key.startswith('maximum_')
                                 else sum(row[key] for row in diagnostics)) for key in diagnostics[0]}
        return dict(parameters=tuple(parameters), inputs=incoming, initial=tuple(starts), work=tuple(work))
