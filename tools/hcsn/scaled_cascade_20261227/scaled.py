"""Layer-scaled incremental bounds for the frozen finite moving cascade."""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import inspect
import math
from pathlib import Path
import sys

import numpy as np

BASE = Path(__file__).resolve().parents[1]
LEGACY = BASE / 'moving_contraction_20261227'
sys.path.insert(0, str(LEGACY))
from contraction import DirectTargetPhase, assess, cascade_bound, rational
from network import MovingNetwork
from fixed_upper import FixedUpperModel

if (Path(inspect.getfile(assess)).resolve() != LEGACY / 'contraction.py'
        or Path(inspect.getfile(MovingNetwork)).resolve()
        != BASE / 'fixed_upper_moving_network_20261222/network.py'):
    raise ImportError('conflicting contraction or network module; use an isolated process')

PROFILE = 'hepta.hcsn.fixed-H.layer-scaled-finite-cascade.v1'


def source_manifest():
    paths = [Path(__file__).resolve(), LEGACY / 'contraction.py',
        BASE / 'fixed_upper_moving_network_20261222/network.py',
        BASE / 'fixed_upper_moving_network_20261222/direct_target.py',
        BASE / 'fixed_upper_moving_phase_20261222/moving.py',
        BASE / 'fixed_upper_geometry_20261222/geometry.py',
        BASE / 'fixed_upper_cost_20261222/fixed_upper.py']
    return tuple((str(p.relative_to(BASE)), hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths)


LOADED_SOURCES = source_manifest()


def scaled_factors(cell_factor, coupling, *, eta=None, weights=None):
    """Exact rational row inequalities; no floating-point acceptance tolerance."""
    q = rational(cell_factor)
    coupling = tuple(rational(c) for c in coupling)
    eta = (1 - q) / 2 if eta is None else rational(eta)
    if not 0 <= q < 1 or not 0 < eta < 1 - q or any(c < 0 for c in coupling):
        raise ValueError('contractive cell, nonnegative couplings and eta in (0,1-q) required')
    if weights is None:
        values = [F(1)]
        for c in coupling:
            values.append(values[-1] * (min(F(1), eta / c) if c else F(1)))
        weights = tuple(values)
    else:
        weights = tuple(rational(w) for w in weights)
    if len(weights) != len(coupling) + 1 or any(w <= 0 for w in weights):
        raise ValueError('one strictly positive rational weight per layer required')
    scaled = tuple(c * weights[l + 1] / weights[l] for l, c in enumerate(coupling))
    if any(value > eta for value in scaled):
        raise ValueError('layer weights violate the exact coupling inequalities')
    factor = q + max(scaled, default=F(0))
    return dict(cell_factor=q, eta=eta, coupling=coupling, weights=weights,
                scaled_coupling=scaled, factor=factor, condition=max(weights) / min(weights))


def numerical_weights(weights):
    """Reject scales that cannot support positive finite binary64 primal/dual norms."""
    try:
        values = np.asarray([float(w) for w in weights])
        inverse = np.asarray([float(1 / w) for w in weights])
        condition = float(max(weights) / min(weights))
    except (OverflowError, ZeroDivisionError) as error:
        raise ValueError('layer norm scaling exceeds binary64 range') from error
    if (not np.all(np.isfinite(values)) or not np.all(np.isfinite(inverse))
            or np.any(values <= 0) or np.any(inverse <= 0) or not math.isfinite(condition)):
        raise ValueError('layer norm scaling underflows or exceeds binary64 range')
    return values


@dataclass(frozen=True)
class Bound:
    profile: str
    sources: tuple
    network_signature: str
    parameter_signature: str
    sizes: tuple
    cell_factor: F
    eta: F
    coupling: tuple
    weights: tuple
    scaled_coupling: tuple
    factor: F
    condition: F
    metric: tuple
    boundary_weight: F
    original_factor: F


def check_network(network):
    if (type(network) is not MovingNetwork or type(network.phase) is not DirectTargetPhase
            or type(network.phase.model) is not FixedUpperModel):
        raise ValueError('frozen finite old-state MovingNetwork topology and phase required')
    if source_manifest() != LOADED_SOURCES:
        raise ValueError('loaded scaled-cascade or dependency source changed')


def validate_configuration(network, parameters, *, eta=None, weights=None):
    """Bind fixed weights/clock to a proved norm; changing parameters requires revalidation."""
    check_network(network)
    parameters = network.parameters(parameters)
    phase = assess(network.phase)
    if not phase['continuous_full_pass'] or not phase['full_cell_pass']:
        raise ValueError('the inherited continuous and discrete cell conditions must pass')
    original = cascade_bound(network.phase, phase, parameters)
    result = scaled_factors(phase['cell_factor'], original['coupling'], eta=eta, weights=weights)
    numerical_weights(result['weights'])
    return Bound(PROFILE, LOADED_SOURCES, network.signature(),
        network.parameter_signature(parameters), network.sizes, **result,
        metric=tuple(tuple(row) for row in phase['metric']),
        boundary_weight=phase['boundary_weight'], original_factor=original['factor'])


def check_bound(network, parameters, bound):
    check_network(network)
    parameters = network.parameters(parameters)
    if (not isinstance(bound, Bound) or bound.profile != PROFILE or bound.sources != LOADED_SOURCES
            or bound.network_signature != network.signature()
            or bound.parameter_signature != network.parameter_signature(parameters)):
        raise ValueError('scaled bound belongs to different source, configuration or parameters')
    return parameters


def run_validated(network, parameters, bound, initial, inputs):
    parameters = check_bound(network, parameters, bound)
    return network.run(initial, inputs, parameters)


def vjp_validated(network, sequence, bound, *, outputs=None, terminal=None):
    check_bound(network, sequence.parameters, bound)
    return network.vjp(sequence, outputs=outputs, terminal=terminal)


def state_norm(value, bound, *, weighted=True, dual=False):
    """Numerical norm diagnostic, with explicit overflow/zero-underflow rejection.

    The primal is max over cells of w_l*(||dx,dv||_M+s*|db|).
    The dual is sum over cells of max(||gx,gv||_(M^-1),|gb|/s)/w_l.
    """
    if len(value) != len(bound.sizes):
        raise ValueError('one state/cotangent array per layer required')
    weights = numerical_weights(bound.weights) if weighted else np.ones(len(bound.sizes))
    transform = np.linalg.cholesky(np.asarray(bound.metric, dtype=float)).T
    if dual:
        transform = np.linalg.inv(transform).T
    boundary_weight = float(bound.boundary_weight)
    terms = []
    for layer, (array, count) in enumerate(zip(value, bound.sizes)):
        array = np.asarray(array, dtype=float)
        if array.shape != (count, 3) or not np.all(np.isfinite(array)):
            raise ValueError('finite cell state/cotangent rows required')
        for row in array:
            xy = transform @ row[:2]
            phase = float(np.hypot(xy[0], xy[1]))
            cell = (max(phase, abs(row[2]) / boundary_weight) if dual else
                    phase + boundary_weight * abs(row[2]))
            result = cell / weights[layer] if dual else cell * weights[layer]
            if not math.isfinite(result) or (np.any(row != 0) and result == 0):
                raise ArithmeticError('norm diagnostic overflow or zero underflow')
            terms.append(result)
    result = math.fsum(terms) if dual else max(terms)
    if not math.isfinite(result):
        raise ArithmeticError('norm diagnostic exceeds binary64 range')
    return result
