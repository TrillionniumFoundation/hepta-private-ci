"""Fixed-six-parameter forward sensitivities and damped Gauss-Newton updates.

This is derivative-based optimization of the existing implicit discrete map.
No cell pullback or VJP is used to construct its forward Jacobians.
"""
from dataclasses import dataclass, field, replace
import hashlib
import inspect
import json
import math
from pathlib import Path
import sys

import numpy as np

BASE = Path(__file__).resolve().parents[1]
LEGACY = BASE / 'fixed_upper_moving_implicit_edit_20261222'
sys.path.insert(0, str(LEGACY))
from implicit import MovingImplicit, checked, frozen

if Path(inspect.getfile(MovingImplicit)).resolve() != LEGACY / 'implicit.py':
    raise ImportError('conflicting implicit module; use an isolated process')


def source_manifest():
    paths = [Path(__file__).resolve(), LEGACY / 'implicit.py',
        BASE / 'fixed_upper_moving_phase_20261222/moving.py',
        BASE / 'fixed_upper_geometry_20261222/geometry.py',
        BASE / 'fixed_upper_cost_20261222/fixed_upper.py']
    return tuple((str(path.relative_to(BASE)), hashlib.sha256(path.read_bytes()).hexdigest()) for path in paths)


LOADED_SOURCES = source_manifest()
COUNTERS = ('rollouts', 'step_calls', 'completed_steps', 'failed_steps', 'successful_step_root_evaluations',
            'tangent_steps', 'tangent_columns', 'local_jacobians', 'svd_calls', 'least_squares_solves')


@dataclass
class Work:
    roles: dict = field(default_factory=dict)

    def add(self, role, **increments):
        row = self.roles.setdefault(role, dict.fromkeys(COUNTERS, 0))
        for key, value in increments.items():
            if key not in COUNTERS or not isinstance(value, int) or value < 0:
                raise ValueError('nonnegative integer work increments required')
            row[key] += value

    def snapshot(self):
        return {role: dict(row) for role, row in self.roles.items()}

    def totals(self):
        return {key: sum(row[key] for row in self.roles.values()) for key in COUNTERS}

    def root_accounting(self):
        totals = self.totals()
        complete = totals['failed_steps'] == 0
        return dict(successful_step_root_evaluations=totals['successful_step_root_evaluations'],
            failed_step_calls=totals['failed_steps'], total_step_root_count_complete=complete,
            unknown_failed_step_root_evaluations=0 if complete else None)


@dataclass(frozen=True)
class Problem:
    operator: object
    operator_signature: str
    identity: str
    inputs: np.ndarray
    initial: np.ndarray
    head: np.ndarray
    goals: np.ndarray
    retained_design: np.ndarray


def data_identity(operator_signature, inputs, initial, head, goals, retained):
    identity = hashlib.sha256(operator_signature.encode())
    for name, value in (('inputs', inputs), ('initial', initial), ('head', head),
                        ('goals', goals), ('retained', retained)):
        if not isinstance(value, np.ndarray) or value.dtype != np.float64:
            raise ValueError('problem data must use the canonical float64 arrays')
        identity.update((name + str(value.shape)).encode())
        identity.update(value.tobytes())
    return identity.hexdigest()


def problem(operator, inputs, initial, head, goals, *, retained_design=None):
    if type(operator) is not MovingImplicit:
        raise ValueError('frozen MovingImplicit operator required')
    inputs = np.asarray(inputs, dtype=float)
    if inputs.ndim != 2 or inputs.shape[1] != 2 or len(inputs) == 0:
        raise ValueError('nonempty fixed two-dimensional input sequence required')
    inputs = checked(inputs, inputs.shape, 'inputs')
    initial = operator.state(initial)
    head = np.asarray(head, dtype=float)
    if head.ndim != 2 or head.shape[0] != 3 or head.shape[1] == 0:
        raise ValueError('head rows must be margin, Risk and intercept')
    head = checked(head, head.shape, 'head')
    goals = checked(goals, (len(inputs), head.shape[1]), 'external output goals')
    retained = np.empty((0, 3)) if retained_design is None else np.asarray(retained_design, dtype=float)
    if retained.ndim != 2 or retained.shape[1] != 3:
        raise ValueError('retained rows use the two inputs plus intercept')
    retained = checked(retained, retained.shape, 'retained design')
    identity = data_identity(operator.signature(), inputs, initial, head, goals, retained)
    return Problem(operator, operator.signature(), identity, inputs, initial, head, goals, retained)


