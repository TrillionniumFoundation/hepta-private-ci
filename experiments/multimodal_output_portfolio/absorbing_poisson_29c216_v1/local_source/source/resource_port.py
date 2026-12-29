"""Original selected-path integer ledger -> explicitly new intensity budget.

No hardware timing/calibration is asserted.  The old functions are byte-for-
byte dependencies; the new embedding checks every original resource axis.
"""
from fractions import Fraction as F
import hashlib
import json
import modal_path_budget as old
from modal_recording import KEYS


def budget(k=4):
    if type(k) is not int or k != 4:
        raise ValueError('Fixed four text slots; no input-selection change')
    prefix, limits = old.prefix(k), old.fixed_limits(k)
    controller, finish = old.controller(), old.finish()
    actual_view = {'limits': limits, 'reserved': prefix, 'failed': False,
        'scope': 'selected-path allowance after actually executed common prefix',
        'offline_counterfactual_enumeration_is_accounted_separately': True}
    identity = hashlib.sha256(json.dumps(actual_view, sort_keys=True, separators=(',', ':'),
                                        ensure_ascii=True, allow_nan=False).encode()).hexdigest()
    remaining = {key: limits[key]-prefix[key]-controller[key]-finish[key] for key in KEYS}
    if any(type(v) is not int or v < 0 for v in remaining.values()):
        raise ValueError('Original positive resource allowances after common and closing work')
    details, ks, caps = [], [], []
    for m in range(4):
        work = old.branch(m, k)
        forbidden = tuple(key for key in KEYS if remaining[key] == 0 and work[key] > 0)
        ratios = {key: F(work[key], remaining[key]) for key in KEYS if remaining[key] > 0}
        # A disabled action has u=0. k=1 is merely a harmless positive QP
        # coefficient for its identically zero coordinate, never a bypass.
        cap = F(0) if forbidden else F(1)
        price = max(ratios.values(), default=F(0)) if not forbidden else F(1)
        if cap and price <= 0:
            raise ValueError('Every active branch must consume a declared original resource')
        ks.append(price); caps.append(cap)
        details.append({'modality': m, 'work': work, 'ratios': ratios,
                        'forbidden_zero_remaining_axes': forbidden, 'rate_upper': cap, 'k': price})
    return {'original_view': actual_view, 'original_budget_prefix_identity': identity,
        'controller': controller, 'finish': finish, 'remaining': remaining,
        'details': tuple(details), 'k': tuple(ks), 'u': tuple(caps), 'B': F(1),
        'clock_time_unit': 'new dimensionless opportunity time, not wall seconds',
        'resource_scope': 'new per-opportunity intensity bound plus original single-selected-path ledger',
        'calibrated_GPU_or_CPU_rate': False, 'concurrent_hardware_scheduler': False,
        'r_is_not_a_probability_vector': True, 'old_budget_and_prices_not_changed': True}
