"""Opposed Call/Risk polarity in the source-bound HX renewal model.

The old model and its frozen results are unchanged.  The normalized equity
channel c lowers the boundary readout, while discounted hit p raises it.
This defines a new neural model, not a financial moving-boundary solution.
"""
import hashlib
import importlib.util
import math
from pathlib import Path

import numpy as np

BASE_SHA256 = '8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49'
BASE_PATH = Path(__file__).resolve().parents[1] / 'hx_renewal_20261229/model.py'
if hashlib.sha256(BASE_PATH.read_bytes()).hexdigest() != BASE_SHA256:
    raise ImportError('renewal source differs from the qualified source')
_spec = importlib.util.spec_from_file_location('hx_opposed_source_bound_renewal', BASE_PATH)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)


def frozen_step(state, channels, dt):
    """Solve a_dot=.5-(.5+h)a, b_dot=.75[(3-3c+9p)/16+.25ha-b].

    Channels retain their original order and meaning: (E/(E+b_fin), G, F).
    c is complemented internally and the returned derivative is with
    respect to the original c.  Events remain expected counts, not spikes.
    """
    original = np.asarray(channels, dtype=float)
    if original.shape != (3,):
        raise ValueError('expected channels shape (3,)')
    if not np.isfinite(original).all() or np.any(original < 0) or np.any(original > 1):
        raise ValueError('original channels must be finite and in [0,1]')
    transformed = original.copy()
    transformed[0] = 1-original[0]
    result = base.frozen_step(state, transformed, dt)
    result['channel_jacobian'] = result['channel_jacobian'] * np.array([-1., 1., 1.])
    return result


def sequence(theta, distances, durations, initial=(.5, .5)):
    """Actual HX features and total shared-parameter sequence derivatives."""
    xs, dts = np.asarray(distances, dtype=float), np.asarray(durations, dtype=float)
    if xs.ndim != 1 or len(xs) == 0 or xs.shape != dts.shape:
        raise ValueError('nonempty equally sized distance and duration vectors required')
    state = np.asarray(initial, dtype=float)
    sensitivity = np.zeros((2, 10))
    event_sensitivity = np.zeros(10)
    states, counts, feature_values = [], [], []
    for x, dt in zip(xs, dts):
        feature = base.features(theta, float(x))
        step = frozen_step(state, feature['channels'], float(dt))
        total = (step['state_jacobian'] @ sensitivity
                 + step['channel_jacobian'] @ feature['channel_jacobian'])
        sensitivity = total[:2]
        event_sensitivity += total[2]
        state = step['state']
        states.append(state)
        counts.append(step['events'])
        feature_values.append(feature['channels'])
    return dict(value=np.r_[state, math.fsum(counts)],
                jacobian=np.vstack([sensitivity, event_sensitivity]),
                states=np.asarray(states), events=np.asarray(counts),
                channels=np.asarray(feature_values), columns=base.COLUMNS)
