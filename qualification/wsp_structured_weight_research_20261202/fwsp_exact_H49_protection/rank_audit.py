"""One fixed-prime rank audit of original16 DEV stored H49; no weight edits."""
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

from verify_minor import verify_certificate

ROOT = Path(__file__).resolve().parent
PRIME = 2147483647
WIDTH = 49
ONE_WORD = 0x3ff0000000000000
KEEP_SHA = 'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
WORLD_ORDER = [f'{kind}_{i:03d}' for kind in ['IID', 'OOD'] for i in range(8)]
START_CPU = time.process_time()
START_WALL = time.monotonic()
WORK = {
    'input_files_bound': 0, 'input_bytes_bound': 0,
    'zip_members_read': 0, 'zip_member_bytes_read': 0,
    'worlds_bound': 0, 'stored_H_rows_bound': 0,
    'finite_F64_words_checked': 0, 'exact_positive_one_bias_words_checked': 0,
    'prime_trial_divisions': 0,
    'rank_row_candidates_visited': 0, 'manual_dyadic_mod_conversions': 0,
    'greedy_nonzero_row_reductions': 0, 'greedy_multiply_subtracts': 0,
    'greedy_normalization_multiplications': 0,
    'selected_pivot_rows': 0,
    'inverse_gauss_jordan_row_swaps': 0,
    'inverse_gauss_jordan_row_scalings': 0,
    'inverse_gauss_jordan_row_subtractions': 0,
    'inverse_gauss_jordan_multiplications': 0,
    'independent_ratio_conversions': 0,
    'independent_identity_entries': 0,
    'independent_identity_multiplications': 0,
    'independent_determinant_multiply_subtracts': 0,
    'new_NN_forwards': 0, 'new_RN_rows': 0, 'new_value_DP_solves': 0,
    'new_worlds': 0, 'new_seeds': 0, 'optimizer_steps': 0,
    'new_parameter_edits': 0, 'neural_training_steps': 0,
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def guard():
    if time.process_time() - START_CPU > 10:
        raise TimeoutError('fixed child cooperative CPU limit exceeded')
    if time.monotonic() - START_WALL > 30:
        raise TimeoutError('fixed child wall limit exceeded')


def alarm_handler(signum, frame):
    raise TimeoutError('fixed child SIGALRM wall limit exceeded')


def write_json(path, value):
    with Path(path).open('x') as f:
        json.dump(value, f, sort_keys=True, indent=2)
        f.write('\n')


def bound_file(record):
    guard()
    data = Path(record['path']).read_bytes()
    assert len(data) == record['bytes'] and sha(data) == record['sha256']
    WORK['input_files_bound'] += 1
    WORK['input_bytes_bound'] += len(data)
    return data


def bound_member(archive, name, record):
    data = archive.read(name)
    assert len(data) == record['bytes'] and sha(data) == record['sha256']
    WORK['zip_members_read'] += 1
    WORK['zip_member_bytes_read'] += len(data)
    return data


def prove_prime():
    assert PRIME == 2**31-1 and PRIME > 2
    WORK['prime_trial_divisions'] += 1
    assert PRIME % 2
    limit = math.isqrt(PRIME)
    assert limit**2 <= PRIME < (limit+1)**2
    for divisor in range(3, limit+1, 2):
        assert PRIME % divisor != 0
        WORK['prime_trial_divisions'] += 1
    return {
        'prime': PRIME, 'method': 'Exhaustive exact trial division through integer square root.',
        'integer_square_root': limit, 'tested_two_and_all_odd_divisors_through_sqrt': True,
        'trial_divisions': WORK['prime_trial_divisions'], 'prime_proved': True,
    }


POWERS_OF_TWO = {}


def manual_word_mod(word):
    exponent_bits = (word >> 52) & 2047
    fraction_bits = word & ((1 << 52)-1)
    assert exponent_bits != 2047
    if exponent_bits == 0:
        significand = fraction_bits
        exponent = -1074
    else:
        significand = (1 << 52) | fraction_bits
        exponent = exponent_bits - 1075
    if exponent not in POWERS_OF_TWO:
        POWERS_OF_TWO[exponent] = pow(2, exponent, PRIME)
    result = (significand % PRIME) * POWERS_OF_TWO[exponent] % PRIME
    if word >> 63:
        result = -result % PRIME
    WORK['manual_dyadic_mod_conversions'] += 1
    return result


def read_original_inputs(plan):
    # Bind the pre-existing evidence chain, without re-running its producer.
    export = json.loads(bound_file(plan['inputs']['export_protocol']))
    original_pin_by_member = {row['member']: row for row in export['files']}
    for name in ['source49', 'head_channel_protocol', 'prior_peer_source', 'prior_peer_protocol']:
        bound_file(plan['inputs'][name])
    prior_peer = json.loads(bound_file(plan['inputs']['prior_peer_result']))
    assert prior_peer['status'] == 'PASS'
    assert prior_peer['protected_typed_tree_and_B49_unchanged'] is True
    model_record = plan['inputs']['complete_model_zip']
    model_zip = bound_file(model_record)
    model_original_pin = original_pin_by_member['original/08_COMPLETE_MODELS.zip']
    assert model_record['sha256'] == model_original_pin['sha256']
    assert model_record['bytes'] == model_original_pin['bytes']
    with zipfile.ZipFile(io.BytesIO(model_zip)) as archive:
        model = bound_member(archive, 'ORIGINAL_KEEP.MODEL.json', plan['original_KEEP_member'])
        assert sha(model) == KEEP_SHA
    assert plan['world_order'] == WORLD_ORDER
    all_worlds = []
    for record in plan['worlds']:
        guard()
        source_record = original_pin_by_member[record['export_member']]
        assert record['archive']['sha256'] == source_record['sha256']
        assert record['archive']['bytes'] == source_record['bytes']
        data = bound_file(record['archive'])
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = json.loads(bound_member(archive, 'MEMBER_SHA256.json', record['members_manifest']))
            bindings_data = bound_member(archive, 'BINDINGS.json', record['bindings'])
            bindings = json.loads(bindings_data)
            assert members['BINDINGS.json'] == {k:record['bindings'][k] for k in ['bytes','sha256']}
            assert members['ORIGINAL_H.f64le'] == {k:record['H'][k] for k in ['bytes','sha256']}
            h_data = bound_member(archive, 'ORIGINAL_H.f64le', record['H'])
        label = record['label']
        assert bindings['label'] == label
        assert bindings['metadata']['ORIGINAL/KEEP']['model_file']['sha256'] == KEEP_SHA
        assert bindings['metadata']['ORIGINAL/KEEP']['model_identity']['canonical_full_model_sha256'] == KEEP_SHA
        shape = bindings['arrays']['ORIGINAL_H.f64le']['shape']
        assert shape == record['H']['shape'] and shape[1] == WIDTH
        assert bindings['arrays']['ORIGINAL_H.f64le']['dtype'] == '<f8'
        assert bindings['arrays']['ORIGINAL_H.f64le']['sha256'] == record['H']['sha256']
        count = shape[0]
        assert type(count) is int and count > 0 and len(h_data) == count*WIDTH*8
        for i, (word,) in enumerate(struct.iter_unpack('<Q', h_data)):
            assert (word >> 52) & 2047 != 2047
            WORK['finite_F64_words_checked'] += 1
            if i % WIDTH == WIDTH-1:
                assert word == ONE_WORD
                WORK['exact_positive_one_bias_words_checked'] += 1
        all_worlds.append((label, h_data, count, record['H']['sha256']))
        WORK['worlds_bound'] += 1
        WORK['stored_H_rows_bound'] += count
    assert [row[0] for row in all_worlds] == WORLD_ORDER
    assert WORK['stored_H_rows_bound'] == 8688
    return all_worlds


def select_greedy_rows(worlds):
    basis = {}
    selected = []
    global_index = 0
    finished = False
    for label, h_data, count, h_sha in worlds:
        for row_index in range(count):
            guard()
            raw = h_data[row_index*WIDTH*8:(row_index+1)*WIDTH*8]
            words = struct.unpack('<49Q', raw)
            modular = [manual_word_mod(word) for word in words]
            reduced = modular[:]
            WORK['rank_row_candidates_visited'] += 1
            for pivot_column in sorted(basis):
                factor = reduced[pivot_column]
                if factor:
                    b = basis[pivot_column]
                    for j in range(pivot_column, WIDTH):
                        reduced[j] = (reduced[j] - factor*b[j]) % PRIME
                    WORK['greedy_nonzero_row_reductions'] += 1
                    WORK['greedy_multiply_subtracts'] += WIDTH-pivot_column
            pivot_column = next((j for j, x in enumerate(reduced) if x), None)
            if pivot_column is not None:
                assert pivot_column not in basis
                pivot_value = reduced[pivot_column]
                inverse_pivot = pow(pivot_value, -1, PRIME)
                normalized = [x*inverse_pivot % PRIME for x in reduced]
                assert normalized[pivot_column] == 1
                assert all(x == 0 for x in normalized[:pivot_column])
                basis[pivot_column] = normalized
                WORK['greedy_normalization_multiplications'] += WIDTH
                WORK['selected_pivot_rows'] += 1
                selected.append({
                    'world': label, 'row_index': row_index, 'global_index': global_index,
                    'source_H_sha256': h_sha, 'source_raw_row_sha256': sha(raw),
                    'pivot_column_on_selection': pivot_column,
                    'reduced_pivot_value_mod_p': pivot_value,
                    'normalizing_inverse_mod_p': inverse_pivot,
                    'original_f64_words_hex': [f'{x:016x}' for x in words],
                    'original_row_mod_p': modular,
                    'normalized_reduced_row_mod_p': normalized,
                })
            global_index += 1
            if len(basis) == WIDTH:
                finished = True
                break
        if finished:
            break
    assert len(selected) == len(basis) and len(selected) > 0
    return selected, sorted(basis), finished


def inverse_with_trace(matrix):
    n = len(matrix)
    a = [row[:] for row in matrix]
    inverse = [[int(i == j) for j in range(n)] for i in range(n)]
    determinant = 1
    trace = []
    for column in range(n):
        guard()
        pivot_row = next((row for row in range(column, n) if a[row][column]), None)
        assert pivot_row is not None
        if pivot_row != column:
            a[column], a[pivot_row] = a[pivot_row], a[column]
            inverse[column], inverse[pivot_row] = inverse[pivot_row], inverse[column]
            determinant = -determinant % PRIME
            WORK['inverse_gauss_jordan_row_swaps'] += 1
        pivot = a[column][column]
        determinant = determinant*pivot % PRIME
        inverse_pivot = pow(pivot, -1, PRIME)
        a[column] = [x*inverse_pivot % PRIME for x in a[column]]
        inverse[column] = [x*inverse_pivot % PRIME for x in inverse[column]]
        WORK['inverse_gauss_jordan_row_scalings'] += 1
        WORK['inverse_gauss_jordan_multiplications'] += 2*n
        subtractions = []
        for row in range(n):
            if row == column:
                continue
            factor = a[row][column]
            if factor:
                a[row] = [(x-factor*y) % PRIME for x,y in zip(a[row],a[column])]
                inverse[row] = [(x-factor*y) % PRIME for x,y in zip(inverse[row],inverse[column])]
                subtractions.append([row, factor])
                WORK['inverse_gauss_jordan_row_subtractions'] += 1
                WORK['inverse_gauss_jordan_multiplications'] += 2*n
        trace.append({'column':column,'row_swapped_with':pivot_row,
                      'pivot_before_scaling':pivot,'scale_mod_p':inverse_pivot,
                      'subtractions_row_and_factor':subtractions})
    assert a == [[int(i == j) for j in range(n)] for i in range(n)]
    assert determinant != 0
    return inverse, determinant, trace


def main():
    plan_path = Path(sys.argv[1])
    plan_data = plan_path.read_bytes()
    plan = json.loads(plan_data)
    assert plan['status'] == 'FROZEN_AFTER_PARENT_REVIEW'
    assert plan['prime'] == PRIME and plan['H_width'] == WIDTH
    for name in ['source','independent_verifier','runner','mathematical_spec']:
        record=plan[name]
        data=Path(record['path']).read_bytes()
        assert len(data)==record['bytes'] and sha(data)==record['sha256']
    actual = ROOT/'actual_v1'
    actual.mkdir()
    write_json(actual/'CLAIM.json',{
        'schema':'hepta.h49.exact_protection.rank.claim.v1',
        'protocol_sha256':sha(plan_data),'source_sha256':plan['source']['sha256'],
        'original16_DEV_only':True,'fresh_data_accessed':False,
        'scope':'One fixed-prime exact algebraic audit; no model editing or neural/value execution.'})
    signal.signal(signal.SIGALRM,alarm_handler)
    signal.alarm(30)
    try:
        prime_proof = prove_prime()
        worlds = read_original_inputs(plan)
        selected, columns, full_rank = select_greedy_rows(worlds)
        rank = len(selected)
        minor = [[row['original_row_mod_p'][j] for j in columns] for row in selected]
        inverse, determinant, trace = inverse_with_trace(minor)
        certificate = {
            'schema':'hepta.h49.exact_dyadic.modular_minor.private.v1',
            'prime':PRIME,'prime_proof':prime_proof,
            'columns_in_full_augmented_H':WIDTH,'minor_order':rank,
            'minor_columns':columns,'selected_rows':selected,
            'minor_mod_p':minor,'inverse_mod_p':inverse,
            'determinant_mod_p':determinant,'gauss_jordan_trace':trace,
            'protocol_sha256':sha(plan_data),'original_model_sha256':KEEP_SHA,
            'selected_in_fixed_original_row_order':True,
            'field_mapping':'Finite binary64 exact dyadic rational in Z[1/2] -> F_p; denominator powers of2 invertible since p odd.',
        }
        certificate_path = actual/'MINOR_CERTIFICATE_PRIVATE.json'
        write_json(certificate_path,certificate)
        selected_locations = {(r['world'],r['row_index']) for r in selected}
        expected_rows = {}
        for label,h_data,count,h_sha in worlds:
            for row_index in range(count):
                if (label,row_index) in selected_locations:
                    expected_rows[(label,row_index)] = h_data[row_index*WIDTH*8:(row_index+1)*WIDTH*8]
        checked = verify_certificate(certificate_path,expected_rows,PRIME,guard,WORK)
        guard()
        result = {
            'schema':'hepta.h49.exact_protection.rank.audit.v1','status':'PASS',
            'source':plan['source'],'independent_verifier':plan['independent_verifier'],
            'protocol_sha256':sha(plan_data),'original_KEEP_sha256':KEEP_SHA,
            'source49_sha256':plan['inputs']['source49']['sha256'],
            'prior_peer_result_sha256':plan['inputs']['prior_peer_result']['sha256'],
            'prime_proof':prime_proof,'full_column_rank_proved':full_rank,
            'rank_over_mod_p':rank,'rank_over_Q_lower_bound':rank,
            'rank_over_Q_upper_bound':WIDTH,
            'rank_over_Q_exact':WIDTH if full_rank else None,
            'rank_over_R_exact':WIDTH if full_rank else None,
            'exact_logit_protection_nullity_per_Q_row':0 if full_rank else None,
            'three_Q_rows_joint_exact_logit_protection_nullity':0 if full_rank else None,
            'search_stopped_after_full_rank':full_rank,
            'all8688_H_rows_bound_and_validated_even_if_search_stopped':True,
            'fixed_row_order':WORLD_ORDER,
            'selected_row_locations':[{k:r[k] for k in ['world','row_index','global_index','source_H_sha256','source_raw_row_sha256','pivot_column_on_selection']} for r in selected],
            'minor_columns':columns,'nonzero_minor_determinant_mod_p':determinant,
            'certificate':{'path':str(certificate_path),'bytes':certificate_path.stat().st_size,'sha256':sha(certificate_path.read_bytes())},
            'serialized_certificate_independent_checks':checked,
            'conclusion':('All selected exact-real logit equalities force each49-vector edit to zero; any three-row Q147 edit preserving those exact logits is zero.' if full_rank else 'Only this modular rank lower bound is established for real/rational rank; no zero-nullspace or remaining edit direction is asserted.'),
            'scope':[
                'Original16 consumed DEV worlds only, fixed stored augmented H49, original model and source pins.',
                'Independent formula/structure verification, not reproduction of the unavailable FWSP official implementation or benchmark.',
                'Protection means exact-real inner products of the stored binary64 H and weight differences; no source49 RN output equality was evaluated.',
                'This strong protection set uses all original H rows, unlike a few protected centroid directions in the paper.',
                'No claim about approximate protection, floating output plateaus, argmax/value preservation, changed upstream representations, or all FWSP variants.',
                'Full OrthGate with its intentional suppression term is not covered by a claim that every protected logit stays fixed.',
                'No conditioning bound, all-weight-space impossibility, global NDU optimality or fresh-generalization claim.',
            ],
            'work':WORK.copy(),
            'cost_before_result_serialization':{'cpu_seconds':time.process_time()-START_CPU,'wall_seconds':time.monotonic()-START_WALL},
        }
        write_json(actual/'RESULT.json',result)
        guard()
        print(json.dumps({'status':'PASS','rank_mod_p':rank,'full_rank':full_rank,
                          'determinant_mod_p':determinant,'result_sha256':sha((actual/'RESULT.json').read_bytes())}),flush=True)
    except BaseException as error:
        write_json(actual/'FAILURE.json',{'status':'FAILURE','error_type':type(error).__name__,
                   'error':str(error),'traceback':traceback.format_exc(),'work':WORK.copy(),
                   'cpu_seconds':time.process_time()-START_CPU,'wall_seconds':time.monotonic()-START_WALL})
        raise
    finally:
        signal.alarm(0)
        write_json(actual/'COMPLETE_COST.json',{
            'cpu_seconds':time.process_time()-START_CPU,'wall_seconds':time.monotonic()-START_WALL,
            'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope':'Single algebraic child through prior outputs; owner waited cost includes interpreter and final receipt.'})


if __name__ == '__main__':
    main()
