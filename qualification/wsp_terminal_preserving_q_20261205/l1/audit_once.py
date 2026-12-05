"""Audit one retained dual proposal, without an optimizer or a model forward."""
from array import array
import ast
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
CHECKS = Counter()
PINS = {}
DELTA = F(1, 2**20)
EPSILON = F(1, 2**35)
UPPER = F(4740044764078019705, 4611686018427387904)
ALLOW = set(range(4128, 4272)) | {4320, 4321, 4322}
CAP = 64 * 1024**2
RESERVE = 8 * 1024**2


def check(value, name):
    if not value:
        raise AssertionError(name)
    CHECKS[name] += 1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def identity(st):
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def read(path, retain=True):
    path = str(path)
    check(path in PINS, 'declared_input')
    expected = PINS[path]
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        check(stat.S_ISREG(before.st_mode), 'regular_input')
        digest = hashlib.sha256()
        chunks = []
        size = 0
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
            if retain:
                chunks.append(chunk)
        after = os.fstat(stream.fileno())
    check(identity(before) == identity(after), 'unchanged_open_descriptor')
    check(size == expected['bytes'] and digest.hexdigest() == expected['sha256'], 'input_hash')
    return b''.join(chunks) if retain else None


def doc(path):
    return json.loads(read(path))


def write_file(name, raw, final=False):
    output = HERE / 'output'
    used = sum(p.stat().st_size for p in output.iterdir() if p.is_file())
    check(used + len(raw) <= (CAP if final else CAP - RESERVE), 'evidence_cap')
    check(shutil.disk_usage(HERE).free >= len(raw) + 32 * 1024**2, 'write_headroom')
    path = output / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def save(name, value, final=False):
    return write_file(name, encoded(value), final)


def unpack_words(raw, count):
    check(len(raw) == 8 * count, 'word_count')
    values = struct.unpack('<' + 'd' * count, raw)
    check(all(math.isfinite(x) for x in values), 'finite_words')
    return values


def common_ints(values):
    exponent = max(x.as_integer_ratio()[1].bit_length() - 1 for x in values)
    result = []
    for value in values:
        numerator, denominator = value.as_integer_ratio()
        result.append(numerator << (exponent - (denominator.bit_length() - 1)))
    return result, exponent


def float_down(value):
    result = float(value)
    if F.from_float(result) > value:
        result = math.nextafter(result, -math.inf)
    check(F.from_float(result) <= value, 'downward_rhs')
    return result


def word(value):
    return struct.pack('<d', value)


def q_values(model):
    network = model['network']
    return [x for a in range(3) for x in network['w2'][a] + [network['b2'][a]]]


def network_words(model):
    network = model['network']
    check(len(network['w1']) == 48 and all(len(r) == 85 for r in network['w1'])
          and len(network['b1']) == 48, 'encoder_shape')
    check(len(network['w2']) == 4 and all(len(r) == 48 for r in network['w2'])
          and len(network['b2']) == 4, 'head_shape')
    values = [x for r in network['w1'] for x in r] + network['b1']
    values += [x for r in network['w2'] for x in r] + network['b2']
    check(len(values) == 4324 and all(math.isfinite(x) and abs(x) <= 1e6 for x in values), 'network_admission')
    return [word(x) for x in values]


def parse_npy(raw):
    """Strict numeric one-dimensional NPY reader; never evaluates an object."""
    check(raw[:6] == b'\x93NUMPY', 'npy_magic')
    version = tuple(raw[6:8])
    check(version in ((1, 0), (2, 0), (3, 0)), 'npy_version')
    width = 2 if version == (1, 0) else 4
    length = int.from_bytes(raw[8:8 + width], 'little')
    check(length <= 4096, 'npy_header_cap')
    header = ast.literal_eval(raw[8 + width:8 + width + length].decode('utf8'))
    check(set(header) == {'descr', 'fortran_order', 'shape'} and header['fortran_order'] is False,
          'npy_header_schema')
    shape = header['shape']
    check(isinstance(shape, tuple) and len(shape) == 1 and type(shape[0]) is int and 0 <= shape[0] <= 4000000,
          'npy_shape')
    types = {'<f8': ('d', 8), '<i4': ('i', 4), '<i8': ('q', 8)}
    check(header['descr'] in types, 'npy_numeric_dtype')
    code, size = types[header['descr']]
    data = raw[8 + width + length:]
    check(len(data) == shape[0] * size, 'npy_payload_length')
    result = array(code)
    check(result.itemsize == size, 'native_array_size')
    result.frombytes(data)
    if sys.byteorder != 'little':
        result.byteswap()
    check(code != 'd' or all(math.isfinite(x) for x in result), 'npy_finite_values')
    return result


