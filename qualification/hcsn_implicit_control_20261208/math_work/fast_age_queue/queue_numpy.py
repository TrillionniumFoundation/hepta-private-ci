"""Pure NumPy queue algebra qualification, independent of Torch forward."""
import math
import numpy as np


def compare(hits, ages, discount=.5, delay=.1, include_negative_control=True):
    hits = np.asarray(hits)
    if (hits.ndim < 2 or not np.isfinite(hits).all() or np.min(hits) < 0
            or ages < 1 or discount <= 0 or delay <= 0):
        raise ValueError('Finite nonnegative time-by-state hits and a positive queue contract required')
    dtype = hits.dtype
    dt = delay/ages
    remaining = (np.arange(ages, dtype=dtype)+dtype.type(.5))*dtype.type(dt)
    wait = np.exp(-dtype.type(discount)*remaining)
    advance = dtype.type(math.exp(discount*dt))
    dense = np.zeros((*hits.shape[1:], ages), dtype=dtype)
    zero = np.zeros(hits.shape[1:], dtype=dtype)
    queue = [zero]*ages
    mass, weighted, unrebased_weighted = zero.copy(), zero.copy(), zero.copy()
    maximum_mass_error = maximum_weighted_error = maximum_release_error = 0.
    maximum_rebase_mass_error = maximum_rebase_weighted_error = 0.
    maximum_unrebased_error = 0.
    first_unrebased_exceeds_1e3 = first_unrebased_nonfinite = None
    for index, hit in enumerate(hits):
        slot = index % ages
        release = queue[slot]
        expected_release = zero if index < ages else hits[index-ages]
        maximum_release_error = max(maximum_release_error, float(np.max(abs(release-expected_release))))
        dense = np.concatenate((dense[...,1:],hit[...,None]),axis=-1)
        queue[slot] = hit
        mass = mass-release+hit
        weighted = advance*(weighted-wait[0]*release)+wait[-1]*hit
        if include_negative_control and first_unrebased_nonfinite is None:
            with np.errstate(over='ignore',invalid='ignore'):
                unrebased_weighted = advance*(unrebased_weighted-wait[0]*release)+wait[-1]*hit
        if (index+1) % ages == 0:
            rebased = np.stack(queue, axis=-1)
            fresh_mass = rebased.sum(-1)
            fresh_weighted = (rebased*wait).sum(-1)
            maximum_rebase_mass_error = max(maximum_rebase_mass_error,float(np.max(abs(mass-fresh_mass))))
            maximum_rebase_weighted_error = max(maximum_rebase_weighted_error,float(np.max(abs(weighted-fresh_weighted))))
            mass, weighted = fresh_mass, fresh_weighted
        actual_mass, actual_weighted = dense.sum(-1), (dense*wait).sum(-1)
        maximum_mass_error = max(maximum_mass_error, float(np.max(abs(mass-actual_mass))))
        maximum_weighted_error = max(maximum_weighted_error, float(np.max(abs(weighted-actual_weighted))))
        if include_negative_control:
            if not np.isfinite(unrebased_weighted).all():
                if first_unrebased_nonfinite is None:
                    first_unrebased_nonfinite = index+1
            else:
                error = float(np.max(abs(unrebased_weighted-actual_weighted)))
                maximum_unrebased_error = max(maximum_unrebased_error,error)
                if error > 1e-3 and first_unrebased_exceeds_1e3 is None:
                    first_unrebased_exceeds_1e3 = index+1
    pointer = len(hits) % ages
    final_queue = np.stack(queue[pointer:]+queue[:pointer],axis=-1)
    # Geometric defect of the STORED floating constants, evaluated in fp64.
    defect = (float(np.max(abs(float(advance)*wait[1:].astype(float)-wait[:-1].astype(float))))
              if ages > 1 else 0.)
    return {'ages': ages, 'steps': len(hits), 'dtype': str(dtype),
        'maximum_mass_error': maximum_mass_error,
        'maximum_weighted_error': maximum_weighted_error,
        'maximum_release_error': maximum_release_error,
        'final_fifo_exact_error': float(np.max(abs(final_queue-dense))),
        'maximum_rebase_mass_discrepancy': maximum_rebase_mass_error,
        'maximum_rebase_weighted_discrepancy': maximum_rebase_weighted_error,
        'stored_wait_geometric_defect': defect,
        'one_period_exact_amplification': math.exp(discount*delay),
        'final_dense_mass_maximum': float(actual_mass.max()),
        'unrebased_maximum_finite_error': maximum_unrebased_error,
        'unrebased_first_error_above_1e_minus3_step': first_unrebased_exceeds_1e3,
        'unrebased_first_nonfinite_step': first_unrebased_nonfinite}
