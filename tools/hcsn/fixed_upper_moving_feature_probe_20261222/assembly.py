"""Assembly for one fixed shared-clock moving body and four readouts."""
import math
from pathlib import Path
import sys
import time
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE/'fixed_upper_pilot_20261222'))
sys.path.insert(0, str(BASE/'fixed_upper_moving_network_20261222'))
from prepare import ensure, sha
from network import MovingNetwork, KEYS
from direct_target import DirectTargetPhase
from fixed_upper import FixedUpperModel

ARMS = ('moving_mr_last6', 'moving_cr_last6', 'moving_mr_history48', 'moving_cr_history48')


class BudgetExpired(RuntimeError):
    pass


class Budget:
    def __init__(self, seconds, start=None):
        self.start = time.perf_counter() if start is None else start
        self.seconds = seconds

    def check(self):
        if time.perf_counter()-self.start >= self.seconds:
            raise BudgetExpired('fixed science deadline exhausted; no retry')


class Ledger:
    def __init__(self):
        self.phases, self.work = {}, {}

    def measured(self, name, function, *args, **kwargs):
        start, cpu = time.perf_counter(), time.process_time()
        try:
            return function(*args, **kwargs)
        finally:
            self.phases[name] = dict(wall_seconds=time.perf_counter()-start,
                                     cpu_seconds=time.process_time()-cpu)


def make_network(spec):
    cfg = spec['network']
    phase = DirectTargetPhase(model=FixedUpperModel(**cfg['physics']), **cfg['phase'])
    return MovingNetwork(sizes=tuple(cfg['sizes']), input_size=cfg['input_size'], phase=phase)


def initialize(network, seed, settings):
    """Draw layer 0 U,V,bias noise,offset noise, then the same four for layer 1."""
    rng = np.random.Generator(np.random.PCG64(seed))
    x, v, b = settings['initial_state']
    observation = network.phase.observation(np.array([x, v, b]))
    reference = (np.zeros(network.input_size),
                 np.tile(observation.value[[2, 1]], network.sizes[0]))
    lo, hi = network.phase.boundary_box
    fraction = (b-lo)/(hi-lo)
    ensure(0 < fraction < 1, 'reference boundary must be strictly inside target box')
    logit = math.log(fraction)-math.log1p(-fraction)
    values = {key: [] for key in KEYS}
    for layer, n in enumerate(network.sizes):
        width = network.message_sizes[layer]
        u = settings['affine_sd']*rng.standard_normal((n, width))/math.sqrt(width)
        target = settings['affine_sd']*rng.standard_normal((n, width))/math.sqrt(width)
        bias_noise, offset_noise = rng.standard_normal(n), rng.standard_normal(n)
        values['U'].append(u)
        values['V'].append(target)
        values['bias'].append(settings['reference_drive']-u@reference[layer]+
                              settings['bias_noise_sd']*bias_noise)
        values['offset'].append(logit-target@reference[layer]+
                                settings['offset_noise_sd']*offset_noise)
    parameters = network.parameters(values)
    initial = network.state(tuple(np.tile([x, v, b], (n, 1)) for n in network.sizes))
    identity = dict(reference_messages=[r.tolist() for r in reference],
                    reference_fraction=float(fraction), reference_logit=logit,
                    draw_order=['layer0.U', 'layer0.V', 'layer0.bias_noise', 'layer0.offset_noise',
                                'layer1.U', 'layer1.V', 'layer1.bias_noise', 'layer1.offset_noise'],
                    body_parameters=sum(a.size for key in KEYS for a in parameters[key]),
                    state_coordinates=sum(a.size for a in initial))
    ensure(identity['body_parameters'] == 78 and identity['state_coordinates'] == 18,
           'fixed architecture counts differ')
    return parameters, initial, identity


def flush_inputs(sample):
    values = np.asarray(sample, dtype=float)
    ensure(values.shape == (8, 5) and np.isfinite(values).all(), 'eight original inputs required')
    return np.vstack((values, np.zeros((1, 5))))


def sequence_arrays(sequence):
    """Keep initial state plus every macrostep, including the genuine zero-input flush."""
    states = np.stack(sequence.states, axis=1)
    observations = np.stack(sequence.observations, axis=1)
    jacobians = [np.stack(sequence.steps[0].old_message_jacobians)[:, :, :, [0, 2]]]
    for step in sequence.steps:
        jacobians.append(np.asarray([[cell.observation.jacobian[[2, 1]][:, [0, 2]]
                                     for cell in layer] for layer in step.cell_steps]))
    jacobians = np.asarray(jacobians)
    ensure(states.shape == (10, 2, 3, 3) and observations.shape == (10, 2, 3, 4)
           and jacobians.shape == (10, 2, 3, 2, 2), 'shared-clock trace dimensions differ')
    return states, observations, jacobians


def extract(network, initial, inputs, body, budget, ledger, phase, outputs):
    states, observations, jacobians = [], [], []
    ledger.work[phase] = dict(attempted_rows=0, completed_rows=0, macrosteps_per_row=9,
                             flush_macrosteps_per_row=1, cells_per_macrostep=6,
                             rk4_rhs_per_cell_macrostep=4*network.phase.substeps,
                             body_vjp_calls=0, runtime_cost_inverse_calls=0)
    try:
        for index, sample in enumerate(inputs):
            budget.check()
            ledger.work[phase]['attempted_rows'] = index+1
            sequence = network.run(initial, flush_inputs(sample), body)
            state, observation, jacobian = sequence_arrays(sequence)
            states.append(state)
            observations.append(observation)
            jacobians.append(jacobian)
            ledger.work[phase]['completed_rows'] = len(states)
    finally:
        outputs[phase+'_states'] = np.asarray(states).reshape(-1, 10, 2, 3, 3)
        outputs[phase+'_observations'] = np.asarray(observations).reshape(-1, 10, 2, 3, 4)
        outputs[phase+'_mr_jacobians'] = np.asarray(jacobians).reshape(-1, 10, 2, 3, 2, 2)
    return representations(outputs[phase+'_observations'])


