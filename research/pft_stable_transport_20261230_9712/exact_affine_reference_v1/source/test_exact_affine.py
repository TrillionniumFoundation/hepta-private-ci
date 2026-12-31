"""Only new, bounded synthetic controls. Never load real arrays or checkpoints."""
import argparse
import copy
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import affine_contract as contract
from affine_lift import audit_affine_lift
from affine_qualification_support import make, row_words, json_value

OBSERVATIONS, GROUPS, HELPER_OBSERVATIONS = [], [], []


def observe(label, problem, expected=None, trace=None):
    trace = {} if trace is None else trace
    record = {'label': label, 'attempted': 1, 'returned': 0,
              'expected_error': expected, 'trace': trace}
    OBSERVATIONS.append(record)
    try:
        result = audit_affine_lift(**problem, trace=trace)
        record.update(returned=1, result=json_value(result))
    except contract.LiftError as error:
        record.update(error_code=str(error), error_type=type(error).__name__)
        assert str(error) == expected, (label, expected, str(error))
        assert trace.get('completed', 0) == 0
        record['expected_rejection_verified'] = True
        return None, trace
    except Exception as error:
        record.update(error_code='UNEXPECTED', error_type=type(error).__name__)
        raise
    assert expected is None and trace['completed'] == 1 and trace['status'] == 'completed'
    assert trace['work_admitted'] == trace['work_returned'] == trace['work_validated']
    assert result['scope']['provenance_independently_verified'] is False
    return result, trace


def general_prior():
    case = make([[1], [0]], [[7, 3]], [[2]], [[5, 8]])
    result, trace = observe('general_prior_nonzero_null_component', case)
    assert result['gram'] == ((1,),) and result['q'] == ((-5,),)
    assert result['optimum'] == ((2, 3),)
    assert result['repair_rhs'] == ((-3,),) and result['correction'] == ((-3, 0),)
    assert result['repaired'] == ((2, 8),)
    assert result['optimum_objective'] == F(25, 2)
    assert result['repaired_objective'] == 25 and result['exact_optimum_gap'] == F(25, 2)
    assert result['correction_squared_norm'] == 9 and result['distance_to_optimum_squared'] == 25
    assert trace['combined_rhs_count'] == 2 and trace['original_constraint_checks_completed'] == 2


def dual_and_physical_axes():
    case = make([[1, 1]], [[0]], [[1, 1]], [[0]], dual=[[1, 1]])
    result, unused = observe('column_cross_terms_preserved', case)
    assert result['gram'] == ((1, 1), (1, 1)) and result['rank'] == 1
    assert result['optimum'] == ((1,),) and result['optimum_objective'] == F(1, 2)
    assert result['dual_lower'] == 0 and result['primal_dual_gap'] == F(1, 2)
    assert result['exact_optimum_gap'] == 0
    case = make([[1], [1]], [[0, 0]], [[1]], [[0, 0]], dual=[[F(1, 2)]],
                blocks=[[0, 1], [1, 2]])
    result, trace = observe('physical_rows_target_pairing_counted_once', case)
    assert result['gram'] == ((2,),) and result['dual_lower'] == F(1, 4)
    assert result['optimum'] == ((F(1, 2), F(1, 2)),)
    assert result['physical_block_stationarity_squared'] == (0, 0)
    assert trace['gram_blocks_completed'] == 2


def check_null_witness(trace, G, rhs):
    record = trace['unreachable']
    vector = [F(int(x['numerator_hex'], 16), int(x['denominator_hex'], 16))
              for x in record['left_null_vector']]
    assert len(vector) == len(G)
    for column in range(len(G)):
        assert sum(vector[a] * G[a][column] for a in range(len(G))) == 0
    paired = sum(a * b for a, b in zip(vector, rhs))
    encoded = record['nonzero_rhs_pairing']
    assert paired != 0 and paired == F(int(encoded['numerator_hex'], 16),
                                      int(encoded['denominator_hex'], 16))
    assert trace['unreachable_witness_completed'] == 1
    assert trace['gram_solve_completed'] == 0


