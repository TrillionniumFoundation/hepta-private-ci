"""Exact arithmetic for a predeclared RN32-storage guard; zero model calls."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def derive():
    s = F(35994432251, 8589934592)
    u64, u32 = F(1, 2**53), F(1, 2**24)
    eta64, eta32 = F(1, 2**1075), F(1, 2**150)
    gamma = lambda n: n*u64/(1-n*u64)
    row_l1_before_storage = (1+u64)*(s+7)+49*eta64
    storage_pair = 2*u32*row_l1_before_storage+98*eta32
    f64_intermediate = 4*gamma(50)*(1+u32)*row_l1_before_storage+4*u64*(s+8)+8192*F(1, 2**1022)
    f64_bound = gamma(512)*(8*s+64)+8192*F(1, 2**1022)
    guard, tolerance = F(1, 2**18), F(1, 2**40)
    assert f64_bound >= f64_intermediate
    assert guard > storage_pair+f64_bound+tolerance
    return {
        'schema': 'wsp-rn32-read-f64-guard-derivation-v1',
        'parent_max_row_L1_exact': str(s),
        'hidden_component_bound_exact': '1',
        'raw_delta_norm_upper_bound_exact': '1',
        'row_dimension': 49,
        'u32_exact': str(u32), 'u64_exact': str(u64),
        'eta32_exact': str(eta32), 'eta64_exact': str(eta64),
        'row_L1_before_storage_bound_exact': str(row_l1_before_storage),
        'two_editable_actions_storage_error_bound_exact': str(storage_pair),
        'conditional_F64_intermediate_bound_exact': str(f64_intermediate),
        'conditional_F64_bound_exact': str(f64_bound),
        'scan_tolerance_exact': str(tolerance), 'guard_exact': str(guard),
        'strict_remaining_margin_exact': str(guard-storage_pair-f64_bound-tolerance),
        'display': {'storage_pair_bound': float(storage_pair),
                    'conditional_F64_bound': float(f64_bound),
                    'guard': float(guard),
                    'remaining_margin': float(guard-storage_pair-f64_bound-tolerance)},
        'conditions': [
            'finite binary64 inputs, round-to-nearest and bounded dot-product arithmetic',
            '49 hidden coordinates including bias, absolute value at most one',
            'raw delta Euclidean norm at most one, checked before qualification',
            'finite RN32 parameter conversion checked by independent integer rounding',
            'protected representation and Belief weights unchanged',
            'F64 Actor executes rounded parameters; full F32 inference is outside this bound',
        ],
        'BLAS_reduction_graph_identified': False,
        'actual_full_Actor_and_PMF_gate_mandatory': True,
        'model_calls': 0, 'solver_calls': 0, 'new_worlds': 0,
    }


if __name__ == '__main__':
    cpu, wall = time.process_time(), time.monotonic()
    value = derive()
    value['arithmetic_CPU_seconds'] = time.process_time()-cpu
    value['arithmetic_wall_seconds'] = time.monotonic()-wall
    value['source_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    path = Path(__file__).with_name('GUARD_DERIVATION_ACTUAL.json')
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps({'completed': True, **value['display'], 'model_calls': 0, 'solver_calls': 0}))
