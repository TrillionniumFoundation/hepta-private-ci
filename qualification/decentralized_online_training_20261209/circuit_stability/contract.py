"""Exact necessary input checks and a sufficient common-gain certificate.

This research reference verifies declared rational inequalities. It does not
derive gains from a neural network, validate a live scheduler, or issue adoption.
"""
from fractions import Fraction as F
import hashlib
import json


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def exact(x):
    need(type(x) in (int, str, F), 'EXACT_RATIONAL_REQUIRED')
    return F(x)


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def common_gain_certificate(modes, weights, q, *, binding, max_update_gap,
                            max_message_delay):
    """Check G_s v <= q v for every frozen mode, including routing gain.

    A valid claim still requires independent evidence that the actual complete
    error recurrence is bounded by these gains and that fairness/delay hold.
    """
    need(type(weights) in (list, tuple) and 0 < len(weights) <= 64, 'WEIGHT_DIMENSION')
    v = tuple(exact(x) for x in weights)
    q = exact(q)
    need(all(x > 0 for x in v) and 0 <= q < 1, 'POSITIVE_WEIGHTS_STRICT_CONTRACTION')
    need(type(max_update_gap) is int and 1 <= max_update_gap <= 1024, 'UPDATE_GAP')
    need(type(max_message_delay) is int and 0 <= max_message_delay <= 1024, 'MESSAGE_DELAY')
    keys = {'circuit_definition_sha256', 'parameter_bundle_sha256',
            'route_policy_sha256', 'state_schema_sha256', 'gain_derivation_sha256'}
    need(type(binding) is dict and set(binding) == keys, 'BINDING_FIELDS')
    need(all(type(x) is str and len(x) == 64 and all(c in '0123456789abcdef' for c in x)
             for x in binding.values()), 'BINDING_SHA256')
    need(type(modes) in (list, tuple) and 1 <= len(modes) <= 256, 'MODE_COUNT')
    checked, ratios = [], []
    for mode in modes:
        need(type(mode) in (list, tuple) and len(mode) == len(v)
             and all(type(row) in (list, tuple) and len(row) == len(v) for row in mode),
             'GAIN_SHAPE')
        a = tuple(tuple(exact(x) for x in row) for row in mode)
        need(all(x >= 0 for row in a for x in row), 'NONNEGATIVE_ERROR_GAIN')
        r = tuple(sum((x*y for x, y in zip(row, v)), F(0)) / v[i]
                  for i, row in enumerate(a))
        need(all(x <= q for x in r), 'NO_DECLARED_COMMON_CONTRACTION')
        checked.append([[str(x) for x in row] for row in a])
        ratios.append([str(x) for x in r])
    payload = dict(schema='hepta.declared-common-circuit-gain.reference.v1',
        binding=dict(binding), gains=checked, coordinate_weights=[str(x) for x in v],
        q=str(q), max_update_gap=max_update_gap, max_message_delay=max_message_delay,
        contraction_block_steps=max_update_gap + max_message_delay,
        weighted_row_bounds=ratios, rational_inequalities_verified=True,
        native_gain_derivation_verified=False, live_schedule_verified=False,
        routing_included_in_gain_is_a_required_assumption=True,
        numerical_stability_is_not_task_utility=True, deployment_authorized=False)
    return {**payload, 'certificate_sha256': digest(payload)}


def block_error_bound(q, initial_window_error, disturbance, block_count):
    """Bound only the envelope recurrence; there are no model or scheduler calls.

    At t=k*(B+D), max_{t-D <= s <= t} ||e_s||_v is bounded by this value
    under the complete declared recurrence, B-fairness and D-bounded delays.
    """
    q, initial, eps = map(exact, (q, initial_window_error, disturbance))
    need(0 <= q < 1 and initial >= 0 and eps >= 0, 'ERROR_BOUND_DOMAIN')
    need(type(block_count) is int and 0 <= block_count <= 4096, 'BLOCK_COUNT')
    floor = eps / (1-q)
    return floor + q**block_count * max(F(0), initial-floor)


def weighted_max(x, weights):
    need(len(x) == len(weights) > 0, 'NORM_SHAPE')
    x, weights = tuple(map(exact, x)), tuple(map(exact, weights))
    need(all(v > 0 for v in weights), 'POSITIVE_NORM_WEIGHTS')
    return max(abs(a)/v for a, v in zip(x, weights))