def exact_unreachable():
    case = make([[1, 1]], [[0]], [[1, 0]], [[0]])
    unused, trace = observe('redundant_columns_inconsistent_target', case,
                           'UNREACHABLE_EXACT_CONSTRAINTS')
    assert trace['unreachable']['rhs_index'] == 0
    check_null_witness(trace, [[1, 1], [1, 1]], [1, 0])


def rank_zero():
    case = make([[0, 0], [0, 0]], [[2, -1]], [[0, 0]], [[7, 3]])
    result, trace = observe('rank_zero_feasible_not_optimal', case)
    assert result['rank'] == 0 and result['pivot_columns'] == ()
    assert result['optimum'] == ((2, -1),) and result['correction'] == ((0, 0),)
    assert result['repaired'] == ((7, 3),) and result['optimum_objective'] == 0
    assert result['exact_optimum_gap'] == F(41, 2)
    assert trace['pivots_completed'] == 0 and trace['gram_solve_completed'] == 1
    case = make([[0, 0], [0, 0]], [[2, -1]], [[0, 1]], [[7, 3]])
    unused, trace = observe('rank_zero_nonzero_target', case, 'UNREACHABLE_EXACT_CONSTRAINTS')
    check_null_witness(trace, [[0, 0], [0, 0]], [0, 1])


def stale_null_component():
    case = make([[1], [1]], [[0, 0]], [[1]], [[1, 0]], blocks=[[0, 1], [1, 2]])
    result, unused = observe('stale_duals_zero_residual_nonoptimal', case)
    assert result['repair_rhs'] == ((0,),) and result['correction'] == ((0, 0),)
    assert result['repaired'] == ((1, 0),) and result['optimum'] == ((F(1, 2), F(1, 2)),)
    assert result['repaired_objective'] == F(1, 2)
    assert result['optimum_objective'] == result['exact_optimum_gap'] == F(1, 4)


def six_rhs():
    K = [[1, 2], [1, 2]]
    P = [[0, 0], [1, 0], [-1, 2]]
    B = [[2, 4], [3, 6], [0, 0]]
    Y = [[0, 0], [3, 0], [1, 1]]
    result, trace = observe('three_rows_six_rhs_shared_singular_gram', make(K, P, B, Y))
    assert result['gram'] == ((2, 4), (4, 8)) and trace['combined_rhs_count'] == 6
    assert result['optimal_dual_free_zero'] == ((1, 0), (1, 0), (F(-1, 2), 0))
    assert result['correction_coefficients_free_zero'] == ((1, 0), (0, 0), (-1, 0))
    assert result['optimum'] == ((1, 1), (2, 1), (F(-3, 2), F(3, 2)))
    assert result['correction'] == ((1, 1), (0, 0), (-1, -1))
    assert result['repaired'] == ((1, 1), (3, 0), (0, 0))
    assert result['correction_squared_norm'] == 4
    assert result['optimum_objective'] == result['dual_lower'] == F(9, 4)
    assert result['repaired_objective'] == F(11, 2)
    assert result['exact_optimum_gap'] == F(13, 4)
    assert trace['gram_rhs_checks_completed'] == 12
    assert trace['original_constraint_checks_completed'] == 12
    bad = copy.deepcopy(B)
    bad[2][1] = 1
    unused, trace = observe('third_rhs_inconsistency_not_skipped', make(K, P, bad, Y),
                           'UNREACHABLE_EXACT_CONSTRAINTS')
    assert trace['unreachable']['rhs_index'] == 2
    check_null_witness(trace, [[2, 4], [4, 8]], [-1, -1])


def explicit_dyadic():
    case = make([[('dyadic', 1, -1)]], [[0]], [[('dyadic', 1, -2)]],
                [[('dyadic', 3, -1)]])
    result, unused = observe('explicit_dyadic_exact_lift', case)
    assert result['gram'] == ((F(1, 4),),)
    assert result['optimum'] == result['repaired'] == ((F(1, 2),),)
    assert result['correction'] == ((-1,),) and result['correction_squared_norm'] == 1
    assert result['optimum_objective'] == F(1, 8)