def parse_npz(raw):
    names = {'data', 'indices', 'indptr', 'shape', 'b', 'c', 'lower', 'upper',
             'aux_data', 'aux_indices', 'aux_indptr', 'aux_b'}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        check(len(infos) == 12 and {x.filename for x in infos} == {n + '.npy' for n in names}, 'npz_members')
        check(sum(x.file_size for x in infos) <= 64 * 1024**2, 'npz_uncompressed_cap')
        result = {name: parse_npy(archive.read(name + '.npy')) for name in sorted(names)}
    check(list(result['shape']) == [34876, 294], 'common_matrix_shape')
    check(len(result['indptr']) == 34877 and result['indptr'][0] == 0
          and result['indptr'][-1] == len(result['data']) == len(result['indices']), 'csr_extents')
    check(len(result['b']) == 34876 and len(result['c']) == len(result['lower']) == len(result['upper']) == 294,
          'lp_array_lengths')
    check(list(result['lower']) == [-16.] * 147 + [0.] * 147 and list(result['upper']) == [16.] * 294,
          'original_variable_bounds')
    check(list(result['c']) == [0.] * 147 + [1.] * 147, 'original_objective')
    check(len(result['aux_indptr']) == 296 and result['aux_indptr'][0] == 0
          and result['aux_indptr'][-1] == len(result['aux_data']) == len(result['aux_indices'])
          and len(result['aux_b']) == 295, 'separate_auxiliary_extents')
    return result


def csr_row(matrix, index):
    lo, hi = matrix['indptr'][index:index + 2]
    check(0 <= lo <= hi <= len(matrix['data']), 'csr_row_extent')
    columns = list(matrix['indices'][lo:hi])
    check(all(0 <= x < 294 for x in columns) and all(a < b for a, b in zip(columns, columns[1:])),
          'csr_unique_sorted_columns')
    values = matrix['data'][lo:hi]
    check(all(math.isfinite(x) and x != 0 for x in values), 'csr_nonzero_finite')
    return {column: value for column, value in zip(columns, values)}