def check_problem(task):
    if (not isinstance(task, Problem) or task.operator_signature != task.operator.signature()
            or source_manifest() != LOADED_SOURCES):
        raise ValueError('changed problem operator or loaded source')
    if task.identity != data_identity(task.operator_signature, task.inputs, task.initial,
                                      task.head, task.goals, task.retained_design):
        raise ValueError('problem data changed without a new identity')


def local_jacobians(operator, after, raw):
    """Differentiate the eliminated implicit equation independently of pullback."""
    if type(operator) is not MovingImplicit:
        raise ValueError('frozen MovingImplicit operator required')
    after = operator.state(after)
    raw = checked(raw, (2,), 'raw drive and boundary logit')
    p, h = operator.phase, operator.h
    _, _, cx, px, cb, pb, _ = p.channels(float(after[0]), float(after[2]))
    den = 1 + h * p.epsilon * p.gamma
    d = 1 + h * p.damping + h*h*p.epsilon/den
    slope = d + h * (p.restoring*cx + p.risk_weight*px)
    shape = h * (p.restoring*cb + p.risk_weight*pb)
    q, beta = math.exp(-p.relaxation*h), -math.expm1(-p.relaxation*h)
    exponential = math.exp(-abs(float(raw[1])))
    target_slope = (p.boundary_box[1] - p.boundary_box[0]) * exponential / (1 + exponential)**2
    if not math.isfinite(slope) or slope <= 0:
        raise ArithmeticError('positive finite implicit root slope required')
    zx = np.array([1., -h/den, -shape*q]) / slope
    zu = np.array([h, -shape*beta*target_slope]) / slope
    a = np.vstack((zx, h*p.epsilon/den*zx + np.array([0., 1/den, 0.]), [0., 0., q]))
    b = np.vstack((zu, h*p.epsilon/den*zu, [0., beta*target_slope]))
    observation = np.array([[1., 0., -1.], [px, 0., pb]])
    if not np.isfinite(np.r_[a.ravel(), b.ravel(), observation.ravel()]).all():
        raise ArithmeticError('nonfinite implicit forward Jacobian')
    return a, b, observation, slope


@dataclass(frozen=True)
class Trace:
    problem_identity: str
    sources: tuple
    theta: np.ndarray
    states: np.ndarray
    predictions: np.ndarray
    loss: float
    jacobian: object
    initial_jacobian: object
    terminal_tangent: object
    minimum_root_slope: object
    maximum_root_residual: float
    identity: str


def trace_identity(trace):
    """Content consistency digest, not authentication against a forged Python object."""
    digest = hashlib.sha256(json.dumps((trace.problem_identity, trace.sources),
                                      separators=(',', ':')).encode())
    for name in ('theta', 'states', 'predictions', 'jacobian', 'initial_jacobian', 'terminal_tangent'):
        value = getattr(trace, name)
        digest.update(name.encode())
        if value is None:
            digest.update(b'none')
        else:
            if not isinstance(value, np.ndarray) or value.dtype != np.float64:
                raise ValueError('trace arrays must use canonical float64 storage')
            digest.update(str(value.shape).encode())
            digest.update(value.tobytes())
    for name in ('loss', 'minimum_root_slope', 'maximum_root_residual'):
        value = getattr(trace, name)
        digest.update((name + ('none' if value is None else float(value).hex())).encode())
    return digest.hexdigest()