def stored_finite():
    case = make([[3]], [[0]], [[1]], [[0]], stored=row_words(0x3eaaaaab))
    result, trace = observe('three_times_stored_one_third_is_not_one', case)
    stored = result['provided_stored_f32']
    assert result['optimum'] == ((F(1, 3),),)
    assert stored['values'] == ((F(11184811, 33554432),),)
    assert stored['residual_actual_minus_target'] == ((F(1, 1 << 25),),)
    assert stored['equalities_exact'] is False and stored['optimum_gap_only_if_feasible'] is None
    assert stored['cast_relation_verified'] is False and stored['native_output_verified'] is False
    assert trace['stored_decode_validated'] == trace['stored_constraint_checks_completed'] == 1
    case = make([[1]], [[0]], [[0]], [[1]], stored=row_words(0x80000000))
    result, trace = observe('negative_zero_bits_preserved_in_identity', case)
    stored = result['provided_stored_f32']
    assert stored['values'] == ((0,),) and stored['equalities_exact'] is True
    assert stored['objective'] == stored['optimum_gap_only_if_feasible'] == 0
    assert trace['stored_negative_zero_words'] == 1
    largest = (1 << 128) - (1 << 104)
    case = make([[1]], [[0]], [[largest]], [[0]], stored=row_words(0x7f7fffff))
    result, trace = observe('largest_finite_F32_exact_value', case)
    stored = result['provided_stored_f32']
    assert stored['values'] == ((largest,),) and stored['equalities_exact'] is True
    assert stored['residual_actual_minus_target'] == ((0,),)
    assert result['optimum_objective'] == F(largest * largest, 2)


def input_and_context_rejections():
    base = make([[1]], [[0]], [[1]], [[0]])
    cases = []
    def changed(label, code, mutate):
        case = copy.deepcopy(base)
        mutate(case)
        cases.append((label, code, case))
    changed('float_scalar', 'EXACT_SCALAR_REQUIRED', lambda x: x['K'][0].__setitem__(0, 0.5))
    changed('bool_scalar', 'EXACT_SCALAR_REQUIRED', lambda x: x['K'][0].__setitem__(0, True))
    changed('input_bit_overflow', 'INPUT_BIT_CAP',
            lambda x: x['K'][0].__setitem__(0, F(1, 1 << 2048)))
    changed('dyadic_exponent_cap', 'DYADIC_INPUT_CAP',
            lambda x: x['K'][0].__setitem__(0, ('dyadic', 1, 2049)))
    changed('wrong_problem_sha', 'PROBLEM_SHA', lambda x: x['binding'].update(problem_sha256='0' * 64))
    changed('constraint_column_axis', 'CONTEXT_AXIS_OR_METRIC',
            lambda x: x['binding'].update(axis='constraint_columns'))
    changed('duplicate_owner_coordinates', 'BLOCK_EXACT_COVER',
            lambda x: x['binding'].update(physical_blocks=[[0, 1], [0, 1]]))
    changed('wrong_source_version', 'CONTEXT_VERSION',
            lambda x: x['binding'].update(version='different-reference-version'))
    changed('m45', 'CONSTRAINT_DIMENSION_CAP', lambda x: x.update(K=[[1] * 45]))
    changed('d129', 'K_SHAPE', lambda x: x.update(K=[[1] for unused in range(129)]))
    changed('k4', 'P_SHAPE', lambda x: x.update(P=[[0] for unused in range(4)]))
    changed('wrong_target_extent', 'B_COLUMNS', lambda x: x.update(B=[[1, 1]]))
    changed('bool_protected_count', 'CONSTRAINT_COUNTS',
            lambda x: x['binding'].update(protected_count=True))
    changed('invalid_source_digest_shape', 'CONTEXT_SOURCE_SHA',
            lambda x: x['binding'].update(parent_sha256='xyz'))
    assert len(cases) == 14
    for label, code, case in cases:
        unused, trace = observe(label, case, code)
        assert 'gram_solve_attempted' not in trace
        if code == 'PROBLEM_SHA':
            assert trace['input_hash_returned'] == 1 and trace.get('input_hash_validated', 0) == 0
        if code == 'INPUT_BIT_CAP':
            assert trace['work_returned'] == 1 and trace['work_validated'] == 0


