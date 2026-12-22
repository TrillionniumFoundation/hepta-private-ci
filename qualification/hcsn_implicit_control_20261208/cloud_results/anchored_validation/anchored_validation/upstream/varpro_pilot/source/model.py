"""Complete-law moving-threshold and matched current-control task models.

Controller-generated thresholds with finance-informed geometry. The stationary
price table is not asserted to solve a moving-boundary optimal-stopping problem.
"""
from pathlib import Path
import numpy as np

CELLS, GRID, INPUTS = 4, 26, 5
BETA, DIFFUSION, DELAY = .004/1.3, .004, .05
TRAINABLE = ('input', 'bias', 'direct', 'boundary', 'level', 'boundary_bias',
             'decay_raw', 'initial_boundary', 'readout', 'offset')
ARMS = ('moving_boundary', 'current_control')


def initialize(seed):
    rng = np.random.default_rng(seed)
    return {'input': rng.normal(0, 4, (CELLS, INPUTS)),
            'bias': np.linspace(-15, 15, CELLS),
            'direct': rng.normal(0, .3, (CELLS, 3*CELLS)),
            'boundary': rng.normal(0, .25, (CELLS, 3*CELLS)),
            'level': rng.normal(0, .2, (CELLS, CELLS)),
            'boundary_bias': np.linspace(-.5, .5, CELLS),
            'decay_raw': np.zeros(CELLS),
            'initial_boundary': rng.normal(0, .3, CELLS),
            'readout': rng.normal(0, .2, 3*CELLS), 'offset': np.zeros(1),
            'center': np.zeros(3*CELLS), 'scale': np.ones(3*CELLS)}


def copy_parameters(params):
    return {k: v.copy() for k, v in params.items()}


def bernoulli(z):
    value, derivative = np.empty_like(z), np.empty_like(z)
    small = abs(z) < 1e-3
    x = z[small]
    value[small] = 1-x/2+x*x/12-x**4/720+x**6/30240
    derivative[small] = -.5+x/6-x**3/180+x**5/5040
    right, left = z > 60, z < -60
    x = z[right]
    e = np.exp(-x)
    value[right] = x*e/(1-e)
    derivative[right] = e*(1-x-e)/(1-e)**2
    x = z[left]
    e = np.exp(x)
    value[left] = -x/(1-e)
    derivative[left] = (-1+e-x*e)/(1-e)**2
    middle = ~(small | right | left)
    x = z[middle]
    denominator = np.expm1(x)
    value[middle] = x/denominator
    derivative[middle] = (denominator-x*(denominator+1))/denominator**2
    return value, derivative


def solve(up, down, rhs, dt, transpose=False):
    diagonal = 1+dt*(up+down)
    lower = -dt*(down[..., 1:] if transpose else up[..., :-1])
    upper = -dt*(up[..., :-1] if transpose else down[..., 1:])
    diagonal, out = diagonal.copy(), rhs.copy()
    for k in range(1, GRID):
        factor = lower[..., k-1]/diagonal[..., k-1]
        diagonal[..., k] -= factor*upper[..., k-1]
        out[..., k] -= factor*out[..., k-1]
    out[..., -1] /= diagonal[..., -1]
    for k in range(GRID-2, -1, -1):
        out[..., k] = (out[..., k]-upper[..., k]*out[..., k+1])/diagonal[..., k]
    return out


def killed(v, up, down):
    out = -(up+down)*v
    out[..., :-1] += down[..., 1:]*v[..., 1:]
    out[..., 1:] += up[..., :-1]*v[..., :-1]
    return out


