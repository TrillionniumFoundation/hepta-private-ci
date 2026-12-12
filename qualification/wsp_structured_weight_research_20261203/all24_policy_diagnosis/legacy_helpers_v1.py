"""Independent stored-word readout and Fraction-DP checks for two fixed graphs.

Uses the previously qualified pure integer RNE64 reader. The hidden arrays and
fixed-B scores are archived inputs; native gate hashes must match them after
the native gate itself recomputes H and all four readout rows. No new hidden
forward or exp is performed here. This is a development mechanical check.
"""
import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
from fractions import Fraction as F

PROFILE = 'original-trunk.fixed-B49.q147.v1'
OBJECTIVE = 'hepta.renewal.six-tick.stored-f64-dyadic-additive-no-renormalization.v1'
NATIVE_SOURCE = '9f982bf53888659921042a7e5aad513f9136564829339a7a87f2f44523fca74e'
RN_SOURCE = '96e48772b6d9577f46c7b210891091a66b8556b74e93d27bb372848d34fedfae'


def need(ok, text):
    if not ok:
        raise ValueError(text)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def framed(domain, parts):
    d = domain.encode()
    out = struct.pack('<Q', len(d)) + d + struct.pack('<Q', len(parts))
    for part in parts:
        out += struct.pack('<Q', len(part)) + part
    return sha(out)


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, 'duplicate JSON key')
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def verify_raw_payload(raw):
    """Remove one top-level field without changing any Rust float spelling."""
    need(raw.endswith(b'\n') and raw[:-1].isascii(), 'canonical single-line ASCII Rust response')
    text = raw[:-1].decode()
    decoder = json.JSONDecoder(object_pairs_hook=unique)
    need(text[:1] == '{' and text[-1:] == '}', 'complete object response')
    pos, parts, keys = 1, [], []
    payload = None
    while pos < len(text) - 1:
        start = pos
        key, pos = decoder.raw_decode(text, pos)
        need(type(key) is str and text[pos] == ':', 'top-level key syntax')
        value, pos = decoder.raw_decode(text, pos + 1)
        need(key not in keys, 'top-level duplicate')
        keys.append(key)
        if key == 'complete_result_payload_sha256':
            need(type(value) is str and len(value) == 64, 'complete result digest')
            payload = value
        else:
            parts.append(text[start:pos])
        if text[pos] == '}':
            need(pos == len(text) - 1, 'trailing native output')
            break
        need(text[pos] == ',', 'top-level separator')
        pos += 1
    need(keys == sorted(keys) and payload is not None, 'sorted native serialization')
    need(sha(('{' + ','.join(parts) + '}').encode()) == payload, 'exact original serialized result payload')
    return parse(raw)


def word(value):
    return struct.unpack('<Q', struct.pack('<d', float(value)))[0]


def value(word):
    return struct.unpack('<d', struct.pack('<Q', word))[0]


def exact(word):
    return F.from_float(value(word))


def scalar(value):
    if not value:
        return {'coefficient_hex': '0', 'exponent': 0}
    n, d = value.numerator, value.denominator
    need(d & (d - 1) == 0, 'dyadic value')
    trailing = (abs(n) & -abs(n)).bit_length() - 1
    return {'coefficient_hex': ('-' if n < 0 else '') + format(abs(n) >> trailing, 'x'),
            'exponent': trailing - (d.bit_length() - 1)}


def unscalar(data):
    need(type(data) is dict and set(data) == {'coefficient_hex', 'exponent'}, 'exact scalar shape')
    n, e = int(data['coefficient_hex'], 16), data['exponent']
    need(type(e) is int and -16384 <= e <= 16384, 'bounded scalar exponent')
    return F(n << e) if e >= 0 else F(n, 1 << -e)


def typed(item):
    if type(item) is float:
        return ['f64', format(word(item), '016x')]
    if type(item) is list:
        return ['array', [typed(x) for x in item]]
    if type(item) is dict:
        return ['object', [[key, typed(item[key])] for key in sorted(item)]]
    need(item is None or type(item) in (str, int, bool), 'closed JSON tree')
    return [type(item).__name__, item]