def stored_rejections():
    base = make([[1]], [[0]], [[1]], [[0]], stored=row_words(0x3f800000))
    case = copy.deepcopy(base)
    case['stored_f32'] = b'bad'
    observe('stored_wrong_extent', case, 'STORED_F32_EXTENT')
    case = copy.deepcopy(base)
    case['binding']['stored_f32_sha256'] = '0' * 64
    unused, trace = observe('stored_wrong_sha', case, 'STORED_F32_SHA')
    assert trace['stored_hash_returned'] == 1 and trace.get('stored_hash_validated', 0) == 0
    for label, word in [('stored_inf', 0x7f800000), ('stored_nan', 0x7fc00001)]:
        case = make([[1]], [[0]], [[1]], [[0]], stored=row_words(word))
        unused, trace = observe(label, case, 'NONFINITE_STORED_F32')
        assert trace['stored_decode_attempted'] == trace['stored_decode_returned'] == 1
        assert trace['stored_decode_validated'] == 0 and 'gram_solve_attempted' not in trace


def late_bit_cap_and_trace():
    primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
    denominators = [p ** 360 for p in primes]
    assert all(n.bit_length() <= 2048 for n in denominators)
    # Pairwise coprime denominators imply the Gram sum has denominator
    # (2*3*...*41)^720 > 2^34560 after reduction. No production cap is changed.
    K = [[F(1, n)] for n in denominators]
    zeros = [[0] * len(K)]
    case = make(K, zeros, [[0]], zeros)
    unused, trace = observe('real_small_shape_late_Gram_bit_cap', case, 'RESULT_BIT_CAP')
    assert trace['stage'] == 'gram_and_rhs' and 'gram_solve_attempted' not in trace
    assert trace['max_returned_fraction_bits'] > 32768
    assert trace['work_returned'] == trace['work_validated'] + 1
    assert trace['work_admitted'] < 1000 and trace.get('gram_blocks_completed', 0) == 0
    trace = {'caller': 'keep'}
    before = copy.deepcopy(trace)
    case = make([[1]], [[0]], [[1]], [[0]])
    observe('nonempty_trace_is_unchanged', case, 'EMPTY_EXACT_TRACE_REQUIRED', trace)
    assert trace == before


def work_cap_fault():
    trace = contract.begin_trace({})
    trace['work_admitted'] = contract.WORK_CAP
    before = {key: trace[key] for key in
              ('work_attempted', 'work_admitted', 'work_returned', 'work_validated')}
    record = {'label': 'internal_budget_state_fault_injection', 'attempted': 1, 'returned': 0,
              'expected_error': 'WORK_CAP', 'injected_ledger_baseline': before,
              'trace_with_injected_baseline': trace}
    HELPER_OBSERVATIONS.append(record)
    try:
        contract.Work(trace).add(F(1), F(1))
        record['returned'] = 1
    except contract.LiftError as error:
        assert str(error) == 'WORK_CAP'
        record.update(error_code=str(error), expected_rejection_verified=True)
    else:
        raise AssertionError('work cap did not reject')
    delta = {key: trace[key] - before[key] for key in before}
    record['actual_counter_deltas'] = delta
    assert delta == {'work_attempted': 1, 'work_admitted': 0,
                     'work_returned': 0, 'work_validated': 0}
    assert trace['counts']['add'] == {'attempted': 1, 'returned': 0, 'validated': 0}


