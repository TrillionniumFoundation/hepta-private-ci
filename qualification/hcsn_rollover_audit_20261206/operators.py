"""Explicit physical-clock backend; fixed geometry and actual FP32 inference."""
from pathlib import Path
import hashlib
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = ROOT / 'qualification/hcsn_continuation_20261205/dynamic_network'
sys.path.insert(0, str(OLD))
sys.path.insert(0, str(OLD / 'deployment_precision'))
from model import Network, initialize, reference
from backend import Network32

ARMS = ('hcsn', 'financial_polynomial', 'generic_financial', 'generic_polynomial',
        'affine_financial', 'affine_polynomial', 'quadratic_financial', 'quadratic_polynomial', 'tanh')
ORIGINAL_ARMS = {'hcsn': 'hcsn', 'financial_polynomial': 'generic_rewards',
                 'generic_polynomial': 'generic_force', 'tanh': 'tanh_state_matched'}

def bernoulli(z):
    """Stable z/expm1(z), including both tails."""
    t = z.dtype.type
    out = np.empty_like(z)
    small, right, left = abs(z) < t(1e-3), z > t(60), z < t(-60)
    x = z[small]
    out[small] = t(1)-x/t(2)+x*x/t(12)-x**4/t(720)+x**6/t(30240)
    x = z[right]
    out[right] = x*np.exp(-x)/(t(1)-np.exp(-x))
    x = z[left]
    out[left] = -x/(t(1)-np.exp(x))
    middle = ~(small | right | left)
    out[middle] = z[middle]/np.expm1(z[middle])
    return out

def tridiagonal(up, down, rhs, dt):
    t = rhs.dtype.type
    diagonal = t(1)+t(dt)*(up+down)
    lower, upper = -t(dt)*up[..., :-1], -t(dt)*down[..., 1:]
    value = rhs.copy()
    for k in range(1, rhs.shape[-1]):
        factor = lower[..., k-1]/diagonal[..., k-1]
        diagonal[..., k] -= factor*upper[..., k-1]
        value[..., k] -= factor*value[..., k-1]
    value[..., -1] /= diagonal[..., -1]
    for k in range(rhs.shape[-1]-2, -1, -1):
        value[..., k] = (value[..., k]-upper[..., k]*value[..., k+1])/diagonal[..., k]
    return value