def main():
    start = time.perf_counter()
    cpu_start = time.process_time()
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (120, 135))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def expired(signum, frame):
        raise TimeoutError('fixed retained-dual audit budget')

    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, 180)
    plan_raw = (HERE / 'PLAN.json').read_bytes()
    check(len(sys.argv) == 2 and sha(plan_raw) == sys.argv[1], 'explicit_plan_hash')
    plan = json.loads(plan_raw)
    check(plan['status'] == 'SEALED_BEFORE_RETAINED_DUAL_AUDIT', 'sealed_audit')
    PINS.update({p['path']: p for p in plan['inputs'] + plan['sources']})
    check(len(PINS) == len(plan['inputs']) + len(plan['sources']), 'unique_input_paths')
    roles = plan['roles']
    check(shutil.disk_usage(HERE).free >= 128 * 1024**2, 'initial_headroom')
    (HERE / 'output').mkdir(mode=0o700, exist_ok=False)
    save('STARTED.json', {'plan_sha256': sha(plan_raw), 'utc': datetime.now(timezone.utc).isoformat()})
    report = {'schema': 'hepta.terminal61.retained-dual-exact-l1.v1', 'status': 'RUNNING',
              'plan_sha256': sha(plan_raw), 'new_optimizer_calls': 0, 'new_model_calls': 0,
              'new_draws': 0, 'blind_results_accessed': False, 'certificate_qualified': False,
              'started_utc': datetime.now(timezone.utc).isoformat()}
    try:
        for path in PINS:
            read(path, retain=False)
        old_plan = doc(roles['compiler_plan'])
        old_map_result = doc(roles['compiler_result'])
        selection = doc(roles['selection'])
        seal = doc(roles['construction_seal'])
        target = doc(roles['target'])
        check(old_plan['final_delta'] == str(DELTA) and old_plan['internal_delta'] == str(2 * DELTA)
              and old_plan['per_q_epsilon'] == str(EPSILON), 'original_parameter_contract')
        check(old_map_result['inputs_unchanged'] and old_map_result['native_eligible']
              and old_map_result['candidate_optimizer_calls'] == 19
              and old_map_result['certificate_optimizer_calls'] == 5, 'completed_terminal_target_menu')
        check(target['index'] == 2 and target['target'] == old_plan['fixed_targets'][2]
              and target['construction_seal_sha256'] == sha(read(roles['construction_seal'])), 'selected_target_identity')
        check(target['target']['ordinal'] == 43 and target['target']['state'] == 19506
              and target['target']['action'] == 5, 'fixed_target_semantics')
        check(seal['fixed_targets'] == old_plan['fixed_targets']
              and old_map_result['common_action_constraints'] == 34876
              and old_map_result['constant_preservation_constraints'] == 38212, 'complete_target_order')
        candidate_raw = read(roles['candidate'])
        original_raw = read(roles['original'])
        check(sha(original_raw) == '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937',
              'true_trained_model')
        check(sha(candidate_raw) == 'b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921',
              'fixed_candidate_model')
        selected = selection['selected']
        check(selected['index'] == 2 and selected['candidate']['sha256'] == sha(candidate_raw)
              and selected['target_constraints']['sha256'] == sha(read(roles['target']))
              and selected['solver_output']['sha256'] == PINS[roles['solver']]['sha256']
              and old_map_result['selected_target_index'] == 2
              and old_map_result['selected_candidate']['sha256'] == sha(candidate_raw)
              and old_map_result['selection']['sha256'] == sha(read(roles['selection'])),
              'selection_candidate_and_solve_identity')
        original, candidate = json.loads(original_raw), json.loads(candidate_raw)
        old_words, new_words = network_words(original), network_words(candidate)
        check({k: v for k, v in original.items() if k != 'network'}
              == {k: v for k, v in candidate.items() if k != 'network'}, 'nonnetwork_unchanged')
        changed = [i for i, (a, b) in enumerate(zip(old_words, new_words)) if a != b]
        check(len(changed) == 61 and set(changed) <= ALLOW, 'accepted_61_word_domain')
        check(all(old_words[i] == new_words[i] for i in range(4324) if i not in ALLOW), 'all_4177_protected_words')
        old_q, new_q = q_values(original), q_values(candidate)
        check(len(old_q) == len(new_q) == 147 and max(abs(x) for x in old_q) < 1, 'q_vector_domain')
        increments = [F.from_float(b) - F.from_float(a) for a, b in zip(old_q, new_q)]
        upper = sum(abs(x) for x in increments)
        check(upper == UPPER and upper <= 128 and max(abs(x) for x in increments) <= 16,
              'exact_candidate_budgets_and_upper_bound')
        hidden_raw = read(roles['hidden'])
        check(seal['hidden']['path'] == roles['hidden'] and seal['descriptions']['path'] == roles['descriptions']
              and seal['common_lp']['path'] == roles['matrix'], 'constructor_array_binding')
        hidden = array('d')
        hidden.frombytes(hidden_raw)
        if sys.byteorder != 'little':
            hidden.byteswap()
        check(len(hidden) == 29215 * 48 and all(math.isfinite(x) and abs(x) <= 1 for x in hidden),
              'all_actual_hidden_words')
        hidden_int, hidden_exp = common_ints(hidden)
        descriptions = json.loads(gzip.decompress(read(roles['descriptions'])))
        locations = descriptions['state_locations']
        check(len(locations) == 29215 and len(descriptions['rows']) == 34876, 'original_state_and_action_counts')
        preservation = descriptions['rows']
        check(all(d['kind'] == 'preservation' for d in preservation), 'common_preservation_only')
        check(len(target['action_comparisons']) == 2 and len(target['constant_comparisons']) == 2,
              'explicit_selected_target_insertion')
        actions = preservation + target['action_comparisons']
        constants = descriptions['fixed_comparisons'] + target['constant_comparisons']
        check(len(actions) == 34878 and len(constants) == 38214, 'selected_system_counts')
        witness_contexts, witness_seen = {}, set()
        check([item['index'] for item in plan['negative_witnesses']] == [1,13,14,16,20], 'fixed_negative_certificate_menu')
        for item in plan['negative_witnesses']:
            compressed = read(item['path'])
            raw = gzip.decompress(compressed)
            check(len(raw) == item['uncompressed_bytes'] and sha(raw) == item['uncompressed_sha256'], 'negative_witness_raw_identity')
            witness = json.loads(raw)
            check(witness['target_index'] == item['index'] and len(witness['rows']) == 99
                  and witness['original_delta'] == str(DELTA) and witness['epsilon'] == str(EPSILON), 'negative_witness_fixed_contract')
            for sid, context in witness['contexts'].items():
                if sid in witness_contexts:
                    check(witness_contexts[sid] == context, 'shared_negative_contexts_identical')
                witness_contexts[sid] = context
        check(len(witness_contexts) == 302, 'all_negative_source_contexts')
        scores = [None] * 29215
        legal = [None] * 29215
        baselines = [None] * 29215
        safe = [None] * 29215
        extraction = doc(roles['extraction'])
        check(extraction['rows'] == 29215 and extraction['worlds'] == 64 and len(extraction['calls']) == 32,
              'original_feature_scope')
        global_index = 0
        for pair, call in enumerate(extraction['calls']):
            check(call['ordinals'] == [2 * pair, 2 * pair + 1], 'original_feature_pair_order')
            request_raw = gzip.decompress(read(call['request']['path']))
            response_raw = gzip.decompress(read(call['response']['path']))
            check(sha(request_raw) == call['request_sha256'] and sha(response_raw) == call['response_sha256'],
                  'original_feature_message_bytes')
            request, response = json.loads(request_raw), json.loads(response_raw)
            check(response['request_sha256'] == sha(request_raw) and request['original_json'].encode() == original_raw
                  and request['candidate_json'].encode() == original_raw, 'native_noop_feature_source')
            check(request['expected_implementation_sha256'] == response['source_identity']['implementation_sha256']
                  == '052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1', 'qualified_feature_reader')
            check(sha(request['environment_reference_json'].encode()) == response['environment_reference_sha256']
                  == '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7', 'fixed_reference_law')
            check(len(response['worlds']) == 2 and response['quality']['complete_requested_cohort_evaluated'],
                  'complete_feature_response')
            for ordinal, world in zip(call['ordinals'], response['worlds']):
                mask = json.loads(gzip.decompress(read(seal['safe_actions'][ordinal]['path'])))
                check(mask['ordinal'] == ordinal and len(mask['states']) == len(world['rows']), 'world_safe_mask')
                for local_index, row in enumerate(world['rows']):
                    sid = global_index
                    global_index += 1
                    check(locations[sid] == [ordinal, local_index] and row['native_state_index'] == local_index,
                          'native_state_order')
                    check(bytes.fromhex(row['feature_hidden_f64_le_hex']) == hidden_raw[384 * sid:384 * (sid + 1)],
                          'actual_feature_hidden_bytes')
                    check(row['feature_scores_bit_identical_to_native_node']
                          and row['baseline_scores_f64_le_hex'] == row['candidate_scores_f64_le_hex'],
                          'baseline_score_words')
                    observed = unpack_words(bytes.fromhex(row['baseline_scores_f64_le_hex']), 6)
                    mask_legal = row['legal']
                    check(len(mask_legal) == 6 and all(type(x) is bool for x in mask_legal), 'legal_action_schema')
                    selected = max((a for a in range(6) if mask_legal[a]), key=lambda a: (observed[a], -a))
                    check(selected == row['baseline_action'] == row['candidate_action'], 'exact_native_argmax_order')
                    item = mask['states'][local_index]
                    check(item['global_state_index'] == sid and item['native_state_index'] == local_index
                          and item['baseline'] == selected and item['legal'] == mask_legal
                          and selected in item['safe_actions'], 'safe_mask_state_binding')
                    check(sha(json.dumps(row['state'], sort_keys=True, separators=(',', ':')).encode())
                          == item['canonical_state_json_sha256'], 'state_semantic_identity')
                    allowed = {a for a in range(6) if mask_legal[a]}
                    check(set(item['actions']) == {str(a) for a in allowed}, 'terminal_mask_full_legal_menu')
                    rebuilt_safe = set()
                    for action in sorted(allowed):
                        record = item['actions'][str(action)]
                        linear, ndu = tuple(map(F, record['linear'])), tuple(map(F, record['ndu_c0']))
                        check(len(linear) == len(ndu) == 2 and linear[0] <= linear[1] and ndu[0] <= ndu[1],
                              'terminal_mask_advantage_intervals')
                        if action == selected:
                            check(linear == ndu == (F(0), F(0)), 'old_action_exact_zero')
                        admitted = action == selected or action in (4,5) and linear[0] >= 0 and ndu[0] >= 0
                        check(record['admitted'] is admitted, 'terminal_mask_admission_predicate')
                        if admitted:rebuilt_safe.add(action)
                    check(set(item['safe_actions']) == rebuilt_safe, 'original_terminal_safe_intersection')
                    if str(sid) in witness_contexts:
                        context = witness_contexts[str(sid)]
                        check(context['location'] == [ordinal,local_index]
                              and context['hidden_f64le'] == row['feature_hidden_f64_le_hex']
                              and context['scores_f64le'] == row['baseline_scores_f64_le_hex']
                              and context['state_record'] == item, 'negative_certificate_actual_native_source_words')
                        witness_seen.add(str(sid))
                    scores[sid], legal[sid], baselines[sid], safe[sid] = observed, mask_legal, selected, set(item['safe_actions'])
            del request, response, request_raw, response_raw, mask, world, row
        check(global_index == 29215, 'complete_feature_rows')
        check(witness_seen == set(witness_contexts), 'all302_negative_contexts_read_from_original_streams')
        for description in preservation + descriptions['fixed_comparisons']:
            sid, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
            check(description['kind'] == 'preservation' and winner == baselines[sid] and opponent not in safe[sid]
                  and legal[sid][winner] and legal[sid][opponent], 'preservation_semantics')
        target_state, target_action = target['target']['state'], target['target']['action']
        check(target_action in safe[target_state] and legal[target_state][target_action], 'target_terminal_safe')
        target_all = target['action_comparisons'] + target['constant_comparisons']
        check({d['opponent'] for d in target_all} == {a for a in range(6) if legal[target_state][a] and a != target_action}
              and len({d['opponent'] for d in target_all}) == len(target_all), 'all_target_opponents')
        for description in target_all:
            check(description['state'] == target_state and description['winner'] == target_action
                  and description['kind'] == 'improvement', 'target_row_semantics')
        for description in constants:
            sid, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
            check(winner in (0, 4, 5) and opponent in (0, 4, 5)
                  and (scores[sid][winner], -winner) > (scores[sid][opponent], -opponent), 'immutable_terminal_order')

        old_int, old_exp = common_ints(old_q)
        new_int, new_exp = common_ints(new_q)
        terminal_exp = max(x.as_integer_ratio()[1].bit_length() - 1
                           for row in scores for x in (row[0], row[4], row[5]))
        score_exp = max(hidden_exp + old_exp, hidden_exp + new_exp, terminal_exp, 35)
        bias = 1 << hidden_exp

        def exact_scores(head, exponent):
            result = []
            shift = score_exp - hidden_exp - exponent
            for sid, observed in enumerate(scores):
                values = []
                for action in range(6):
                    if action in (1, 2, 3):
                        offset = 49 * (action - 1)
                        numerator = sum(hidden_int[48 * sid + j] * head[offset + j] for j in range(48))
                        numerator += bias * head[offset + 48]
                        values.append(numerator << shift)
                    else:
                        numerator, denominator = observed[action].as_integer_ratio()
                        values.append(numerator << (score_exp - (denominator.bit_length() - 1)))
                result.append(values)
            return result

        old_scores = exact_scores(old_int, old_exp)
        new_scores = exact_scores(new_int, new_exp)
        margin = 1 << (score_exp - 20)
        epsilon = 1 << (score_exp - 35)

        def coefficients(description):
            sid, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
            result = {}
            for action, sign in ((opponent, 1), (winner, -1)):
                if action in (1, 2, 3):
                    base = 49 * (action - 1)
                    for j in range(48):
                        value = hidden[48 * sid + j]
                        if value:
                            result[base + j] = sign * value
                    result[base + 48] = float(sign)
            return result

        def rhs_numerator(description):
            sid, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
            count_q = int(winner in (1, 2, 3)) + int(opponent in (1, 2, 3))
            return old_scores[sid][winner] - old_scores[sid][opponent] - margin - count_q * epsilon

        matrix = parse_npz(read(roles['matrix']))
        for index, description in enumerate(descriptions['rows']):
            actual = csr_row(matrix, index)
            expected = coefficients(description)
            check({k: word(v) for k, v in actual.items()} == {k: word(v) for k, v in expected.items()},
                  'all_original_action_matrix_coefficients')
            internal = F(rhs_numerator(description) - margin, 1 << score_exp)
            check(word(matrix['b'][index]) == word(float_down(internal)), 'all_original_internal_rhs')
        target_matrix = target['target_matrix']
        check(target_matrix['shape'] == [2, 294] and len(target_matrix['indptr']) == 3
              and target_matrix['indptr'][0] == 0
              and target_matrix['indptr'][-1] == len(target_matrix['data']) == len(target_matrix['indices'])
              and len(target_matrix['b']) == 2, 'target_matrix_schema')
        for index, description in enumerate(target['action_comparisons']):
            actual = csr_row(target_matrix, index)
            check({k: word(v) for k, v in actual.items()} == {k: word(v) for k, v in coefficients(description).items()},
                  'selected_target_matrix_coefficients')
            internal = F(rhs_numerator(description) - margin, 1 << score_exp)
            check(word(target_matrix['b'][index]) == word(float_down(internal)), 'selected_target_internal_rhs')
        aux = []
        aux_matrix = {'data':matrix['aux_data'],'indices':matrix['aux_indices'],'indptr':matrix['aux_indptr']}
        for index in range(295):
            expected = ({index // 2: 1. if index % 2 == 0 else -1., 147 + index // 2: -1.}
                        if index < 294 else {j: 1. for j in range(147, 294)})
            bound = 0 if index < 294 else 128
            check(csr_row(aux_matrix, index) == expected and matrix['aux_b'][index] == float(bound),
                  'all_original_auxiliary_rows')
            aux.append((expected, bound << score_exp))
        solver_raw = gzip.decompress(read(roles['solver']))
        check(len(solver_raw) == plan['solver_uncompressed']['bytes']
              and sha(solver_raw) == plan['solver_uncompressed']['sha256'], 'retained_solver_raw_identity')
        solver = json.loads(solver_raw)
        check(solver['success'] is True and solver['status'] == 0, 'retained_solver_success')
        check(isinstance(solver.get('ineqlin'), dict) and isinstance(solver['ineqlin'].get('marginals'), list),
              'retained_marginals_present')
        marginals = solver['ineqlin']['marginals']
        check(len(marginals) == 35173 and all(type(x) in (int, float) and math.isfinite(float(x)) for x in marginals),
              'retained_full_marginal_vector')
        check(len(solver['x']) == 294 and all(math.isfinite(float(x)) for x in solver['x']), 'retained_primal_vector')
        check(all(word(old_q[j] + float(solver['x'][j])) == word(new_q[j]) for j in range(147)),
              'retained_solution_serializes_fixed_candidate')
        original_dual_bytes = b''.join(word(float(x)) for x in marginals)
        dual = [min(float(x), 0.) for x in marginals]
        dual_int, dual_exp = common_ints(dual)
        dual_pin = write_file('RETAINED_MARGINALS.f64le', original_dual_bytes)
        positive_clamps = sum(float(x) > 0 for x in marginals)
        support = []
        contexts = {}
        transpose = [0] * 294
        dual_rhs = 0
        all_rows_hash = hashlib.sha256()
        exact_slacks_hash = hashlib.sha256()
        min_slack = None
        for index in range(35173):
            if index < 34878:
                description = actions[index]
                coeff = coefficients(description)
                bound = rhs_numerator(description)
                sid, winner, opponent = (description[k] for k in ('state', 'winner', 'opponent'))
                count_q = int(winner in (1, 2, 3)) + int(opponent in (1, 2, 3))
                slack = new_scores[sid][winner] - new_scores[sid][opponent] - margin - count_q * epsilon
                check(slack >= 0, 'all_serialized_original_margin_constraints')
                min_slack = slack if min_slack is None else min(min_slack, slack)
                exact_slacks_hash.update(encoded({'row': index, 'slack': str(F(slack, 1 << score_exp))}))
            else:
                aux_index = index - 34878
                coeff, bound = aux[aux_index]
                description = {'kind': 'auxiliary', 'auxiliary_index': aux_index}
                if aux_index < 294:
                    j, sign = aux_index // 2, 1 if aux_index % 2 == 0 else -1
                    check(sign * increments[j] - abs(increments[j]) <= 0, 'candidate_abs_auxiliary')
                else:
                    check(upper <= 128, 'candidate_sum_auxiliary')
            row_record = {'index': index, 'description': description,
                          'coefficients_f64le': [[j, word(v).hex()] for j, v in sorted(coeff.items())],
                          'original_rhs': str(F(bound, 1 << score_exp))}
            all_rows_hash.update(encoded(row_record))
            yi = dual_int[index]
            if not yi:
                continue
            check(yi < 0, 'proposal_dual_nonpositive')
            dual_rhs += yi * bound
            for column, value in coeff.items():
                numerator, denominator = value.as_integer_ratio()
                numerator <<= hidden_exp - (denominator.bit_length() - 1)
                transpose[column] += numerator * yi
            support_row = dict(row_record, marginal_f64le=word(float(marginals[index])).hex(),
                               dual=str(F(yi, 1 << dual_exp)))
            support.append(support_row)
            if index < 34878 and str(description['state']) not in contexts:
                sid = description['state']
                contexts[str(sid)] = {'location': locations[sid], 'hidden_f64le': hidden_raw[384 * sid:384 * (sid + 1)].hex(),
                                      'native_scores_f64le': b''.join(word(x) for x in scores[sid]).hex(),
                                      'legal': legal[sid], 'baseline': baselines[sid],
                                      'terminal_safe_actions': sorted(safe[sid])}
        transpose_exp = hidden_exp + dual_exp
        residual = [(0 if j < 147 else 1 << transpose_exp) - transpose[j] for j in range(294)]
        term_rhs = F(dual_rhs, 1 << (score_exp + dual_exp))
        term_box = -16 * F(sum(abs(x) for x in residual[:147]), 1 << transpose_exp)
        term_auxiliary = 128 * F(min(0, min(residual[147:])), 1 << transpose_exp)
        raw_lower = term_rhs + term_box + term_auxiliary
        lower = max(F(0), raw_lower)
        check(lower <= upper, 'lower_does_not_exceed_feasible_upper')
        gap = upper - lower
        bound = {'rhs_term': str(term_rhs), 'increment_box_correction': str(term_box),
                 'auxiliary_simplex_correction': str(term_auxiliary), 'raw_lower': str(raw_lower),
                 'nonnegative_lower': str(lower), 'upper': str(upper), 'gap': str(gap),
                 'relative_gap': str(gap / upper),
                 'display': {k: float(v) for k, v in [('raw_lower', raw_lower), ('lower', lower), ('upper', upper),
                                                      ('gap', gap), ('relative_gap', gap / upper)]}}
        certificate = {'schema': 'hepta.terminal61.l1-support-certificate.v1', 'plan_sha256': sha(plan_raw),
                       'solver': PINS[roles['solver']], 'candidate': PINS[roles['candidate']],
                       'original': PINS[roles['original']], 'target': target,
                       'original_delta': str(DELTA), 'roundoff_per_q': str(EPSILON),
                       'preservation_count': 34876, 'action_count': 34878, 'auxiliary_count': 295,
                       'complete_inequality_count': 35173, 'complete_constant_count': 38214,
                       'removed_original_target_rows': [],
                       'inserted_selected_target_rows': [34876, 34877],
                       'selected_auxiliary_rows_begin': 34878, 'separate_auxiliary_rows_begin': 0,
                       'old_q_f64le': b''.join(word(x) for x in old_q).hex(),
                       'candidate_q_f64le': b''.join(word(x) for x in new_q).hex(),
                       'retained_marginal_words': dual_pin, 'positive_marginals_clamped': positive_clamps,
                       'proposal_rule': 'Each exact retained F64 marginal clipped to nonpositive; no other transformation.',
                       'contexts': contexts, 'support_rows': support,
                       'transpose_times_dual': [str(F(x, 1 << transpose_exp)) for x in transpose],
                       'residual': [str(F(x, 1 << transpose_exp)) for x in residual],
                       'all_selected_rows_sha256': all_rows_hash.hexdigest(),
                       'all_candidate_action_slacks_sha256': exact_slacks_hash.hexdigest(),
                       'minimum_candidate_action_slack': str(F(min_slack, 1 << score_exp)),
                       'bound': bound,
                       'scope': 'Fixed T target and TRAIN terminal-preserving sufficient affine class; not value/L0/global-network optimality.'}
        certificate_pin = save('EXACT_CERTIFICATE.json', certificate)
        report.update(status='EXACT_RETAINED_DUAL_BOUND', certificate_qualified=True, certificate=certificate_pin,
                      bound=bound, nonzero_support=len(support), support_states=len(contexts),
                      positive_marginals_clamped=positive_clamps,
                      support_action_rows=sum(r['index'] < 34878 for r in support),
                      support_auxiliary_rows=sum(r['index'] >= 34878 for r in support),
                      complete_inequalities=35173, candidate_action_rows=34878, constants=38214,
                      protected_words=4177, changed_words=61,
                      retained_solver_objective_display=solver['fun'],
                      negative_certificate_source_contexts_verified=len(witness_seen),
                      negative_certificate_source_slice_readback_completed=True,
                      original_margin_certificate=True, internal_double_margin_used_for_lower_bound=False)
    except Exception as exc:
        report.update(status='AUDIT_FAILED', certificate_qualified=False,
                      failure={'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()})
    finally:
        try:
            for path in PINS:
                read(path, retain=False)
            check((HERE / 'PLAN.json').read_bytes() == plan_raw, 'plan_bytes_unchanged')
            report['all_sources_and_inputs_unchanged'] = True
        except Exception as exc:
            report.update(status='AUDIT_FAILED', certificate_qualified=False, all_sources_and_inputs_unchanged=False,
                          final_identity_error={'type': type(exc).__name__, 'message': str(exc)})
        signal.setitimer(signal.ITIMER_REAL, 0)
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(),
                      elapsed_seconds=time.perf_counter() - start, cpu_seconds=time.process_time() - cpu_start,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      checks=sum(CHECKS.values()), check_counts=dict(sorted(CHECKS.items())))
        pin = save('RESULT.json', report, final=True)
        print(json.dumps({'result': pin, 'status': report['status'], 'bound': report.get('bound'),
                          'checks': report['checks'], 'elapsed_seconds': report['elapsed_seconds']}, sort_keys=True))
    return 0 if report['certificate_qualified'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