def forbid_extra_processes(event, arguments):
    if event in ('subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty',
                 'os.posix_spawn', 'os.posix_spawnp', 'os.exec') or event.startswith('socket.'):
        raise RuntimeError('qualification prohibits extra process/network: ' + event)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    output = Path(args.out).resolve()
    if output.exists():
        raise RuntimeError('create-only controls already exist')
    sys.addaudithook(forbid_extra_processes)
    wall0, cpu0 = time.perf_counter(), time.process_time()
    constants_before = (contract.VERSION, contract.MAX_D, contract.MAX_M, contract.MAX_K,
                        contract.INPUT_BITS, contract.BIT_CAP, contract.WORK_CAP)
    functions = (general_prior, dual_and_physical_axes, exact_unreachable, rank_zero,
                 stale_null_component, six_rhs, explicit_dyadic, stored_finite,
                 input_and_context_rejections, stored_rejections, late_bit_cap_and_trace,
                 work_cap_fault)
    for function in functions:
        group = {'name': function.__name__, 'status': 'entered',
                 'first_public': len(OBSERVATIONS), 'first_helper': len(HELPER_OBSERVATIONS)}
        GROUPS.append(group)
        try:
            function()
            group['status'] = 'passed'
        except Exception as error:
            group.update(status='failed', error_type=type(error).__name__, message=str(error)[:2048])
        finally:
            group['public_calls'] = len(OBSERVATIONS) - group['first_public']
            group['helper_calls'] = len(HELPER_OBSERVATIONS) - group['first_helper']
    constants_after = (contract.VERSION, contract.MAX_D, contract.MAX_M, contract.MAX_K,
                       contract.INPUT_BITS, contract.BIT_CAP, contract.WORK_CAP)
    all_calls = OBSERVATIONS + HELPER_OBSERVATIONS
    returned = sum(x['returned'] for x in all_calls)
    rejections = sum(x.get('expected_rejection_verified') is True for x in all_calls)
    counts_match = (len(GROUPS), len(OBSERVATIONS), len(HELPER_OBSERVATIONS),
                    returned, rejections) == (12, 33, 1, 10, 24)
    passed = (counts_match and constants_before == constants_after and
              all(x['status'] == 'passed' for x in GROUPS))
    controls = {'schema': 'pft.exact-affine.qualification.v1',
                'status': 'passed' if passed else 'failed', 'groups': GROUPS,
                'public_api_calls': len(OBSERVATIONS), 'helper_fault_calls': len(HELPER_OBSERVATIONS),
                'api_calls': len(all_calls), 'returned': returned,
                'expected_rejections_observed': rejections, 'counts_match': counts_match,
                'public_observations': OBSERVATIONS, 'helper_observations': HELPER_OBSERVATIONS,
                'production_constants_before': constants_before,
                'production_constants_after': constants_after,
                'production_constants_unchanged': constants_before == constants_after,
                'scope': {'synthetic_only': True, 'real_parameters_or_npz_read': 0,
                          'model_calls': 0, 'old_suite_runs': 0, 'cloud_calls': 0,
                          'full_128_44_3_numerical_instance_executed': False,
                          'work_cap_control_is_internal_state_fault_injection': True},
                'test_body_cpu_seconds': time.process_time() - cpu0,
                'test_body_wall_seconds': time.perf_counter() - wall0,
                'cost_scope': 'Test body subset; parent records owned-child import/output/full cost'}
    controls['actual_major_operation_totals'] = {
        key: sum(x['trace'].get(key, 0) for x in OBSERVATIONS) +
             sum(x.get('actual_counter_deltas', {}).get(key, 0) for x in HELPER_OBSERVATIONS)
        for key in ('work_attempted', 'work_admitted', 'work_returned', 'work_validated')}
    controls['injected_baselines_are_excluded_from_actual_totals'] = True
    controls['max_public_returned_fraction_bits'] = max(
        (x['trace'].get('max_returned_fraction_bits', 0) for x in OBSERVATIONS), default=0)
    raw = (json.dumps(controls, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')
    if len(raw) > 262144:
        raise RuntimeError('controls exceeds 256 KiB cap')
    with output.open('xb') as handle:
        if handle.write(raw) != len(raw):
            raise OSError('short controls write')
    print(json.dumps({'status': controls['status'], 'groups': len(GROUPS),
                      'public_api_calls': len(OBSERVATIONS), 'helper_fault_calls': len(HELPER_OBSERVATIONS),
                      'returned': returned, 'expected_rejections_observed': rejections}, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())