def representations(observations):
    rows = len(observations)
    ensure(observations.shape == (rows, 10, 2, 3, 4), 'full ten-state observation array required')
    # Array indices 2..9 are post-macrostep outputs 2..9, covering original inputs 1..8.
    top = observations[:, 2:10, -1]
    mr, cr = top[..., [2, 1]], top[..., [0, 1]]
    return dict(moving_mr_last6=mr[:, -1].reshape(rows, 6),
                moving_cr_last6=cr[:, -1].reshape(rows, 6),
                moving_mr_history48=mr.reshape(rows, 48),
                moving_cr_history48=cr.reshape(rows, 48))


def design(values, mean, scale):
    ensure(values.ndim == 2 and mean.shape == scale.shape == (values.shape[1],)
           and np.isfinite(values).all() and np.isfinite(mean).all()
           and np.isfinite(scale).all() and np.all(scale >= 1e-4), 'invalid standardization')
    return np.column_stack(((values-mean)/scale, np.ones(len(values))))


def standardize(raw, parameters):
    designs = {}
    for name in ARMS:
        values = raw[name]
        ensure(len(values) == 128, 'fixed 128 fit rows required')
        mean, scale = values.mean(axis=0), np.maximum(values.std(axis=0, ddof=0), 1e-4)
        parameters['mean_'+name], parameters['scale_'+name] = mean, scale
        parameters['prior_'+name] = np.zeros((values.shape[1]+1, 10))
        designs[name] = design(values, mean, scale)
    return designs


def feature_diagnostics(values, matrix):
    # Translated centering makes a bitwise constant nonzero column exactly constant.
    centered = values-values[0]
    centered -= centered.mean(axis=0)
    norm = np.linalg.norm(centered, axis=0)
    constant = np.flatnonzero(np.ptp(values, axis=0) == 0)
    pairs = []
    for column in range(0, values.shape[1], 2):
        denominator = norm[column]*norm[column+1]
        correlation = None if denominator == 0 else float(centered[:, column]@centered[:, column+1]/denominator)
        pairs.append(dict(columns=[column, column+1], correlation=correlation))
    singular = np.linalg.svd(matrix, compute_uv=False)
    threshold = max(matrix.shape)*np.finfo(float).eps*singular[0]
    rank = int(np.sum(singular > threshold))
    return dict(rows=len(values), features=values.shape[1], constant_columns_ptp=constant.tolist(),
                column_ptp=np.ptp(values, axis=0).tolist(), within_cell_channel_correlations=pairs,
                standardized_design_singular_values=singular.tolist(), rank=rank,
                rank_tolerance=float(threshold),
                condition_number=None if rank < matrix.shape[1] else float(singular[0]/singular[-1]))


def geometry_diagnostics(jacobians, states, upper):
    singular = np.linalg.svd(jacobians, compute_uv=False)
    determinant = np.linalg.det(jacobians)
    small, large = singular[..., -1], singular[..., 0]
    return dict(rows=len(states), includes_initial_and_flush=True,
                jacobian_variables=['x', 'actual_boundary'], coordinates=['margin', 'Risk'],
                determinant_min=float(determinant.min()), determinant_max=float(determinant.max()),
                singular_min=float(small.min()), singular_max=float(large.max()),
                condition_max=None if np.any(small == 0) else float(np.max(large/small)),
                x_le_boundary_fraction=float(np.mean(states[..., 0] <= states[..., 2])),
                x_ge_upper_fraction=float(np.mean(states[..., 0] >= upper)),
                top_selected_history_determinant_min=float(determinant[:, 2:10, -1].min()))


def array_identity(value):
    value = np.asarray(value)
    return dict(shape=list(value.shape), dtype=str(value.dtype),
                sha256=sha(np.ascontiguousarray(value).tobytes()))


def pack_trace(value, arrays, path='trace'):
    if isinstance(value, dict):
        return {key: pack_trace(child, arrays, path+'__'+key) for key, child in value.items()}
    if isinstance(value, list):
        if value and isinstance(value[0], list):
            matrix = np.asarray(value, dtype=np.float64)
            ensure(matrix.ndim == 2 and np.isfinite(matrix).all(), 'invalid trace matrix')
            ensure(path not in arrays, 'duplicate trace matrix')
            arrays[path] = matrix
            return dict(npz='PARAMETERS.npz', key=path, shape=list(matrix.shape), dtype='float64')
        return [pack_trace(child, arrays, path+'__'+str(i)) for i, child in enumerate(value)]
    return value


def last_retained_head(trace):
    accepted = [trial['weights'] for trial in trace.get('trials', [])
                if trial.get('accepted') and trial.get('weights') is not None]
    if accepted:
        return np.asarray(accepted[-1], dtype=float)
    states = trace.get('states', [])
    return None if not states else np.asarray(states[-1]['weights'], dtype=float)