def load_reader(path):
    need(sha(path.read_bytes()) == RN_SOURCE, 'frozen independent integer reader')
    spec = importlib.util.spec_from_file_location('independent_integer_rn', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def head(model):
    network = model['network']
    need(len(network['w2']) == len(network['b2']) == 4 and all(len(r) == 48 for r in network['w2']), 'complete head')
    return [word(v) for row, bias in zip(network['w2'], network['b2']) for v in [*row, bias]]


def apply_one_add(parent, program, rn, work):
    need(len(program) == 1, 'one Q147 instruction')
    instruction = program[0]
    need(instruction['target'] == 'readout' and instruction['rect'] == [0, 3, 0, 49], 'only Q147')
    operation = instruction['operation']
    need(set(operation) == {'opcode', 'alpha_word', 'delta_words'} and operation['opcode'] == 'add' and operation['alpha_word'] == '3ff0000000000000', 'exact single add program')
    deltas = [rn.word_from_hex(x) for x in operation['delta_words']]
    need(len(deltas) == 147, 'complete proposed delta')
    original = head(parent)
    proposed = [rn.exact_add(x, rn.exact_mul(rn.POS_ONE, delta)) for x, delta in zip(original[:147], deltas)] + original[147:]
    work['independent_isa_rne_mul'] += 147
    work['independent_isa_rne_add'] += 147
    candidate = copy.deepcopy(parent)
    for row in range(3):
        candidate['network']['w2'][row] = [value(w) for w in proposed[row*49:row*49+48]]
        candidate['network']['b2'][row] = value(proposed[row*49+48])
    return candidate, original, proposed


def exact_dp(graph, actions, work):
    n = len(graph['states'])
    vals = [None] * n
    for i in reversed(graph['order']):
        action = actions[i]
        need(graph['masks'][i][action], 'legal derived policy')
        if action in (0, 4, 5):
            vals[i] = F.from_float(float(graph['terminal'][i][action]))
        else:
            total = F(0)
            for p, successor, fee in graph['edges'][i][action-1]:
                need(vals[successor] is not None, 'forward DAG dependency')
                total += F.from_float(p) * (vals[successor] - F.from_float(fee))
                work['independent_exact_dp_edge_terms'] += 1
            vals[i] = total
        work['independent_exact_dp_states'] += 1
    work['independent_exact_dp_calls'] += 1
    return vals


def value_trace(values, ids):
    parts = []
    for i, (v, state_id) in enumerate(zip(values, ids)):
        s = scalar(v)
        parts.append(framed('hepta.weight.exact-policy-value-state.v1', [struct.pack('<Q', i), state_id.encode(), s['coefficient_hex'].encode(), struct.pack('<q', s['exponent'])]).encode())
    return framed('hepta.weight.exact-policy-values.v1', parts)


def check_budget(plan, original, proposed):
    distance = sum(((exact(b)-exact(a))**2 for a, b in zip(original, proposed)), F(0))
    radius = sum((exact(w)**2 for w in original[:147]), F(0)) / 4
    budget = plan['candidate_budget']
    need(unscalar(budget['head_anchor_squared_distance']) == distance and unscalar(budget['head_budget_squared']) == radius, 'independent exact Q-only budget')
    need(distance <= radius and budget['head_budget_pass'] is True and budget['structure_budget_pass'] is True, 'stored-word budget admission')
    need(unscalar(budget['structure_anchor_squared_distance']) == 0 and unscalar(budget['combined_anchor_squared_distance']) == distance, 'trunk unchanged exact cost')
    return {'head_cost': scalar(distance), 'head_radius_squared': scalar(radius)}


def check_halfspaces(problem, plan, original, proposed, work):
    need(problem[:8] == b'HNPLAN01', 'bound affine packet')
    dim, rows = struct.unpack_from('<II', problem, 8)
    need(dim == 147 and len(problem) == 16 + rows*148*8, 'affine packet extent')
    delta = [exact(b)-exact(a) for a, b in zip(original[:147], proposed[:147])]
    slacks = []
    for row in range(rows):
        words = struct.unpack_from('<148Q', problem, 16 + row*148*8)
        slack = -exact(words[0])
        for a, d in zip(words[1:], delta):
            slack += exact(a)*d
            work['independent_exact_affine_products'] += 1
        slacks.append(slack)
    negative = [i for i, x in enumerate(slacks) if x < 0]
    witness = min(range(rows), key=lambda i: slacks[i])
    native = plan['stored_candidate_halfspaces']
    need(native['rows_verified'] == rows and native['negative_rows'] == negative and native['negative_row_count'] == len(negative), 'complete affine slack signs')
    need(native['zero_row_count'] == sum(x == 0 for x in slacks) and native['minimum_row'] == witness and unscalar(native['minimum_slack']) == slacks[witness], 'exact affine minimum')
    need(native['exact_stored_candidate_satisfies_supplied_halfspaces'] == (not negative), 'halfspace scope')
    return {'rows': rows, 'negative_rows': negative, 'minimum_slack': scalar(slacks[witness])}


def verify_world(world_dir, report_raw, rn, output):
    request_raw = (world_dir / 'REQUEST.private.json').read_bytes()
    request = parse(request_raw)
    report = verify_raw_payload(report_raw)
    need(report['request_sha256'] == sha(request_raw) and report['named_source_binding_sha256'] == NATIVE_SOURCE, 'native request/source identity')
    need(report['named_source_binding_is_complete_execution_closure'] is False, 'compiler closure scope')
    need(report['planning_profile'] == PROFILE and report['gate_identity']['objective_profile'] == OBJECTIVE, 'fixed representation/objective profile')
    for flag in ['production_eligible', 'source_modified', 'durable_receipt', 'live_pointer_changed', 'caller_supplied_program_accepted', 'summary_semantic_derivation_verified', 'semantic_law_verified', 'market_objective_verified', 'NDU_general_verified', 'exact_nonconvex_global_optimality_verified', 'feature_origin_verified_here', 'arbitrary_mid_episode_policy_switching_authorized']:
        need(report[flag] is False, 'unsupported claim: ' + flag)
    parent_raw = bytes.fromhex(request['anchor']['bytes_hex'])
    parent = parse(parent_raw)
    final_raw = bytes.fromhex(report['final_checkpoint_hex'])
    need(sha(parent_raw) == request['anchor']['sha256'] == report['anchor_checkpoint_sha256'] == report['session_parent_sha256'], 'complete same original parent')
    need(sha(final_raw) == report['final_sha256'], 'complete final artifact')
    final_model = parse(final_raw)
    inspection_raw = bytes.fromhex(report['inspection']['serialized_checkpoint_hex'])
    need(sha(inspection_raw) == report['inspection']['serialized_checkpoint_sha256'] and typed(parse(inspection_raw)) == typed(parent), 'inspected complete typed tree')
    work = {key: 0 for key in ['independent_isa_rne_mul', 'independent_isa_rne_add', 'independent_exact_affine_products', 'independent_exact_dp_calls', 'independent_exact_dp_states', 'independent_exact_dp_edge_terms', 'independent_readout_rne_mul', 'independent_readout_rne_add', 'independent_q_score_rows', 'hidden_forward_calls', 'new_exp_calls', 'new_qr_calls']}
    outcome = {'world': world_dir.name, 'status': report['status'], 'accepted': report['accepted'], 'work': work, 'native_QR_invocations': report['optimizer_invocations'], 'native_full_transaction_invocations': report['full_transaction_invocations'], 'old_candidate_parameters_loaded_for_selection_only': True}
    plan = report['planning']
    if not plan['proposal_ready']:
        need(report['status'] == 'PLANNING_ABSTAINED_PARENT_RETAINED' and report['transaction'] is None and report['full_transaction_invocations'] == 0, 'abstention stage')
        need(not report['accepted'] and final_raw == parent_raw and report['transaction_rollback_verified'] is False, 'abstention is not observed rollback')
        outcome.update(full_value_gate_exercised=False, abstention=plan['abstention'], native_hidden_rows=0, native_head_rows=0, native_exact_DP_calls=0)
        return outcome
    program = plan['program']
    need(sha(canonical(program)) == plan['program_sha256'] == report['program_sha256'], 'single generated program identity')
    candidate, original, proposed = apply_one_add(parent, program, rn, work)
    outcome['exact_budget'] = check_budget(plan, original, proposed)
    outcome['exact_halfspaces'] = check_halfspaces((world_dir/'PROBLEM.hnplan').read_bytes(), plan, original, proposed, work)
    transaction = report['transaction']
    need(report['candidate_identity_join_verified'] is True and report['planned_candidate_sha256'] == plan['planned_candidate_sha256'] == report['actual_candidate_sha256'] == transaction['candidate_sha256'], 'internal planned/actual candidate identity')
    gate = transaction['gate']
    need(type(gate) is dict, 'a non-abstained real qualification must exercise the actual full gate')
    graph = parse((world_dir/'GRAPH.json').read_bytes())
    n = len(graph['states'])
    hidden_raw = (world_dir/'ORIGINAL_H.f64le').read_bytes()
    need(gate['parent_hidden_f64_le_sha256'] == sha(hidden_raw) == gate['candidate_hidden_f64_le_sha256'] and gate['candidate_hidden_reused_from_current_parent'] is True, 'native complete-trunk H matches frozen original source49')
    need(gate['hidden_forwards'] == n and gate['head_forwards'] == 2*n and gate['exact_policy_evaluations'] == 2, 'actual native work')
    need(gate['candidate_charge_column_is_canonical_zero'] is False and gate['candidate_conditional_x3_invariance'] is False, 'original charge representation is retained')
    hidden = list(struct.iter_unpack('<49Q', hidden_raw))
    saved_logits = list(struct.iter_unpack('<4Q', (world_dir/'ORIGINAL_KEEP_logits.f64le').read_bytes()))
    saved_scores = list(struct.iter_unpack('<6Q', (world_dir/'ORIGINAL_KEEP_scores.f64le').read_bytes()))
    saved_actions = list(struct.unpack('<'+'q'*n, (world_dir/'ORIGINAL_KEEP_actions.i64le').read_bytes()))
    actions, traces = [], []
    for label, coefficients in [('parent', original), ('candidate', proposed)]:
        policy, trace, counter = [], bytearray(), {}
        for i, h in enumerate(hidden):
            q = [rn.full_row_score(coefficients[j*49:(j+1)*49], h, counter) for j in range(3)]
            if label == 'parent':
                need(q == list(saved_logits[i][:3]), 'independent parent Q storage words')
            # B49 and every trunk word are unchanged. Archived B/exp scores are
            # admitted only after the new native parent+candidate full trace joins.
            logits = q + [saved_logits[i][3]]
            scores = [saved_scores[i][0], *q, saved_scores[i][4], saved_scores[i][5]]
            mask = sum(int(x) << a for a, x in enumerate(graph['masks'][i]))
            policy.append(rn.first_index_argmax(scores, mask))
            trace.extend(struct.pack('<10Q', *(logits+scores)))
        work['independent_readout_rne_mul'] += counter['exact_mul_calls']
        work['independent_readout_rne_add'] += counter['exact_add_calls']
        work['independent_q_score_rows'] += counter['full_rows_completed']
        trace_sha = framed('hepta.weight.frozen-hidden.logits4-scores6.f64-le.v1', [bytes(trace)])
        need(gate[label+'_logit_score_trace_sha256'] == trace_sha and gate[label+'_actions'] == policy, 'complete native '+label+' readout/actions')
        if label == 'parent':
            need(policy == saved_actions, 'original parent policy')
        actions.append(policy)
        traces.append(trace_sha)
    before = exact_dp(graph, actions[0], work)
    after = exact_dp(graph, actions[1], work)
    ids = request['gate']['state_ids']
    need(gate['parent_exact_values_trace_sha256'] == value_trace(before, ids) and gate['candidate_exact_values_trace_sha256'] == value_trace(after, ids), 'complete independent exact value vectors')
    gains = [b-a for a,b in zip(before, after)]
    negative = [i for i,v in enumerate(gains) if v < 0]
    positive = sum(v > 0 for v in gains)
    equal = sum(v == 0 for v in gains)
    root = graph['initial']
    expected_accept = gains[root] > 0 and not negative
    need(gate['positive_states'] == positive and gate['equal_states'] == equal and [x['state_index'] for x in gate['negative_states']] == negative, 'all-state exact floor classification')
    for entry in gate['negative_states']:
        i = entry['state_index']
        need(entry['state_id'] == ids[i] and unscalar({k:entry[k] for k in ('coefficient_hex', 'exponent')}) == gains[i], 'exact negative witness')
    for key, v in [('parent_root_value', before[root]), ('candidate_root_value', after[root]), ('root_gain', gains[root])]:
        need(unscalar(gate[key]) == v, 'exact root value '+key)
    need(gate['strict_root_gain'] == (gains[root] > 0) and gate['all_states_nondecreasing'] == (not negative) and gate['require_all_states_nondecreasing'] is True, 'fixed strict0 and all-state gates')
    need(gate['accepted'] == transaction['accepted'] == report['accepted'] == expected_accept, 'same candidate exact decision')
    if expected_accept:
        need(typed(final_model) == typed(candidate) and report['final_sha256'] == transaction['candidate_sha256'], 'accepted complete typed candidate')
        need(report['transaction_rollback_verified'] is False and report['parent_retained_complete_bytes_verified'] is False, 'accepted transition scope')
    else:
        need(final_raw == parent_raw and report['transaction_rollback_verified'] is True and transaction['rollback_complete_source_bytes_verified'] is True and transaction['rollback_words_verified'] is True, 'rejected full-byte restore')
    with (output/(world_dir.name+'.VALUES.private.json')).open('xb') as target:
        target.write(canonical({'parent':[scalar(v) for v in before], 'candidate':[scalar(v) for v in after]})+b'\n')
    outcome.update(full_value_gate_exercised=True, native_hidden_rows=n, native_head_rows=2*n, native_exact_DP_calls=2,
                   root_gain=scalar(gains[root]), root_gain_f64=float(gains[root]), positive_states=positive, equal_states=equal,
                   negative_state_count=len(negative), action_changes=sum(a!=b for a,b in zip(*actions)), candidate_sha256=transaction['candidate_sha256'], final_sha256=report['final_sha256'],
                   candidate_word_reconstruction_checked=True, independent_candidate_JSON_serialization_claimed=False,
                   full_final_bytes_restored_if_rejected=(not expected_accept), independently_recomputed_hidden_or_sigmoid=False)
    return outcome