def forward(task, theta, work, *, role='forward', linearize=False, initial_tangents=False):
    check_problem(task)
    theta = checked(theta, (3, 2), 'six shared affine parameters')
    if initial_tangents and not linearize:
        raise ValueError('initial tangents require a linearized forward')
    work.add(role, rollouts=1)
    state, states, predictions, jacobians, slopes = task.initial, [task.initial], [], [], []
    columns = 6 + (3 if initial_tangents else 0)
    tangent = np.zeros((3, columns))
    if initial_tangents:
        tangent[:, 6:] = np.eye(3)
    root_residual = 0.
    for item in task.inputs:
        row = np.r_[item, 1.]
        raw = row @ theta
        control = task.operator.raw_control(raw)
        work.add(role, step_calls=1)
        try:
            step = task.operator.step(state, control)
        except Exception:
            work.add(role, failed_steps=1)
            raise
        work.add(role, completed_steps=1, successful_step_root_evaluations=int(step.function_evaluations))
        state = step.after
        states.append(state)
        pair = step.observation.value[[2, 1]]
        predictions.append(pair @ task.head[:2] + task.head[2])
        root_residual = max(root_residual, abs(step.root_residual))
        if linearize:
            a, b, observation, slope = local_jacobians(task.operator, state, raw)
            forcing = np.zeros((2, columns))
            forcing[:, :6] = np.kron(row, np.eye(2))
            tangent = a @ tangent + b @ forcing
            jacobians.append(task.head[:2].T @ observation @ tangent)
            slopes.append(slope)
            work.add(role, tangent_steps=1, tangent_columns=columns, local_jacobians=1)
    predictions = checked(predictions, task.goals.shape, 'predictions')
    residual = predictions - task.goals
    loss = float(np.sum(residual * residual))
    if not math.isfinite(loss):
        raise ArithmeticError('nonfinite actual squared loss')
    jacobian = checked(jacobians, (*task.goals.shape, columns), 'forward sensitivities') if linearize else None
    check_problem(task)
    trace = Trace(task.identity, LOADED_SOURCES, theta, frozen(states), predictions, loss,
        frozen(jacobian[:, :, :6]) if linearize else None,
        frozen(jacobian[:, :, 6:]) if initial_tangents else None,
        frozen(tangent) if linearize else None, min(slopes) if slopes else None, root_residual, '')
    return replace(trace, identity=trace_identity(trace))


def nullspace(task, work, role):
    matrix = np.kron(task.retained_design, np.eye(2))
    if len(matrix) == 0:
        return np.eye(6), dict(retained_rank=0, free_parameters=6, singular_values=[])
    work.add(role, svd_calls=1)
    _, singular, vt = np.linalg.svd(matrix, full_matrices=len(matrix) < 6)
    threshold = np.finfo(float).eps * max(matrix.shape) * singular[0]
    rank = int(np.count_nonzero(singular > threshold))
    return vt[rank:].T, dict(retained_rank=rank, free_parameters=6-rank,
                            singular_values=singular.tolist())