class PhysicalNetwork:
    def __init__(self, arm, dt=.025, dtype=np.float32):
        if arm not in ARMS:
            raise ValueError('unknown arm')
        self.arm, self.dt, self.dtype = arm, float(dt), np.dtype(dtype)
        self.t = self.dtype.type
        self.delay = round(.05/self.dt)
        if self.delay < 1 or abs(self.delay*self.dt-.05) > 1e-13:
            raise ValueError('refractory duration requires an integral queue')
        source = Network('tanh_state_matched' if arm == 'tanh' else 'hcsn')
        self.geo = {k: np.asarray(v, dtype=dtype) for k, v in source.geo.items()}
        self.fixed_force_parameters = {}
        x, force = source.geo['x'], source.geo['force']
        if arm.startswith('generic_'):
            self.geo['force'] = self.geo['x'].copy()
        elif arm.startswith('affine_'):
            design = np.column_stack([x, np.ones(len(x))])
            coef = np.linalg.lstsq(design, force, rcond=None)[0]
            self.geo['force'] = (design@coef).astype(dtype)
            self.fixed_force_parameters = {'slope': float(coef[0]), 'intercept': float(coef[1]),
                'geometry_rmse': float(np.sqrt(np.mean((design@coef-force)**2)))}
        elif arm.startswith('quadratic_'):
            i = int(np.argmin(force))
            if i in (0, len(x)-1):
                raise ValueError('force minimum must be interior')
            curvature = (force[i-1]-2*force[i]+force[i+1])/source.geo['dx']**2
            if curvature <= 0:
                raise ValueError('curvature must be positive')
            value = force[i]+.5*curvature*(x-x[i])**2
            self.geo['force'] = value.astype(dtype)
            self.fixed_force_parameters = {'minimum': float(force[i]), 'argmin': float(x[i]),
                'curvature': float(curvature), 'geometry_rmse': float(np.sqrt(np.mean((value-force)**2)))}
        rewards = source.geo['reward']
        if arm.endswith('polynomial'):
            z = x/reference.TOP
            rewards = np.column_stack([z, z*z])
            self.geo['reward'] = rewards.astype(dtype)
        self.state_size = 28 if arm == 'tanh' else 26+self.delay
        if arm == 'tanh':
            self.features = source.features.astype(dtype)
            self.alpha = (1-np.exp(-self.dt/np.geomspace(.05, 2, 28))).astype(dtype)
            self.threshold, self.gain = source.threshold.astype(dtype), source.gain.astype(dtype)
        else:
            features = np.zeros((self.state_size, 3))
            features[:26, 1:] = rewards
            features[26:, 0] = 1.
            features *= np.array([10., 3., 2.])
            features -= np.array([.2, .6, .5])
            self.features = features.astype(dtype)

    def table_digest(self):
        h = hashlib.sha256()
        tables = {**self.geo, 'features': self.features}
        if self.arm == 'tanh':
            tables.update(alpha=self.alpha, threshold=self.threshold, gain=self.gain)
        for name, value in sorted(tables.items()):
            h.update(name.encode()+str(value.shape).encode()+value.dtype.str.encode()+value.tobytes())
        return h.hexdigest()

    def initial(self, batch):
        state = np.zeros((batch, 8, self.state_size), dtype=self.dtype)
        if self.arm != 'tanh':
            state[..., :26] = self.geo['reset']
        return state

    def rates(self, u):
        t = self.t
        diffusion, top, dx = t(reference.DIFFUSION), t(reference.TOP), self.geo['dx']
        pe = (t(reference.REFERENCE)-diffusion/top*u[..., None]-self.geo['force'])*dx/diffusion
        scale = diffusion/(dx*dx)
        up, down = scale*bernoulli(-pe), scale*bernoulli(pe)
        up[..., -1] = t(0)
        return up, down

    def step(self, state, u, dense=False):
        t = self.t
        if self.arm == 'tanh':
            proposal = np.tanh(u[..., None]/t(10)*self.gain+self.threshold+t(.5)*state)
            return (t(1)-self.alpha)*state+self.alpha*proposal, np.zeros(state.shape[:2], dtype=self.dtype)
        p, age = state[..., :26], state[..., 26:]
        up, down = self.rates(u)
        if dense:
            matrix = np.zeros((*p.shape[:-1], 26, 26), dtype=self.dtype)
            i = np.arange(26)
            matrix[..., i, i] = t(1)+t(self.dt)*(up+down)
            matrix[..., i[:-1], i[1:]] = -t(self.dt)*down[..., 1:]
            matrix[..., i[1:], i[:-1]] = -t(self.dt)*up[..., :-1]
            v = np.linalg.solve(matrix, p[..., None])[..., 0]
        else:
            v = tridiagonal(up, down, p, self.dt)
        event = t(self.dt)*down[..., 0]*v[..., 0]
        return np.concatenate([v+self.geo['reset']*age[..., 0, None], age[..., 1:], event[..., None]], -1), event

    def forward(self, params, x, dense=False):
        t, batch = self.t, len(x)
        if x.dtype != self.dtype or any(a.dtype != self.dtype for a in params.values()):
            raise TypeError('input/parameters do not match declared arithmetic')
        state = self.initial(batch)
        mass_error, minimum, saturation, events, edge = 0., 0., 0, 0., 0.
        for j in range(x.shape[1]):
            y = (state@self.features).reshape(batch, -1)
            raw = x[:, j]@params['input'].T+params['bias']+y@params['recurrent'].T
            u = t(30)*np.tanh(raw/t(30))
            saturation += int(np.count_nonzero(abs(u) > t(29)))
            state, event = self.step(state, u, dense=dense)
            if state.dtype != self.dtype or u.dtype != self.dtype:
                raise TypeError('hidden arithmetic promoted')
            events += float(event.astype(np.float64).sum())
            if self.arm != 'tanh':
                mass_error = max(mass_error, float(np.max(abs(state.sum(-1)-t(1)))))
                minimum = min(minimum, float(state.min()))
                edge = max(edge, float(state[..., 25].max()))
        features = (state@self.features).reshape(batch, -1)
        if not np.isfinite(state).all() or not np.isfinite(features).all():
            raise ArithmeticError('nonfinite trajectory')
        if self.arm != 'tanh' and (mass_error > 1e-4 or minimum < -1e-7):
            raise ArithmeticError('probability invariant failed')
        return {'features': features, 'final_state': state, 'mass_error': mass_error, 'minimum_state': minimum,
            'mean_events_per_unit': events/(batch*8), 'drive_saturation_fraction': saturation/(batch*8*x.shape[1]),
            'maximum_top_edge_mass': edge, 'stored_state_scalars': 8*self.state_size,
            'mean_final_refractory': None if self.arm == 'tanh' else float(state[..., 26:].sum(-1).mean())}
