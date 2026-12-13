"""Strict boundary communication with reset-consistent dual value observations.

At step k a cell observes its current complete law using value fields priced
at its stored previous control. Controllers then choose u_k, advance the law,
and store u_k. This explicit schedule has no hidden price/control fixed point.
This derivative of the pinned prior module adds a 4+4 classifier and frozen-pricing ablation.
The implicit simultaneous-control operator is separately qualified in this study.
"""

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np


SOURCE = Path(__file__).resolve().parent / 'upstream' / 'varpro_pilot' / 'source'
PINS = {'model.py': 'b647e64307c545197bc5ce32c0d48fce6e2df900aacb5b7f23e296a1a3b0c353',
        'geometry.npz': 'ef269b1af65d381b9471a59d25712c07478d3bc70ab553ef46c34c8fbe0af1a7'}
for name, expected in PINS.items():
    if hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() != expected:
        raise RuntimeError('Pinned law source changed: '+name)
SPEC = importlib.util.spec_from_file_location('dual_value_law_source', SOURCE/'model.py')
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)
LOWER, CELLS, CLASSES = 4, 8, 10
EDGES = tuple((i, i) for i in range(CELLS)) + tuple((i, j) for i in range(LOWER, CELLS) for j in range(LOWER))
SHAPES = {'input': (LOWER, 5), 'bias': (CELLS,), 'direct': (CELLS, 2), 'boundary': (CELLS, 2),
          'level': (len(EDGES),), 'boundary_bias': (CELLS,), 'decay_raw': (CELLS,),
          'initial_boundary': (CELLS,), 'initial_control': (CELLS,), 'readout': (2*LOWER, CLASSES), 'offset': (CLASSES,),
          'center': (2*LOWER,), 'scale': (2*LOWER,)}
TRAINABLE = tuple(k for k in SHAPES if k not in ('center', 'scale'))


def initialize(seed):
    rng = np.random.default_rng(seed)
    p = {key: np.zeros(shape, dtype=np.float64) for key, shape in SHAPES.items()}
    p['input'][:] = rng.normal(0, 4, SHAPES['input'])
    p['bias'][:] = np.linspace(-15, 15, CELLS)
    p['direct'][:] = rng.normal(0, .15, SHAPES['direct'])
    p['boundary'][:] = rng.normal(0, .15, SHAPES['boundary'])
    p['level'][:] = rng.normal(0, .2, len(EDGES))
    p['boundary_bias'][:] = np.linspace(-.5, .5, CELLS)
    p['initial_boundary'][:] = rng.normal(0, .3, CELLS)
    p['initial_control'][:] = np.linspace(-15, 15, CELLS)
    p['readout'][:] = rng.normal(0, .05, SHAPES['readout'])
    p['scale'][:] = 1.
    return p


def validate(p):
    if set(p) != set(SHAPES):
        raise ValueError('Unexpected or missing compact parameter keys')
    for name, shape in SHAPES.items():
        if not isinstance(p[name], np.ndarray) or p[name].shape != shape or p[name].dtype != np.float64:
            raise ValueError('Expected FP64 compact shape for '+name)
        if not np.isfinite(p[name]).all():
            raise ValueError('Nonfinite parameter '+name)
    if np.any(p['scale'] <= 0):
        raise ValueError('Positive fixed feature scales required')


def links(p):
    matrix = np.zeros((CELLS, CELLS))
    for value, (receiver, sender) in zip(p['level'], EDGES, strict=True):
        matrix[receiver, sender] = value
    return matrix


def backward_generator(up, down, value):
    out = -(up+down)*value
    out[..., :-1] += up[..., :-1]*value[..., 1:]
    out[..., 1:] += down[..., 1:]*value[..., :-1]
    return out


