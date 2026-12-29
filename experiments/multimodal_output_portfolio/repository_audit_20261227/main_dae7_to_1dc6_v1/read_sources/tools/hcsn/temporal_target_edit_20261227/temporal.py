"""Finite-horizon task targets for one moving-implicit cell and a fixed head."""
from dataclasses import dataclass
import hashlib
import inspect
import math
from pathlib import Path
import sys

import numpy as np

BASE = Path(__file__).resolve().parents[1]
EDITOR = BASE / 'sequential_preserved_edit_20261227'
sys.path.insert(0, str(EDITOR))
import preserved
from preserved import (AtomicEditor, Evaluation, MovingImplicit, design, frozen,
                       prepare_targets, rollout)
from implicit import checked

if Path(inspect.getfile(preserved)).resolve() != EDITOR / 'preserved.py':
    raise ImportError('conflicting preserved module; use an isolated process')


def source_manifest():
    own = Path(__file__).resolve()
    return (*preserved.source_manifest(),
            (str(own.relative_to(BASE)), hashlib.sha256(own.read_bytes()).hexdigest()))


LOADED_SOURCES = source_manifest()


@dataclass(frozen=True)
class TemporalTarget:
    signature: str
    sources: tuple
    feature_version: str
    feature_fn: object
    prior_theta: np.ndarray
    initial: np.ndarray
    inputs: np.ndarray
    head: np.ndarray
    goals: np.ndarray
    mask: tuple
    current: object
    pair_direction: np.ndarray
    irreducible_output_residual: np.ndarray
    numerical_rank: int
    scale: float
    attempts: int
    squared_loss_before: float
    squared_loss_target: float
    projection_decrease: float
    before: np.ndarray
    states: np.ndarray
    desired_pairs: np.ndarray
    features: np.ndarray
    raw_targets: np.ndarray


def features_at(feature_fn, item, state, width):
    value = item if feature_fn is None else feature_fn(frozen(item), state)
    return design(np.asarray(value)[None, :], width)[0, :-1]


def squared_loss(pairs, head, goals, mask):
    residual = (np.asarray(pairs) @ head[:2] + head[2] - goals)[np.asarray(mask)]
    value = float(np.sum(residual * residual))
    if not math.isfinite(value):
        raise ArithmeticError('masked task loss is nonfinite')
    return value


def plan_targets(operator, theta, inputs, initial, head, goals, *, feature_version,
                 mask=None, feature_fn=None, reachability='projected', pair_radius=.25,
                 max_halvings=24, residual_tolerance=1e-10):
    """Read external output targets and plan one complete causal trajectory.

    mask is a nonempty boolean selection of time steps. Unselected pairs stay
    at their current values, a sufficient restriction rather than a terminal
    control optimizer. feature_fn(input_row, old_state) must be deterministic.
    """
    if not isinstance(operator, MovingImplicit):
        raise ValueError('MovingImplicit operator required')
    if not isinstance(feature_version, str) or not feature_version:
        raise ValueError('nonempty caller-owned feature version required')
    if feature_fn is not None and not callable(feature_fn):
        raise ValueError('feature_fn must be callable or None')
    if source_manifest() != LOADED_SOURCES:
        raise ValueError('loaded temporal or dependency source changed')
    theta, inputs = np.asarray(theta, dtype=float), np.asarray(inputs, dtype=float)
    if theta.ndim != 2 or theta.shape[1] != 2 or len(theta) < 1:
        raise ValueError('two-channel affine weights required')
    if inputs.ndim != 2 or len(inputs) == 0:
        raise ValueError('nonempty time-by-input matrix required')
    theta, inputs = checked(theta, theta.shape, 'prior weights'), checked(inputs, inputs.shape, 'inputs')
    initial = operator.state(initial)
    head = np.asarray(head, dtype=float)
    if head.ndim != 2 or head.shape[0] != 3 or head.shape[1] == 0:
        raise ValueError('head rows must be margin, Risk, intercept')
    head = checked(head, head.shape, 'head')
    goals = checked(goals, (len(inputs), head.shape[1]), 'external output targets')
    mask = np.ones(len(inputs), dtype=bool) if mask is None else np.asarray(mask)
    if mask.dtype != np.bool_ or mask.shape != (len(inputs),) or not np.any(mask):
        raise ValueError('nonempty boolean time mask required')
    mask = tuple(bool(value) for value in mask)
    if reachability not in ('exact', 'projected'):
        raise ValueError('reachability must be exact or projected')
    if not all(math.isfinite(v) and v > 0 for v in (pair_radius, residual_tolerance)):
        raise ValueError('positive finite radius and residual tolerance required')
    if (isinstance(max_halvings, bool) or not isinstance(max_halvings, int)
            or not 0 <= max_halvings <= 60):
        raise ValueError('max_halvings must be an integer in [0,60]')
    current = rollout(operator, theta, inputs, initial, feature_fn)
    prepare_targets(operator, current.states[:-1], current.pairs)
    residual = np.where(np.asarray(mask)[:, None],
                        goals - (current.pairs @ head[:2] + head[2]), 0.)
    if not np.all(np.isfinite(residual)):
        raise ArithmeticError('nonfinite task residual')
    direction, _, rank, _ = np.linalg.lstsq(head[:2].T, residual.T, rcond=None)
    direction = direction.T
    projected, irreducible = direction @ head[:2], residual - direction @ head[:2]
    initial_loss = squared_loss(current.pairs, head, goals, mask)
    energy = float(np.sum(projected * projected))
    scale_residual = max(1., math.sqrt(initial_loss))
    if reachability == 'exact' and np.linalg.norm(irreducible) > residual_tolerance * scale_residual:
        raise ValueError('external target lies outside the fixed head output range')
    if not math.isfinite(energy) or not np.all(np.isfinite(direction)):
        raise ArithmeticError('nonfinite projected direction')
    if energy <= residual_tolerance**2 * max(1., initial_loss):
        raise ValueError('no resolved task improvement in the fixed head range')
    normal = np.linalg.norm(irreducible @ head[:2].T)
    if normal > 32 * residual_tolerance * max(1., scale_residual * np.linalg.norm(head[:2])):
        raise ArithmeticError('output projection normal residual is unresolved')
    maximum = float(np.max(np.linalg.norm(direction, axis=1)))
    if not math.isfinite(maximum) or maximum <= 0:
        raise ArithmeticError('unresolved pair direction norm')
    scale, last_rejection = min(1., pair_radius / maximum), 'no trial attempted'
    for attempt in range(max_halvings + 1):
        pairs = current.pairs + scale * direction
        state, states, old, features, raw = initial, [initial], [], [], []
        try:
            for item, pair in zip(inputs, pairs):
                features.append(features_at(feature_fn, item, state, len(theta)))
                step = prepare_targets(operator, state[None, :], pair[None, :])
                old.append(state)
                state = step.desired_state[0]
                states.append(state)
                raw.append(step.raw_targets[0])
        except (ValueError, ArithmeticError) as error:
            last_rejection = str(error)
            scale *= .5
            continue
        target_loss = squared_loss(pairs, head, goals, mask)
        decrease = scale * (2 - scale) * energy
        rounding = 128 * np.finfo(float).eps * max(1., initial_loss, target_loss)
        if initial_loss - target_loss <= rounding or abs(initial_loss - target_loss - decrease) > rounding:
            raise ArithmeticError('positive temporal projection decrease unresolved')
        if source_manifest() != LOADED_SOURCES:
            raise ValueError('source changed during temporal planning')
        return TemporalTarget(operator.signature(), LOADED_SOURCES, feature_version, feature_fn,
            theta, initial, inputs, head, goals, mask, current, frozen(direction),
            frozen(irreducible), int(rank), float(scale), attempt + 1,
            initial_loss, target_loss, decrease, frozen(old), frozen(states),
            frozen(pairs), frozen(features), frozen(raw))
    raise ValueError('no causal reachable trajectory within trial budget: ' + last_rejection)


