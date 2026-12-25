"""Shared-clock, old-lower-state direct-target moving-boundary network with saved-step VJPs."""
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import sys
from types import MappingProxyType
import numpy as np
from scipy.linalg import solve_discrete_lyapunov

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(BASE/'fixed_upper_moving_phase_20261222'))
sys.path.insert(0, str(BASE/'fixed_upper_geometry_20261222'))
from direct_target import DirectTargetPhase, checked, frozen
from geometry import MarginRiskGeometry

KEYS = ('U', 'V', 'bias', 'offset')


def sigmoid(value):
    value = np.asarray(value, dtype=float)
    answer = np.empty_like(value)
    positive = value >= 0
    answer[positive] = 1/(1+np.exp(-value[positive]))
    exponential = np.exp(value[~positive])
    answer[~positive] = exponential/(1+exponential)
    return answer


@dataclass(frozen=True)
class Step:
    signature: str
    parameter_signature: str
    parameters: object
    before: tuple
    input: np.ndarray
    old_observations: tuple
    old_message_jacobians: tuple
    messages: tuple
    logits: tuple
    controls: tuple
    target_slopes: tuple
    cell_steps: tuple
    after: tuple
    observations: tuple
    output: np.ndarray


@dataclass(frozen=True)
class Sequence:
    signature: str
    parameter_signature: str
    parameters: object
    initial: tuple
    inputs: np.ndarray
    states: tuple
    observations: tuple
    outputs: np.ndarray
    steps: tuple


