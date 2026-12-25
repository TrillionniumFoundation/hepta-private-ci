"""Known-next-margin affine edits without differentiating neuron trajectories."""
from dataclasses import dataclass
import math
from types import MappingProxyType
import numpy as np
from implicit import ImplicitLayer, checked, frozen


@dataclass(frozen=True)
class Targets:
    signature: str
    before: np.ndarray
    margins: np.ndarray
    desired_state: np.ndarray
    drive: np.ndarray


@dataclass(frozen=True)
class RidgeEdit:
    signature: str
    inputs: np.ndarray
    features: np.ndarray
    targets: Targets
    prior_theta: np.ndarray
    theta: np.ndarray
    parameters: object
    penalty: float
    drive_residual: np.ndarray
    irreducible_residual: np.ndarray
    feature_rank: int
    feature_singular_values: np.ndarray
    normal_equation_residual: np.ndarray


def target_drives(layer, before, margins):
    before = np.asarray(before, dtype=np.float64)
    if before.ndim != 3 or len(before) == 0:
        raise ValueError('nonempty batch of old states required')
    before = checked(before, (len(before), layer.width, 2), 'old states')
    margins = checked(margins, (len(before), layer.width), 'desired next margins')
    drives, desired = np.empty_like(margins), np.empty_like(before)
    for j, (cell, weight) in enumerate(zip(layer.cells, layer.risk_weights)):
        z = margins[:, j]+cell.boundary
        vn = (before[:, j, 1]+layer.h*cell.epsilon*z)/layer.denominator[j]
        for i in range(len(before)):
            c, p, _, _ = cell.channels(float(z[i]))
            drives[i, j] = ((z[i]-before[i, j, 0])/layer.h+cell.damping*z[i]+
                            cell.restoring*c+weight*p+vn[i])
        desired[:, j, 0], desired[:, j, 1] = z, vn
    if not np.all(np.isfinite(drives)) or not np.all(np.isfinite(desired)):
        raise ArithmeticError('inverse target drive exceeds floating-point range')
    return Targets(layer.signature(), before, margins, frozen(desired), frozen(drives))


def realize(layer, inputs, before, margins, prior_U, prior_bias, *, penalty):
    if not isinstance(layer, ImplicitLayer):
        raise TypeError('an ImplicitLayer is required')
    inputs = np.asarray(inputs, dtype=np.float64)
    if inputs.ndim != 2 or min(inputs.shape) <= 0:
        raise ValueError('nonempty matrix of anchor inputs required')
    inputs = checked(inputs, inputs.shape, 'anchor inputs')
    if not math.isfinite(penalty) or penalty <= 0:
        raise ValueError('finite strictly positive ridge penalty required')
    targets = target_drives(layer, before, margins)
    if len(targets.before) != len(inputs):
        raise ValueError('anchor counts disagree')
    prior_U = checked(prior_U, (layer.width, inputs.shape[1]), 'prior U')
    prior_bias = checked(prior_bias, (layer.width,), 'prior bias')
    features = np.column_stack((inputs, np.ones(len(inputs))))
    theta0 = np.vstack((prior_U.T, prior_bias))
    residual0 = targets.drive-features@theta0
    regularizer = math.sqrt(penalty)*np.eye(features.shape[1])
    delta = np.linalg.lstsq(np.vstack((features, regularizer)),
                           np.vstack((residual0, np.zeros_like(theta0))), rcond=None)[0]
    theta = theta0+delta
    residual = features@theta-targets.drive
    q, singular, _ = np.linalg.svd(features, full_matrices=False)
    rank = int(np.sum(singular > np.finfo(float).eps*max(features.shape)*singular[0]))
    irreducible = residual0-q[:, :rank]@(q[:, :rank].T@residual0)
    normal = features.T@residual+penalty*delta
    if not np.all(np.isfinite(theta)):
        raise ArithmeticError('ridge edit exceeds floating-point range')
    parameters = MappingProxyType(dict(U=frozen(theta[:-1].T), bias=frozen(theta[-1])))
    return RidgeEdit(layer.signature(), inputs, frozen(features), targets,
        frozen(theta0), frozen(theta), parameters, float(penalty), frozen(residual),
        frozen(irreducible), rank, frozen(singular), frozen(normal))

def verify_realization(layer, edit):
    if not isinstance(edit, RidgeEdit) or edit.signature != layer.signature():
        raise ValueError('edit belongs to a different implicit configuration')
    actual, residuals, bounds, energies = [], [], [], []
    evaluations = 0
    drive = edit.features@edit.theta
    factors = np.array([layer.h*c.epsilon/den for c, den in zip(layer.cells, layer.denominator)])
    for i in range(len(edit.inputs)):
        step = layer.step(edit.targets.before[i], drive[i])
        bound_x = (layer.h*np.abs(edit.drive_residual[i])+np.abs(step.root_residual))/layer.margin
        actual.append(step.after)
        residuals.append(step.root_residual)
        bounds.append(np.column_stack((bound_x, factors*bound_x)))
        energies.append(step.energy_after-step.energy_upper)
        evaluations += step.function_evaluations
    actual, bounds = np.array(actual), np.array(bounds)
    return dict(actual=frozen(actual), errors=frozen(np.abs(actual-edit.targets.desired_state)),
                bounds=frozen(bounds), root_residuals=frozen(residuals),
                energy_excess=frozen(energies), function_evaluations=evaluations)
