"""Exact NumPy reverse derivative of the declared FV/B3/FIFO network.

FIFO age observations are evaluated with their two sufficient statistics
(mass and the exact exponential-weighted age sum). Release is still the
stored hit exactly m steps earlier, not a Markovian delay approximation.
This algebraic evaluation is checked against the independent full-age
numpy_oracle. All fixed physical ZOH amplitudes retain the same knot times
under mesh refinement.
"""
from dataclasses import dataclass
import math

import numpy as np

from discounted_fv import b3


MU, SIGMA, R, REWARD, RESET, DELAY = -.5, .25, .5, 1., .2, .1
LOW, HIGH, RELAXATION, LENGTH = -.45, -.05, 1.5, 2.
SPAN = HIGH - LOW
D = .5 * SIGMA**2
KAPPA = 2 * R / (math.hypot(MU, math.sqrt(2*R)*SIGMA) - MU)
DISCOUNT_DELAY = math.exp(-R*DELAY)
MISSING = -math.expm1(-R*DELAY)
SCALE = REWARD/(R*KAPPA)*(KAPPA*LENGTH + math.expm1(-KAPPA*LENGTH))
SHAPES = dict(input=(4,5), bias=(8,), raw_gains=(8,2), links=(24,),
              initial_boundary=(8,), readout=(8,10), offset=(10,))
HIDDEN_KEYS = tuple(list(SHAPES)[:5])


def sigmoid(x):
    x = np.asarray(x)
    e = np.exp(-np.abs(x))
    return np.where(x >= 0, 1/(1+e), e/(1+e))


def flatten_hidden(parameters):
    return np.concatenate([np.asarray(parameters[k]).ravel() for k in HIDDEN_KEYS])


def unflatten_hidden(vector, template):
    result = {k: np.array(v, dtype=float, copy=True) for k,v in template.items()}
    start = 0
    for name in HIDDEN_KEYS:
        count = math.prod(SHAPES[name])
        result[name] = np.array(vector[start:start+count]).reshape(SHAPES[name])
        start += count
    if start != len(vector):
        raise ValueError("Wrong hidden-vector length")
    return result


@dataclass(frozen=True)
class Grid:
    level: int = 0

    @property
    def h(self): return .05 / 2**self.level

    @property
    def dt(self): return .0125 / 4**self.level

    @property
    def cells(self): return 40 * 2**self.level

    @property
    def ages(self): return 8 * 4**self.level

    @property
    def centers(self): return (np.arange(self.cells)+.5)*self.h


def deposition(b, grid):
    weights, derivative = zip(*(b3(RESET-float(v), grid.centers, grid.h) for v in b))
    return np.array(weights), np.array(derivative)


def fields(b, grid):
    hit = np.exp(-KAPPA*(RESET-b))
    psi_gap = hit*(2-hit)
    denominator = MISSING + DISCOUNT_DELAY*(1-hit)**2
    amplitude = MISSING/denominator
    psi_gap_b = 2*KAPPA*hit*(1-hit)
    amplitude_b = MISSING*DISCOUNT_DELAY*psi_gap_b/denominator**2
    intervention = REWARD/R*(b + SIGMA**2*KAPPA/(2*R))
    reset_value = intervention + REWARD/(R*KAPPA)*(KAPPA*(RESET-b)+np.expm1(-KAPPA*(RESET-b)))
    reset_value_b = REWARD/R*hit
    age_risk_factor = amplitude*psi_gap
    age_risk_factor_b = MISSING*psi_gap_b/denominator**2
    return dict(amplitude=amplitude, amplitude_b=amplitude_b, intervention=intervention,
                reset_value=reset_value, reset_value_b=reset_value_b,
                age_risk_factor=age_risk_factor, age_risk_factor_b=age_risk_factor_b)


def _validate(parameters, amplitudes, durations, grid):
    if set(parameters) != set(SHAPES):
        raise ValueError("Exactly seven parameter arrays required")
    for key, shape in SHAPES.items():
        if np.shape(parameters[key]) != shape or not np.isfinite(parameters[key]).all():
            raise ValueError(key)
    if np.ndim(amplitudes) != 2 or np.shape(amplitudes)[1] != 5 or len(amplitudes) != len(durations):
        raise ValueError("Fixed physical ZOH amplitudes and durations required")
    blocks = np.rint(np.asarray(durations)/grid.dt).astype(int)
    if np.any(blocks <= 0) or np.max(abs(blocks*grid.dt-durations)) > 1e-12:
        raise ValueError("Physical knots must align with each selected refinement")
    max_drift = abs(MU)+RELAXATION*SPAN
    if D/grid.h**2-max_drift/(2*grid.h) <= 0 or grid.dt*(3*D/grid.h**2+max_drift/(2*grid.h)) >= 1:
        raise ValueError("Actual centered positivity/CFL gate")
    return np.repeat(np.arange(len(amplitudes)), blocks)