@dataclass(frozen=True)
class MovingNetwork:
    sizes: tuple = (2, 2)
    input_size: int = 2
    phase: DirectTargetPhase = field(default_factory=DirectTargetPhase)
    profile = 'hepta.hcsn.fixed-H.moving-network.direct-target-old-state-clock.v1'

    def __post_init__(self):
        sizes = tuple(self.sizes)
        dimensions = (*sizes, self.input_size)
        if not sizes or any(isinstance(n, bool) or not isinstance(n, (int, np.integer))
                            or n < 1 for n in dimensions):
            raise ValueError('positive integer layer and input dimensions required')
        if not isinstance(self.phase, DirectTargetPhase):
            raise ValueError('qualified direct-target phase operator required')
        object.__setattr__(self, 'sizes', tuple(int(n) for n in sizes))
        object.__setattr__(self, 'input_size', int(self.input_size))
        geometry = MarginRiskGeometry(self.phase.model, cost_lower=self.phase.cost_box[0],
                                      cost_upper=self.phase.cost_box[1])
        if (geometry.lower, geometry.upper) != self.phase.boundary_box:
            raise ValueError('message geometry and dynamics boundary boxes differ')
        object.__setattr__(self, '_geometry', geometry)
        p = self.phase
        h = p.dt/p.substeps
        a = np.array([[-p.damping, -1.], [p.epsilon, -p.epsilon*p.gamma]])
        eye, ha = np.eye(2), h*a
        g = eye+ha+ha@ha/2+ha@ha@ha/6+ha@ha@ha@ha/24
        radius = float(np.max(np.abs(np.linalg.eigvals(g))))
        if not np.isfinite(radius) or radius >= 1-1e-12:
            raise ValueError('linear RK4 part must resolve strictly inside the Schur region')
        if p.damping == p.epsilon*p.gamma:
            weight = np.diag([p.epsilon, 1.])
        else:
            weight = solve_discrete_lyapunov(g.T, eye)
            weight = (weight+weight.T)/2
        cholesky = np.linalg.cholesky(weight)
        transform = cholesky.T
        q = float(np.linalg.norm(transform@g@np.linalg.inv(transform), ord=2))
        if not np.isfinite(q) or q >= 1-1e-12:
            raise ValueError('resolved positive Lyapunov norm with q < 1 required')
        q1 = h/6*(eye+h*a+h*h/2*(a@a)+h**3/4*(a@a@a))
        q2 = h/6*(2*eye+h*a+h*h/2*(a@a))
        q3, q4 = h/6*(2*eye+h*a), h/6*eye
        forcing_gain = float(sum(np.sqrt(matrix[:, 0]@weight@matrix[:, 0])
                                 for matrix in (q1, q2, q3, q4)))
        object.__setattr__(self, '_linear', MappingProxyType(dict(
            h=h, matrix=frozen(g), weight=frozen(weight), q=q,
            spectral_radius=radius, forcing_gain=forcing_gain)))

    @property
    def message_sizes(self):
        return (self.input_size, *(2*n for n in self.sizes[:-1]))

    def configuration(self):
        return dict(profile=self.profile, sizes=self.sizes, input_size=self.input_size,
            phase=self.phase.configuration(), geometry=self._geometry.configuration(),
            clock='all controls read the macro-step start state; then all cells advance',
            state_order=['x', 'v', 'actual_boundary'], message_order=['margin', 'Risk'],
            observation_order=['Call', 'Risk', 'margin', 'actual_boundary'],
            trainable=list(KEYS), target_transform='b_lo+(b_hi-b_lo)*stable_sigmoid(V@message+offset)',
            cost_semantics='K_H(target_boundary) is analytic metadata; boundary sigmoid differs from cost sigmoid',
            linear_step=dict(h=self._linear['h'], matrix=self._linear['matrix'].tolist(),
                weight=self._linear['weight'].tolist(), q=self._linear['q'],
                spectral_radius=self._linear['spectral_radius'],
                forcing_gain=self._linear['forcing_gain']),
            numerical_scope='real discrete-map derivative, evaluated in binary64; no universal floating-point proof')

    def signature(self):
        return json.dumps(self.configuration(), sort_keys=True, separators=(',', ':'), allow_nan=False)

    def parameters(self, value):
        if set(value) != set(KEYS) or any(len(value[key]) != len(self.sizes) for key in KEYS):
            raise ValueError('one U,V,bias,offset array per layer required')
        result = {}
        for key in KEYS:
            result[key] = tuple(checked(value[key][layer],
                (n, self.message_sizes[layer]) if key in ('U', 'V') else (n,),
                f'{key}[{layer}]') for layer, n in enumerate(self.sizes))
        return MappingProxyType(result)

    def parameter_signature(self, parameters):
        digest = hashlib.sha256(self.signature().encode())
        for key in KEYS:
            for value in parameters[key]:
                digest.update(key.encode())
                digest.update(json.dumps(value.shape).encode())
                digest.update(value.tobytes())
        return digest.hexdigest()

    def state(self, value):
        if len(value) != len(self.sizes):
            raise ValueError('one state array per layer required')
        result = []
        for layer, n in enumerate(self.sizes):
            states = checked(value[layer], (n, 3), f'state[{layer}]')
            for state in states:
                self.phase.state(state)
            result.append(states)
        return tuple(result)

    def state_seeds(self, value):
        if value is None:
            return tuple(frozen(np.zeros((n, 3))) for n in self.sizes)
        if len(value) != len(self.sizes):
            raise ValueError('one terminal cotangent array per layer required')
        return tuple(checked(value[layer], (n, 3), f'terminal seed[{layer}]')
                     for layer, n in enumerate(self.sizes))

    def step(self, before, inputs, parameters):
        before, parameters = self.state(before), self.parameters(parameters)
        inputs = checked(inputs, (self.input_size,), 'held external input')
        old = tuple(tuple(self.phase.observation(state) for state in layer) for layer in before)
        old_values = tuple(frozen([point.value for point in layer]) for layer in old)
        message_jacobians = tuple(frozen([point.jacobian[[2, 1]] for point in layer]) for layer in old)
        messages = (inputs, *(frozen(value[:, [2, 1]].ravel()) for value in old_values[:-1]))
        lo, hi = self.phase.boundary_box
        logits, controls, slopes = [], [], []
        # This complete control pass precedes every cell update.
        for layer, message in enumerate(messages):
            drive = parameters['U'][layer]@message+parameters['bias'][layer]
            logit = parameters['V'][layer]@message+parameters['offset'][layer]
            if not np.all(np.isfinite(np.r_[drive, logit])):
                raise ArithmeticError('nonfinite affine drive or target-boundary logit')
            probability = sigmoid(logit)
            logits.append(frozen(logit))
            controls.append(frozen(np.column_stack((drive, lo+(hi-lo)*probability))))
            slopes.append(frozen((hi-lo)*probability*(1-probability)))
        cells = tuple(tuple(self.phase.step(before[layer][cell], controls[layer][cell])
                            for cell in range(n)) for layer, n in enumerate(self.sizes))
        after = tuple(frozen([cell.after for cell in layer]) for layer in cells)
        observations = tuple(frozen([cell.observation.value for cell in layer]) for layer in cells)
        return Step(self.signature(), self.parameter_signature(parameters), parameters, before, inputs,
            old_values, message_jacobians, messages, tuple(logits), tuple(controls), tuple(slopes),
            cells, after, observations, frozen(observations[-1][:, [2, 1]]))

    def pullback(self, step, *, terminal=None, output=None):
        if not isinstance(step, Step) or step.signature != self.signature():
            raise ValueError('step belongs to a different network configuration')
        if step.parameter_signature != self.parameter_signature(step.parameters):
            raise ValueError('saved parameter identity differs')
        after_bar = self.state_seeds(terminal)
        output = checked(np.zeros_like(step.output) if output is None else output,
                         step.output.shape, 'top margin/Risk seed')
        before_bar = [np.zeros((n, 3)) for n in self.sizes]
        gradients = {key: [np.zeros_like(value) for value in step.parameters[key]] for key in KEYS}
        input_bar = np.zeros(self.input_size)
        for layer in reversed(range(len(self.sizes))):
            control_bar = np.empty((self.sizes[layer], 2))
            for cell, cell_step in enumerate(step.cell_steps[layer]):
                seed = np.zeros(4)
                if layer == len(self.sizes)-1:
                    seed[[2, 1]] = output[cell]
                bar = self.phase.pullback(cell_step, terminal=after_bar[layer][cell], output=seed)
                before_bar[layer][cell] += bar['state']
                control_bar[cell] = bar['control']
            drive_bar = control_bar[:, 0]
            logit_bar = control_bar[:, 1]*step.target_slopes[layer]
            message = step.messages[layer]
            gradients['U'][layer] += np.outer(drive_bar, message)
            gradients['V'][layer] += np.outer(logit_bar, message)
            gradients['bias'][layer] += drive_bar
            gradients['offset'][layer] += logit_bar
            message_bar = (step.parameters['U'][layer].T@drive_bar+
                           step.parameters['V'][layer].T@logit_bar)
            if layer == 0:
                input_bar += message_bar
            else:
                # Never add this to after_bar: the message came from the OLD lower state.
                before_bar[layer-1] += np.einsum('nij,ni->nj',
                    step.old_message_jacobians[layer-1], message_bar.reshape(self.sizes[layer-1], 2))
        return MappingProxyType(dict(before=self.state_seeds(before_bar),
            input=checked(input_bar, (self.input_size,), 'input cotangent'),
            parameters=self.parameters(gradients)))

    def run(self, initial, inputs, parameters):
        initial, parameters = self.state(initial), self.parameters(parameters)
        inputs = np.asarray(inputs, dtype=float)
        if inputs.ndim != 2 or inputs.shape[1] != self.input_size:
            raise ValueError('input sequence requires shape (time,input_size)')
        inputs = checked(inputs, inputs.shape, 'input sequence')
        current, steps = initial, []
        for value in inputs:
            item = self.step(current, value, parameters)
            steps.append(item)
            current = item.after
        states = tuple(frozen([initial[layer], *(step.after[layer] for step in steps)])
                       for layer in range(len(self.sizes)))
        initial_observations = (steps[0].old_observations if steps else
            tuple(frozen([self.phase.observation(state).value for state in layer]) for layer in initial))
        observations = tuple(frozen([initial_observations[layer],
            *(step.observations[layer] for step in steps)]) for layer in range(len(self.sizes)))
        outputs = frozen(np.asarray([step.output for step in steps]).reshape(-1, self.sizes[-1], 2))
        return Sequence(self.signature(), self.parameter_signature(parameters), parameters,
                        initial, inputs, states, observations, outputs, tuple(steps))

    def vjp(self, sequence, *, outputs=None, terminal=None):
        if not isinstance(sequence, Sequence) or sequence.signature != self.signature():
            raise ValueError('sequence belongs to a different network configuration')
        if sequence.parameter_signature != self.parameter_signature(sequence.parameters):
            raise ValueError('sequence parameter identity differs')
        outputs = checked(np.zeros_like(sequence.outputs) if outputs is None else outputs,
                          sequence.outputs.shape, 'sequence top output seeds')
        carry = self.state_seeds(terminal)
        inputs_bar = np.zeros_like(sequence.inputs)
        gradients = {key: [np.zeros_like(value) for value in sequence.parameters[key]] for key in KEYS}
        for index in reversed(range(len(sequence.steps))):
            step = sequence.steps[index]
            if step.parameter_signature != sequence.parameter_signature:
                raise ValueError('sequence contains a differently parameterized step')
            result = self.pullback(step, terminal=carry, output=outputs[index])
            carry, inputs_bar[index] = result['before'], result['input']
            for key in KEYS:
                for layer in range(len(self.sizes)):
                    gradients[key][layer] += result['parameters'][key][layer]
        return MappingProxyType(dict(initial=carry, inputs=frozen(inputs_bar),
                                     parameters=self.parameters(gradients)))

    def boundedness(self, initial, input_absolute_bound, parameters):
        """Numerical certificate for the conditional real-arithmetic cascade bound."""
        initial, parameters = self.state(initial), self.parameters(parameters)
        bound = checked(input_absolute_bound, (self.input_size,), 'external absolute bound')
        if np.any(bound < 0):
            raise ValueError('nonnegative external coordinate bounds required')
        weight, q, gain = self._linear['weight'], self._linear['q'], self._linear['forcing_gain']
        dual = np.sqrt(np.diag(np.linalg.inv(weight)))
        boundary_abs = max(abs(value) for value in self.phase.boundary_box)
        layers = []
        for layer, values in enumerate(initial):
            drive = np.abs(parameters['U'][layer])@bound+np.abs(parameters['bias'][layer])
            forcing = drive+self.phase.restoring+self.phase.risk_weight
            initial_norm = np.sqrt(np.einsum('ni,ij,nj->n', values[:, :2], weight, values[:, :2]))
            radius = np.maximum(initial_norm, forcing*gain/(1-q))
            position, velocity = dual[0]*radius, dual[1]*radius
            margin = position+boundary_abs
            layers.append(dict(drive_absolute_bound=drive.tolist(), weighted_radius=radius.tolist(),
                x_absolute_bound=position.tolist(), v_absolute_bound=velocity.tolist(),
                margin_absolute_bound=margin.tolist(), risk_absolute_bound=1.))
            bound = np.column_stack((margin, np.ones_like(margin))).ravel()
        if not np.all(np.isfinite(bound)):
            raise ArithmeticError('cascade bound is not resolved in binary64')
        return dict(layers=layers, q=q, scope='fixed finite parameters, bounded inputs, invariant b box and stable linear RK4 part; not gradient or trajectory-difference contraction')
