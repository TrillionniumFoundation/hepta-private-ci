"""Task-to-pair projection for one fixed-head moving-implicit cell; no VJPs."""
from dataclasses import dataclass
import inspect
import math
from pathlib import Path
import sys

import numpy as np

BASE = Path(__file__).resolve().parents[1]
LEGACY = BASE / 'fixed_upper_moving_implicit_edit_20261222'
sys.path.insert(0, str(LEGACY))
from edit import TargetPlan, prepare_targets
from implicit import MovingImplicit, checked, frozen

if (Path(inspect.getfile(prepare_targets)).resolve() != LEGACY / 'edit.py'
        or Path(inspect.getfile(MovingImplicit)).resolve() != LEGACY / 'implicit.py'):
    raise ImportError('conflicting legacy module; use an isolated process')


@dataclass(frozen=True)
class SupervisedTarget:
    operator_signature: str
    head: np.ndarray
    goals: np.ndarray
    current_pairs: np.ndarray
    pair_direction: np.ndarray
    irreducible_output_residual: np.ndarray
    singular_values: np.ndarray
    numerical_rank: int
    scale: float
    squared_loss_before: float
    squared_loss_target: float
    projection_decrease: float
    reachability_attempts: int
    plan: TargetPlan


def plan_targets(operator, before, current_pairs, head, goals, *,
                 reachability='projected', pair_radius=0.25, max_halvings=24,
                 residual_tolerance=1e-10):
    """Head rows are margin, Risk, intercept; the objective is squared error.

    Current pairs must come from the caller's actual forward pass. An editor
    must re-evaluate the task after fitting and before accepting new weights.
    """
    if not isinstance(operator, MovingImplicit):
        raise ValueError('qualified moving-implicit operator required')
    before = np.asarray(before, dtype=float)
    if before.ndim != 2 or before.shape[1:] != (3,) or len(before) == 0:
        raise ValueError('nonempty (samples,3) old states required')
    before = checked(before, before.shape, 'old states')
    pairs = checked(current_pairs, (len(before), 2), 'current margin/Risk pairs')
    head = np.asarray(head, dtype=float)
    if head.ndim != 2 or head.shape[0] != 3 or head.shape[1] == 0:
        raise ValueError('head requires shape (3, task_outputs)')
    head = checked(head, head.shape, 'fixed affine head')
    goals = checked(goals, (len(before), head.shape[1]), 'external task targets')
    if reachability not in ('exact', 'projected'):
        raise ValueError('reachability must be exact or projected')
    if not math.isfinite(pair_radius) or pair_radius <= 0:
        raise ValueError('positive finite pair trust radius required')
    if not math.isfinite(residual_tolerance) or residual_tolerance <= 0:
        raise ValueError('positive finite residual tolerance required')
    if isinstance(max_halvings, bool) or not isinstance(max_halvings, int) or not 0 <= max_halvings <= 60:
        raise ValueError('max_halvings must be an integer in [0,60]')
    prepare_targets(operator, before, pairs)
    prediction = pairs @ head[:2] + head[2]
    residual = goals - prediction
    if not np.all(np.isfinite(residual)):
        raise ArithmeticError('nonfinite task residual')
    direction, _, rank, singular = np.linalg.lstsq(head[:2].T, residual.T, rcond=None)
    direction = direction.T
    projected = direction @ head[:2]
    irreducible = residual - projected
    if not np.all(np.isfinite(direction)) or not np.all(np.isfinite(projected)):
        raise ArithmeticError('nonfinite output inverse')
    residual_scale = max(1., float(np.linalg.norm(residual)))
    if reachability == 'exact' and np.linalg.norm(irreducible) > residual_tolerance * residual_scale:
        raise ValueError('external target lies outside the fixed head output range')
    projected_energy = float(np.sum(projected * projected))
    initial_loss = float(np.sum(residual * residual))
    if not math.isfinite(initial_loss) or not math.isfinite(projected_energy):
        raise ArithmeticError('squared output loss overflows')
    if projected_energy <= residual_tolerance**2 * max(1., initial_loss):
        raise ValueError('no resolved task improvement in the fixed head range')
    orthogonality = float(np.linalg.norm(irreducible @ head[:2].T))
    if orthogonality > 32 * residual_tolerance * max(1., np.linalg.norm(residual) * np.linalg.norm(head[:2])):
        raise ArithmeticError('output projection normal residual is unresolved')
    maximum = float(np.max(np.linalg.norm(direction, axis=1)))
    if not math.isfinite(maximum) or maximum <= 0:
        raise ArithmeticError('pair direction has no resolved finite norm')
    scale = min(1., pair_radius / maximum)
    last_rejection = 'no trial attempted'
    for attempt in range(max_halvings + 1):
        target_pairs = pairs + scale * direction
        try:
            plan = prepare_targets(operator, before, target_pairs)
        except (ValueError, ArithmeticError) as error:
            last_rejection = str(error)
            scale *= .5
            continue
        target_residual = goals - (target_pairs @ head[:2] + head[2])
        target_loss = float(np.sum(target_residual * target_residual))
        predicted_decrease = scale * (2 - scale) * projected_energy
        rounding = 128 * np.finfo(float).eps * max(1., initial_loss, target_loss)
        if (not math.isfinite(target_loss) or initial_loss - target_loss <= rounding
                or abs(initial_loss - target_loss - predicted_decrease) > rounding):
            raise ArithmeticError('positive projected task decrease unresolved in floating point')
        return SupervisedTarget(operator.signature(), head, goals, pairs,
            frozen(direction), frozen(irreducible), frozen(singular), int(rank),
            float(scale), initial_loss, target_loss, predicted_decrease,
            attempt + 1, plan)
    raise ValueError('no reachable task-directed target within the trial budget: ' + last_rejection)