class Network:
    def __init__(self, arm, dt=.025, geometry_path=None):
        if arm not in ARMS or dt not in (.025, .0125, .00625):
            raise ValueError('undeclared arm or internal clock')
        self.arm, self.dt = arm, dt
        self.age = round(DELAY/dt)
        geometry_path = geometry_path or Path(__file__).with_name('geometry.npz')
        with np.load(geometry_path, allow_pickle=False) as geo:
            self.geo = {k: geo[k].copy() for k in geo.files}
        self.features = np.zeros((GRID+self.age, 3))
        self.features[:GRID, 1:] = self.geo['reward']
        self.features[GRID:, 0] = 1.
        self.features *= np.array([10., 3., 2.])
        self.features -= np.array([.2, .6, .5])

    def rates(self, u):
        dx = self.geo['dx']
        pe = (.48-BETA*u[..., None]-self.geo['force'])*dx/DIFFUSION
        bp, dp = bernoulli(pe)
        bm, dm = bernoulli(-pe)
        scale = DIFFUSION/dx**2
        up, down = scale*bm, scale*bp
        du, dd = scale*dm*dx/1.3, -scale*dp*dx/1.3
        up[..., -1], du[..., -1] = 0., 0.
        return up, down, du, dd

    def forward(self, p, x, target=None, gradient=False, omit_velocity_gradient=False):
        n, steps = x.shape[:2]
        state = np.zeros((n, CELLS, GRID+self.age))
        state[..., :GRID] = self.geo['reset']
        s = np.broadcast_to(p['initial_boundary'], (n, CELLS)).copy()
        sigmoid = 1/(1+np.exp(-p['decay_raw']))
        gamma = .2+3.8*sigmoid
        gamma_prime = 3.8*sigmoid*(1-sigmoid)
        transform = np.eye(CELLS)-p['level']
        tape, mass_error, motion, transmission = [], 0., 0., 0.
        maximum_boundary, minimum_boundary, coordinate_error = 0., float('inf'), 0.
        minimum_state, events = 0., 0.
        for k in range(steps):
            moment = (state@self.features).reshape(n, -1)
            q = 30*np.tanh((x[:, k]@p['input'].T+p['bias']+moment@p['direct'].T)/30)
            velocity = 5*np.tanh((-gamma*s+p['boundary_bias']+moment@p['boundary'].T)/5)
            u = q+s@transform.T
            if self.arm == 'moving_boundary':
                u = u+velocity
            up, down, du, dd = self.rates(u)
            active = solve(up, down, state[..., :GRID], self.dt)
            event = self.dt*down[..., 0]*active[..., 0]
            new = np.concatenate([active+self.geo['reset']*state[..., GRID, None],
                                  state[..., GRID+1:], event[..., None]], axis=-1)
            if gradient:
                tape.append((moment, q, s.copy(), velocity, active, up, down, du, dd))
            if self.arm == 'moving_boundary':
                physical = .48-BETA*q+(BETA*s)@p['level'].T-BETA*s-BETA*velocity
                coordinate_error = max(coordinate_error, float(abs(physical-(.48-BETA*u)).max()))
            off_diagonal = p['level']-np.diag(np.diag(p['level']))
            transmission = max(transmission, float(abs((BETA*s)@off_diagonal.T).max()))
            s = s+self.dt*velocity
            boundary = np.exp(BETA*s)
            maximum_boundary = max(maximum_boundary, float(boundary.max()))
            minimum_boundary = min(minimum_boundary, float(boundary.min()))
            motion = max(motion, float(abs(BETA*(s-p['initial_boundary'])).max()))
            mass_error = max(mass_error, float(abs(new.sum(-1)-1).max()))
            minimum_state = min(minimum_state, float(new.min()))
            events += float(event.sum())
            state = new
        final = (state@self.features).reshape(n, -1)
        standardized = (final-p['center'])/p['scale']
        prediction = standardized@p['readout']+p['offset'][0]
        if not np.isfinite(prediction).all() or mass_error > 1e-9 or minimum_state < -1e-13:
            raise ArithmeticError('finite law invariant failed')
        result = {'prediction': prediction, 'features': final, 'final_state': state,
                  'final_boundary_state': s, 'mass_error': mass_error, 'minimum_state': minimum_state,
                  'max_log_boundary_motion': motion, 'boundary_range': [minimum_boundary, maximum_boundary],
                  'max_intercell_level_signal': transmission, 'coordinate_error': coordinate_error,
                  'events_per_cell': events/(n*CELLS)}
        if target is None:
            return result
        error = prediction-target
        result['loss'] = .5*float(np.mean(error**2))
        if not gradient:
            return result
        grad = {k: np.zeros_like(p[k]) for k in TRAINABLE}
        grad['readout'], grad['offset'][0] = standardized.T@error/n, error.mean()
        output_bar = error[:, None]*p['readout'][None, :]/p['scale']/n
        state_bar = output_bar.reshape(n, CELLS, 3)@self.features.T
        boundary_bar = np.zeros_like(s)
        for k in range(steps-1, -1, -1):
            moment, q, s, velocity, active, up, down, du, dd = tape[k]
            pbar, agebar = state_bar[..., :GRID], state_bar[..., GRID:]
            active_bar = pbar.copy()
            active_bar[..., 0] += self.dt*down[..., 0]*agebar[..., -1]
            old_active_bar = solve(up, down, active_bar, self.dt, transpose=True)
            old_age_bar = np.concatenate([(pbar@self.geo['reset'])[..., None], agebar[..., :-1]], -1)
            ubar = self.dt*(np.sum(old_active_bar*killed(active, du, dd), -1)
                            +agebar[..., -1]*dd[..., 0]*active[..., 0])
            velocity_bar = self.dt*boundary_bar
            if self.arm == 'moving_boundary' and not omit_velocity_gradient:
                velocity_bar = velocity_bar+ubar
            old_boundary_bar = boundary_bar+ubar@transform
            grad['level'] -= ubar.T@s
            prebar = ubar*(1-(q/30)**2)
            grad['input'] += prebar.T@x[:, k]
            grad['bias'] += prebar.sum(0)
            grad['direct'] += prebar.T@moment
            zbar = velocity_bar*(1-(velocity/5)**2)
            grad['boundary'] += zbar.T@moment
            grad['boundary_bias'] += zbar.sum(0)
            grad['decay_raw'] -= np.sum(zbar*s, 0)*gamma_prime
            old_boundary_bar -= zbar*gamma
            moment_bar = prebar@p['direct']+zbar@p['boundary']
            state_bar = np.concatenate([old_active_bar, old_age_bar], -1)
            state_bar += moment_bar.reshape(n, CELLS, 3)@self.features.T
            boundary_bar = old_boundary_bar
        grad['initial_boundary'] = boundary_bar.sum(0)
        result['gradient'] = grad
        return result