def check_target(operator, target, feature_version):
    if not isinstance(target, TemporalTarget):
        raise ValueError('TemporalTarget required')
    if (target.sources != LOADED_SOURCES or source_manifest() != LOADED_SOURCES
            or target.signature != operator.signature()
            or target.feature_version != feature_version):
        raise ValueError('changed source, operator or feature contract')


def propose(editor, target, *, feature_version, **options):
    """Use planned OLD states/features; shared-weight range checks can reject."""
    if not isinstance(editor, AtomicEditor):
        raise ValueError('AtomicEditor required')
    check_target(editor.operator, target, feature_version)
    if not np.array_equal(editor.state.theta, target.prior_theta):
        raise ValueError('temporal target has stale prior weights')
    rebuilt = np.asarray([features_at(target.feature_fn, item, state, len(target.prior_theta))
                          for item, state in zip(target.inputs, target.before)])
    if not np.array_equal(rebuilt, target.features):
        raise ValueError('planned feature function changed')
    candidate = editor.propose(target.features, target.before, target.desired_pairs,
                               feature_version=feature_version, **options)
    if not np.array_equal(candidate.base.theta, target.prior_theta):
        raise ValueError('prior weights changed while proposing temporal edit')
    return candidate


def make_evaluator(operator, target, retained_inputs, retained_initial, *, feature_version):
    """Always replay the real task and retained recurrence from their starts."""
    check_target(operator, target, feature_version)
    retained_inputs = np.asarray(retained_inputs, dtype=float)
    if retained_inputs.ndim != 2 or len(retained_inputs) == 0:
        raise ValueError('nonempty retained input sequence required')
    retained_inputs = checked(retained_inputs, retained_inputs.shape, 'retained inputs')
    retained_initial = operator.state(retained_initial)
    def evaluate(theta):
        check_target(operator, target, feature_version)
        task = rollout(operator, theta, target.inputs, target.initial, target.feature_fn)
        if np.array_equal(theta, target.prior_theta) and not np.array_equal(task.designs, target.current.designs):
            raise ValueError('baseline feature function changed after planning')
        retained = rollout(operator, theta, retained_inputs, retained_initial, target.feature_fn)
        return Evaluation(squared_loss(task.pairs, target.head, target.goals, target.mask),
                          retained.states, task.steps + retained.steps)
    return evaluate