def evaluate(parameters, amplitudes, durations, grid=Grid(), *, gradient=True,
             target=None, omit_reset_geometry=False, omit_release_mass=False,
             omit_initial_geometry=False):
    """Squared-logit loss and exact finite-chain reverse gradients.

    Negative controls change only reverse propagation, leaving forward
    trajectories identical. Their gradients are intentionally incorrect.
    """
    block_index = _validate(parameters, amplitudes, durations, grid)
    steps = len(block_index)
    h, dt, count, ages = grid.h, grid.dt, grid.cells, grid.ages
    y = grid.centers
    call = REWARD/(R*KAPPA)*(KAPPA*y+np.expm1(-KAPPA*y))/SCALE
    exp_y = np.exp(-KAPPA*y)
    psi = exp_y*(2-exp_y)
    gains = np.logaddexp(0., parameters['raw_gains'])*np.array([-1.,1.])
    gains_derivative = sigmoid(parameters['raw_gains'])*np.array([-1.,1.])
    connection = np.zeros((8,8))
    np.fill_diagonal(connection, parameters['links'][:8])
    connection[4:,:4] = parameters['links'][8:].reshape(4,4)
    boundary = LOW+SPAN*sigmoid(parameters['initial_boundary'])
    active, _ = deposition(boundary, grid)
    age_mass = np.zeros(8)
    age_weight = np.zeros(8)
    hits = np.zeros((steps,8))
    escape = np.zeros(8)
    eta = math.exp(R*dt)
    wfirst = math.exp(-R*dt/2)
    wtail = math.exp(-R*(DELAY-dt/2))
    kill_probability = dt*2*D/h**2
    mean_feature = np.zeros(4)
    maximum_mass_error = 0.
    minimum_mass = 1.
    maximum_release = 0.
    if gradient:
        active_history = np.empty((steps+1,8,count))
        boundary_history = np.empty((steps+1,8))
        mass_history = np.empty((steps+1,8))
        weight_history = np.empty((steps+1,8))
        sigmoid_history = np.empty((steps,8))
    for n, block in enumerate(block_index):
        if gradient:
            active_history[n] = active
            boundary_history[n] = boundary
            mass_history[n] = age_mass
            weight_history[n] = age_weight
        f = fields(boundary, grid)
        observations = np.stack((active@call+(f['reset_value']*age_weight-f['intervention']*age_mass)/SCALE,
                                 f['amplitude']*(active@psi)+f['age_risk_factor']*age_weight),axis=1)
        normalized = 2*(boundary-LOW)/SPAN-1
        drive = parameters['bias']+(gains*observations).sum(1)+connection@normalized
        drive[:4] += parameters['input']@amplitudes[block]
        sig = sigmoid(drive)
        velocity = RELAXATION*(LOW+SPAN*sig-boundary)
        boundary_new = boundary+dt*velocity
        if gradient: sigmoid_history[n] = sig
        beta = MU-velocity
        plus = D/h**2+beta/(2*h)
        minus = D/h**2-beta/(2*h)
        flux = plus[:,None]*active[:,:-1]-minus[:,None]*active[:,1:]
        divergence = np.concatenate((-flux[:,:1],flux[:,:-1]-flux[:,1:],flux[:,-1:]),axis=1)
        hit = kill_probability*active[:,0]
        far = kill_probability*active[:,-1]
        release = hits[n-ages] if n >= ages else np.zeros(8)
        dep, _ = deposition(boundary_new, grid)
        active = active+dt*divergence
        active[:,0] -= hit
        active[:,-1] -= far
        active += release[:,None]*dep
        age_mass = age_mass-release+hit
        age_weight = eta*(age_weight-wfirst*release)+wtail*hit
        hits[n] = hit
        escape += far
        boundary = boundary_new
        mean_feature += (2*(boundary[4:]-LOW)/SPAN-1)/steps
        maximum_release += float(np.sum(release))
        maximum_mass_error = max(maximum_mass_error, float(np.max(abs(active.sum(1)+age_mass+escape-1))))
        minimum_mass = min(minimum_mass, float(active.min()), float(age_mass.min()))
    features = np.r_[mean_feature, 2*(boundary[4:]-LOW)/SPAN-1]
    logits = features@parameters['readout']+parameters['offset']
    if target is None: target = np.linspace(-.4,.5,10)
    residual = logits-np.asarray(target)
    loss = float(.5*(residual@residual))
    output = dict(loss=loss, features=features, logits=logits, boundary=boundary,
                  event_count=hits.sum(0), released_mass_by_cell=hits[:max(steps-ages,0)].sum(0),
                  escape=escape, maximum_mass_error=maximum_mass_error,
                  minimum_mass=minimum_mass, total_release_mass=maximum_release)
    if not gradient: return output
    active_history[-1] = active
    boundary_history[-1] = boundary
    mass_history[-1] = age_mass
    weight_history[-1] = age_weight
    gradients = {key: np.zeros(shape) for key,shape in SHAPES.items()}
    gradients['readout'] = np.outer(features,residual)
    gradients['offset'] = residual.copy()
    feature_adjoint = parameters['readout']@residual
    input_adjoint = np.zeros_like(amplitudes)
    hit_adjoint = np.zeros_like(hits)
    bp = np.zeros((8,count))
    bb = np.r_[np.zeros(4),feature_adjoint[4:]*2/SPAN]
    bm = np.zeros(8)
    bw = np.zeros(8)
    for n in range(steps-1,-1,-1):
        block = block_index[n]
        p = active_history[n]
        b = boundary_history[n]
        m = mass_history[n]
        w = weight_history[n]
        bnew = boundary_history[n+1]
        velocity = (bnew-b)/dt
        sig = sigmoid_history[n]
        f = fields(b,grid)
        ppsi = p@psi
        observations = np.stack((p@call+(f['reset_value']*w-f['intervention']*m)/SCALE,
                                 f['amplitude']*ppsi+f['age_risk_factor']*w),axis=1)
        normalized = 2*(b-LOW)/SPAN-1
        release = hits[n-ages] if n >= ages else np.zeros(8)
        dep, dep_g = deposition(bnew,grid)
        bb[4:] += feature_adjoint[:4]*2/(SPAN*steps)
        if not omit_reset_geometry:
            bb -= release*np.sum(bp*dep_g,axis=1)
        release_adjoint = np.sum(bp*dep,axis=1)-bm-eta*wfirst*bw
        if n >= ages and not omit_release_mass:
            hit_adjoint[n-ages] += release_adjoint
        bhit = hit_adjoint[n]+bm+wtail*bw
        bm_old = bm.copy()
        bw_old = eta*bw
        beta = MU-velocity
        plus = D/h**2+beta/(2*h)
        minus = D/h**2-beta/(2*h)
        flux_adjoint = dt*(bp[:,1:]-bp[:,:-1])
        bp_old = bp.copy()
        bp_old[:,:-1] += plus[:,None]*flux_adjoint
        bp_old[:,1:] -= minus[:,None]*flux_adjoint
        bp_old[:,0] += kill_probability*(bhit-bp[:,0])
        bp_old[:,-1] -= kill_probability*bp[:,-1]
        velocity_adjoint = -np.sum(flux_adjoint*(p[:,:-1]+p[:,1:]),axis=1)/(2*h)+dt*bb
        bb_old = bb-RELAXATION*velocity_adjoint
        drive_adjoint = RELAXATION*SPAN*sig*(1-sig)*velocity_adjoint
        gradients['bias'] += drive_adjoint
        gradients['input'] += np.outer(drive_adjoint[:4],amplitudes[block])
        input_adjoint[block] += parameters['input'].T@drive_adjoint[:4]
        gradients['raw_gains'] += drive_adjoint[:,None]*observations*gains_derivative
        gradients['links'][:8] += drive_adjoint*normalized
        gradients['links'][8:] += np.outer(drive_adjoint[4:],normalized[:4]).ravel()
        bb_old += (2/SPAN)*(connection.T@drive_adjoint)
        observation_adjoint = drive_adjoint[:,None]*gains
        cbar, rbar = observation_adjoint[:,0],observation_adjoint[:,1]
        bb_old += cbar*(f['reset_value_b']*w-(REWARD/R)*m)/SCALE
        bb_old += rbar*(f['amplitude_b']*ppsi+f['age_risk_factor_b']*w)
        bp_old += cbar[:,None]*call[None,:]+(rbar*f['amplitude'])[:,None]*psi[None,:]
        bm_old -= cbar*f['intervention']/SCALE
        bw_old += cbar*f['reset_value']/SCALE+rbar*f['age_risk_factor']
        bp,bb,bm,bw = bp_old,bb_old,bm_old,bw_old
    _, initial_g = deposition(boundary_history[0],grid)
    if not omit_initial_geometry:
        bb -= np.sum(bp*initial_g,axis=1)
    initial_sigmoid = sigmoid(parameters['initial_boundary'])
    gradients['initial_boundary'] = bb*SPAN*initial_sigmoid*(1-initial_sigmoid)
    output.update(gradient=gradients, hidden_gradient=flatten_hidden(gradients),
                  zoh_amplitude_gradient=input_adjoint,
                  stored_active_bytes=active_history.nbytes)
    return output


def fixture(seed=48176):
    rng = np.random.default_rng(seed)
    parameters = dict(input=rng.normal(0,.45,(4,5)),bias=rng.normal(1.5,.3,8),
        raw_gains=rng.normal(.3,.15,(8,2)),links=rng.normal(.2,.35,24),
        initial_boundary=rng.normal(2.,.3,8),readout=rng.normal(0,.3,(8,10)),
        offset=rng.normal(0,.03,10))
    amplitudes = np.array([[.8,-.2,.5,-.6,.3],[-.3,.7,-.4,.6,.2],[.5,.4,-.7,.3,-.5]])
    durations = np.array([.4,.4,.4])
    return parameters, amplitudes, durations