class Network:
    def __init__(self, arm='moving_boundary', dt=.025, discount=.3, pricing='live'):
        if not np.isfinite(discount) or discount <= 0:
            raise ValueError('Positive finite value discount required')
        self.base = BASE.Network(arm, dt, SOURCE/'geometry.npz')
        self.arm, self.dt, self.age = arm, dt, self.base.age
        self.geo, self.discount = self.base.geo, float(discount)
        if pricing not in ('live', 'frozen'):
            raise ValueError('Unknown pricing ablation')
        self.pricing = pricing
        self.z = float(np.exp(-discount*dt))
        self.lam = float(-np.expm1(-discount*dt)/dt)
        if self.lam <= 0 or not np.isfinite(1/self.lam):
            raise ValueError('Discount is not numerically resolvable')
        self._frozen_fields = None

    def value_fields(self, control, derivative=True):
        """Batched exact finite-clock C,J and optional partial derivatives d/du."""
        control = np.asarray(control, dtype=np.float64)
        if not np.isfinite(control).all():
            raise ValueError('Nonfinite pricing control')
        original_shape = control.shape
        if self.pricing == 'frozen':
            if self._frozen_fields is not None:
                fields = np.broadcast_to(self._frozen_fields, original_shape+self._frozen_fields.shape)
                return fields, np.zeros_like(fields) if derivative else None
            control = np.asarray(0., dtype=np.float64)
        up, down, du, dd = self.base.rates(control)
        if (np.any(up[..., :-1] <= 0) or np.any(down <= 0)
                or not all(np.isfinite(v).all() for v in (up, down, du, dd))):
            raise ArithmeticError('Generator leaves the admitted positive-rate domain')

        def resolve(rhs):
            return BASE.solve(up, down, np.broadcast_to(rhs, up.shape), 1/self.lam, transpose=True)/self.lam

        exit_rate = np.zeros_like(up)
        exit_rate[..., 0] = down[..., 0]
        f, g = resolve(exit_rate), resolve(self.geo['reward'][:, 0])
        hit, single = self.z*f, self.dt*self.geo['reward'][:, 0]+self.z*g
        reset, wait = self.geo['reset'], self.z**self.age
        denominator = 1-wait*(hit@reset)
        if np.any(denominator <= 64*np.finfo(float).eps) or not np.isfinite(denominator).all():
            raise ArithmeticError('Unresolved renewal denominator')
        tail = wait*(single@reset)
        event = hit/denominator[..., None]
        call = single+hit*(tail/denominator)[..., None]
        factors = self.z**np.arange(1, self.age+1)

        def complete(value):
            return np.concatenate([value, (value@reset)[..., None]*factors], axis=-1)

        fields = np.stack([complete(call), complete(event)], axis=-1)
        fields_u = None
        if derivative:
            exit_u = np.zeros_like(up)
            exit_u[..., 0] = dd[..., 0]
            f_u = resolve(backward_generator(du, dd, f)+exit_u)
            g_u = resolve(backward_generator(du, dd, g))
            hit_u, single_u = self.z*f_u, self.z*g_u
            cycle_u, tail_u = wait*(hit_u@reset), wait*(single_u@reset)
            event_u = hit_u/denominator[..., None]+hit*(cycle_u/denominator**2)[..., None]
            call_u = (single_u+hit_u*(tail/denominator)[..., None]
                      +hit*(tail_u/denominator+tail*cycle_u/denominator**2)[..., None])
            fields_u = np.stack([complete(call_u), complete(event_u)], axis=-1)
            if self.pricing == 'frozen':
                fields_u.fill(0.)
        if not np.isfinite(fields).all() or np.min(fields) < -1e-12:
            raise ArithmeticError('Invalid nonnegative value fields')
        if fields_u is not None and not np.isfinite(fields_u).all():
            raise ArithmeticError('Nonfinite price derivative')
        if self.pricing == 'frozen':
            self._frozen_fields = fields.copy()
            fields = np.broadcast_to(fields, original_shape+fields.shape)
            fields_u = np.zeros_like(fields) if derivative else None
        return fields, fields_u

    def forward(self, p, x, target=None, gradient=False):
        validate(p)
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 3 or x.shape[2] != 5 or min(x.shape[:2]) < 1 or not np.isfinite(x).all():
            raise ValueError('Expected nonempty finite [batch,time,5] input')
        n, steps = x.shape[:2]
        if gradient and target is None:
            raise ValueError('Direct cross-entropy adjoint requires a target')
        if target is not None:
            target = np.asarray(target, dtype=np.float64)
            if target.shape != (n, CLASSES) or not np.isfinite(target).all():
                raise ValueError('Expected finite batch one-hot target')
            if np.any(target < 0) or not np.allclose(target.sum(axis=1), 1., rtol=0., atol=1e-12):
                raise ValueError('Classification targets must belong to the probability simplex')
        state = np.zeros((n, CELLS, 26+self.age))
        state[..., :26] = self.geo['reset']
        s = np.broadcast_to(p['initial_boundary'], (n, CELLS)).copy()
        previous_control = np.broadcast_to(p['initial_control'], (n, CELLS)).copy()
        matrix = links(p)
        sigmoid = 1/(1+np.exp(-p['decay_raw']))
        gamma, gamma_prime = .2+3.8*sigmoid, 3.8*sigmoid*(1-sigmoid)
        fields, fields_u = self.value_fields(previous_control, derivative=gradient)
        tape, mass_error, minimum_state, events, coordinate_error = [], 0., 0., 0., 0.
        maximum_signal, boundary_min, boundary_max = 0., float('inf'), 0.
        for k in range(steps):
            moment = np.sum(state[..., None]*fields, axis=-2)
            drive = p['bias']+np.sum(moment*p['direct'], axis=-1)
            drive[:, :LOWER] += x[:, k]@p['input'].T
            q = 30*np.tanh(drive/30)
            velocity = 5*np.tanh((-gamma*s+p['boundary_bias']+np.sum(moment*p['boundary'], axis=-1))/5)
            control = q+s-s@matrix.T
            if self.arm == 'moving_boundary':
                control = control+velocity
            up, down, du, dd = self.base.rates(control)
            active = BASE.solve(up, down, state[..., :26], self.dt)
            event = self.dt*down[..., 0]*active[..., 0]
            new = np.concatenate([active+self.geo['reset']*state[..., 26, None],
                                  state[..., 27:], event[..., None]], axis=-1)
            if gradient:
                tape.append((state, moment, q, s, velocity, active, up, down, du, dd, fields, fields_u))
            if self.arm == 'moving_boundary':
                physical = .48-BASE.BETA*q+BASE.BETA*(s@matrix.T-s-velocity)
                coordinate_error = max(coordinate_error, float(np.max(abs(physical-(.48-BASE.BETA*control)))))
            maximum_signal = max(maximum_signal, float(np.max(abs(BASE.BETA*(s@matrix.T-s*np.diag(matrix))))))
            s = s+self.dt*velocity
            boundary = np.exp(BASE.BETA*s)
            boundary_min, boundary_max = min(boundary_min, float(boundary.min())), max(boundary_max, float(boundary.max()))
            state, previous_control = new, control
            fields, fields_u = self.value_fields(control, derivative=gradient)
            mass_error = max(mass_error, float(np.max(abs(state.sum(-1)-1))))
            minimum_state = min(minimum_state, float(state.min()))
            events += float(event.sum())
        final_moment = np.sum(state[..., None]*fields, axis=-2)
        feature = final_moment[:, LOWER:].reshape(n, 2*LOWER)
        standardized = (feature-p['center'])/p['scale']
        prediction = standardized@p['readout']+p['offset']
        if (not np.isfinite(prediction).all() or not np.isfinite(s).all()
                or not np.isfinite([boundary_min, boundary_max]).all()
                or mass_error > 1e-9 or minimum_state < -1e-13):
            raise ArithmeticError('Finite-law invariant or boundary representation failed')
        result = dict(prediction=prediction, features=feature, final_state=state,
                      final_boundary_state=s, final_pricing_control=previous_control,
                      final_value_fields=fields, mass_error=mass_error, minimum_state=minimum_state,
                      coordinate_error=coordinate_error, events_per_cell=events/(n*CELLS),
                      max_intercell_level_signal=maximum_signal, boundary_range=[boundary_min, boundary_max])
        if target is None:
            return result
        shifted = prediction-prediction.max(axis=1, keepdims=True)
        logsum = np.log(np.exp(shifted).sum(axis=1, keepdims=True))
        probability = np.exp(shifted-logsum)
        error = probability-target
        result['loss'] = float(-np.mean(np.sum(target*(shifted-logsum), axis=1)))
        if not gradient:
            return result
        grad = {key: np.zeros_like(p[key]) for key in TRAINABLE}
        grad['readout'], grad['offset'] = standardized.T@error/n, error.mean(axis=0)
        moment_bar = np.zeros((n, CELLS, 2))
        moment_bar[:, LOWER:] = ((error@p['readout'].T)/p['scale']/n).reshape(n, LOWER, 2)
        state_bar = np.sum(moment_bar[..., None, :]*fields, axis=-1)
        control_bar = np.sum(state[..., None]*fields_u*moment_bar[..., None, :], axis=(-2, -1))
        boundary_bar = np.zeros((n, CELLS))
        input_bar = np.zeros_like(x)
        for k in range(steps-1, -1, -1):
            old, moment, q, s, velocity, active, up, down, du, dd, old_fields, old_fields_u = tape[k]
            pbar, agebar = state_bar[..., :26], state_bar[..., 26:]
            active_bar = pbar.copy()
            active_bar[..., 0] += self.dt*down[..., 0]*agebar[..., -1]
            old_active_bar = BASE.solve(up, down, active_bar, self.dt, transpose=True)
            old_age_bar = np.concatenate([(pbar@self.geo['reset'])[..., None], agebar[..., :-1]], axis=-1)
            ubar = control_bar+self.dt*(np.sum(old_active_bar*BASE.killed(active, du, dd), axis=-1)
                                         +agebar[..., -1]*dd[..., 0]*active[..., 0])
            velocity_bar = self.dt*boundary_bar+(ubar if self.arm == 'moving_boundary' else 0.)
            old_boundary_bar = boundary_bar+ubar@(np.eye(CELLS)-matrix)
            level_grad = -ubar.T@s
            grad['level'] += np.array([level_grad[i, j] for i, j in EDGES])
            prebar = ubar*(1-(q/30)**2)
            grad['input'] += prebar[:, :LOWER].T@x[:, k]
            input_bar[:, k] = prebar[:, :LOWER]@p['input']
            grad['bias'] += prebar.sum(0)
            grad['direct'] += np.sum(prebar[..., None]*moment, axis=0)
            moment_bar = prebar[..., None]*p['direct']
            vpre = velocity_bar*(1-(velocity/5)**2)
            grad['boundary_bias'] += vpre.sum(0)
            grad['boundary'] += np.sum(vpre[..., None]*moment, axis=0)
            grad['decay_raw'] -= np.sum(vpre*s, axis=0)*gamma_prime
            old_boundary_bar -= vpre*gamma
            moment_bar += vpre[..., None]*p['boundary']
            state_bar = (np.concatenate([old_active_bar, old_age_bar], axis=-1)
                         +np.sum(moment_bar[..., None, :]*old_fields, axis=-1))
            control_bar = np.sum(old[..., None]*old_fields_u*moment_bar[..., None, :], axis=(-2, -1))
            boundary_bar = old_boundary_bar
        grad['initial_boundary'] = boundary_bar.sum(0)
        grad['initial_control'] = control_bar.sum(0)
        if not all(np.isfinite(value).all() for value in grad.values()) or not np.isfinite(input_bar).all():
            raise ArithmeticError('Nonfinite adjoint')
        result['gradient'], result['input_gradient'] = grad, input_bar
        return result


def save(path, params):
    validate(params)
    metadata = json.dumps(dict(schema='hcsn-dual-value-boundary-classifier-v1', edges=EDGES, source=PINS), sort_keys=True)
    np.savez_compressed(path, **params, metadata=np.array(metadata))


def load(path):
    with np.load(path, allow_pickle=False) as data:
        if set(data.files) != set(SHAPES) | {'metadata'}:
            raise ValueError('Unknown serialized fields')
        metadata = json.loads(str(data['metadata']))
        if metadata != dict(schema='hcsn-dual-value-boundary-classifier-v1', edges=[list(e) for e in EDGES], source=PINS):
            raise ValueError('Wrong schema, boundary topology or source')
        params = {key: data[key].copy() for key in SHAPES}
    validate(params)
    return params