def update(task, theta, trace, work, *, damping=.001, trust_radius=1.,
           armijo=.0001, max_halvings=16, min_improvement=1e-12, role='training'):
    """Stateless suggestion with task replay and a fixed-input action constraint.

    No retained trajectory is replayed here, and no shared model store is mutated.
    """
    check_problem(task)
    theta = checked(theta, (3, 2), 'current weights')
    if (not isinstance(trace, Trace) or trace.problem_identity != task.identity
            or trace.sources != LOADED_SOURCES or trace.jacobian is None
            or not np.array_equal(trace.theta, theta) or trace.identity != trace_identity(trace)):
        raise ValueError('stale, modified or missing forward tangent')
    if (not all(math.isfinite(v) and v > 0 for v in (damping, trust_radius, min_improvement))
            or not math.isfinite(armijo) or not 0 < armijo < 1
            or isinstance(max_halvings, bool) or not isinstance(max_halvings, int)
            or not 0 <= max_halvings <= 40):
        raise ValueError('finite positive damping/radius/decrease and valid line search required')
    basis, info = nullspace(task, work, role + '/linear_algebra')
    result = dict(accepted=False, reason='no_free_directions', theta=theta,
                  loss_before=trace.loss, loss_after=trace.loss, trials=[], **info)
    if basis.shape[1] == 0:
        return result
    residual = (trace.predictions - task.goals).ravel()
    jacobian = trace.jacobian.reshape(-1, 6) @ basis
    work.add(role + '/linear_algebra', svd_calls=1)
    singular = np.linalg.svd(jacobian, compute_uv=False)
    tolerance = np.finfo(float).eps * max(jacobian.shape) * singular[0]
    rank = int(np.count_nonzero(singular > tolerance))
    condition = float(singular[0] / singular[-1]) if rank == basis.shape[1] else None
    augmented = np.vstack((jacobian, math.sqrt(damping) * np.eye(basis.shape[1])))
    rhs = np.r_[-residual, np.zeros(basis.shape[1])]
    work.add(role + '/linear_algebra', least_squares_solves=1)
    direction, _, augmented_rank, augmented_singular = np.linalg.lstsq(augmented, rhs, rcond=None)
    gradient = jacobian.T @ residual
    delta = basis @ direction
    length = float(np.linalg.norm(delta))
    if not np.isfinite(delta).all() or not math.isfinite(length):
        raise ArithmeticError('nonfinite Gauss-Newton direction')
    if length > trust_radius:
        direction *= trust_radius / length
        delta = basis @ direction
    slope = float(2 * gradient @ direction)
    result.update(reason='no_descent', jacobian_rank=rank, jacobian_singular_values=singular.tolist(),
        jacobian_condition=condition, augmented_rank=int(augmented_rank),
        augmented_condition=float(augmented_singular[0]/augmented_singular[-1]),
        damping=float(damping), direction=frozen(delta.reshape(3, 2)), directional_derivative=slope,
        reduced_gradient_norm=float(np.linalg.norm(gradient)),
        retained_update_leakage=float(np.max(np.abs(task.retained_design @ delta.reshape(3, 2)), initial=0.)))
    if not math.isfinite(slope) or slope >= 0:
        return result
    if result['retained_update_leakage'] > 1e-10:
        raise ArithmeticError('retained-action nullspace is unresolved')
    for attempt in range(max_halvings + 1):
        alpha = 2. ** (-attempt)
        candidate = theta + alpha * delta.reshape(3, 2)
        try:
            actual = forward(task, candidate, work, role=role + '/candidate_replay')
        except (ValueError, ArithmeticError) as error:
            result['trials'].append(dict(alpha=alpha, accepted=False, reason=str(error)))
            continue
        required = max(min_improvement, 64*np.finfo(float).eps*max(1., trace.loss))
        accept = (actual.loss <= trace.loss + armijo*alpha*slope and trace.loss - actual.loss > required)
        result['trials'].append(dict(alpha=alpha, actual_loss=actual.loss, accepted=bool(accept)))
        if accept:
            result.update(accepted=True, reason='actual_free_run_decrease', theta=frozen(candidate),
                          loss_after=actual.loss, alpha=alpha)
            return result
    result['reason'] = 'no_acceptable_free_run_decrease'
    return result


def train(task, initial_theta, work, *, iterations=8, **options):
    if isinstance(iterations, bool) or not isinstance(iterations, int) or not 1 <= iterations <= 100:
        raise ValueError('iteration budget must be an integer in [1,100]')
    theta = checked(initial_theta, (3, 2), 'initial weights')
    history, initial_trace = [], None
    for _ in range(iterations):
        trace = forward(task, theta, work, role='training_linearization', linearize=True)
        if initial_trace is None:
            initial_trace = trace
        decision = update(task, theta, trace, work, **options)
        history.append(decision)
        if not decision['accepted']:
            break
        theta = decision['theta']
    final = forward(task, theta, work, role='final_replay')
    return dict(theta=theta, initial=initial_trace, final=final, history=history,
                accepted_updates=sum(row['accepted'] for row in history))


def json_value(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, dict):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    return value
