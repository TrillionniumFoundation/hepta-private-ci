"""Read stored evidence and compare exact values; never calls update."""
import hashlib
import json
from .qb_limits import CORE_CAPS, AGGREGATE_EXPECTED
from .qb_wire import canonical, digest
from .qb_reference import evaluate, manual

POSITIVE_COUNTS = {
    'P01': (2, 6, 1, 1, 4, 6, 1), 'P02': (6, 15, 4, 2, 5, 8, 1),
    'P03': (10, 28, 8, 4, 6, 12, 2), 'P04': (3, 10, 2, 1, 4, 8, 2),
    'P05': (3, 10, 2, 1, 4, 8, 2), 'P06': (10, 28, 8, 4, 6, 12, 2),
    'P07': (10, 28, 8, 4, 6, 12, 2), 'P08': (8200, 9496, 1024, 128, 82, 226, 16),
}
ARITHMETIC = ('fraction_additions', 'fraction_multiplications', 'fraction_divisions')


def plain(node, budget):
    budget.charge('fixture_nodes')
    tag = node['type']
    if tag == 'fraction':
        return [node['numerator'], node['denominator']]
    if tag in ('tuple', 'list'):
        return [plain(v, budget) for v in node['items']]
    if tag == 'dict':
        return {k: plain(v, budget) for k, v in node['items']}
    if tag == 'none':
        return None
    if tag in ('str', 'bool'):
        return node['value']
    if tag == 'int':
        budget.charge('integer_parses')
        return int(node['value'])
    raise ValueError('REFERENCE_UNSUPPORTED_TYPED_INPUT')


def result_view(result, budget):
    def pair(v):
        return [str(v.numerator), str(v.denominator)]
    return {'status': result.status, 'outcome_keys': result.outcome_keys,
        'q': [pair(v) for v in result.predicted_q],
        'posteriors': [None if p is None else [pair(v) for v in p]
                       for p in result.branch_posteriors],
        'reachable': result.reachable, 'observed_outcome': result.observed_outcome,
        'observed_q': None if result.observed_q is None else pair(result.observed_q),
        'posterior': None if result.posterior is None else [pair(v) for v in result.posterior],
        'next_visible_state': result.next_visible_state, 'next_step': result.next_step,
        'bindings': dict(result.bindings), 'work': dict(result.work),
        'input_record_sha256': digest(result.input_record, budget),
        'result_record_sha256': result.result_sha256}


def source_preimages(envelope, budget):
    for row in envelope['synthetic_source_records'].values():
        raw = row['canonical_ascii'].encode('ascii')
        budget.require(len(raw) == row['bytes'], 'SOURCE_PREIMAGE_LENGTH')
        budget.require(digest(raw, budget) == row['sha256'], 'SOURCE_PREIMAGE_SHA')
    budget.require(envelope['source_authentication_claimed'] is False, 'SYNTHETIC_SCOPE')


def work_caps(work, budget):
    budget.require(set(work) == set(CORE_CAPS), 'CORE_WORK_KEYS')
    for key, cap in CORE_CAPS.items():
        budget.require(type(work[key]) is int and 0 <= work[key] <= cap, 'CORE_WORK_CAP:' + key)


def positive(case_id, declaration, request, observed, core_input, core_result, budget):
    independent = evaluate(request, budget)
    hand = manual(case_id)
    budget.require(independent == hand, 'INDEPENDENT_INTEGER_VS_MANUAL:' + case_id)
    budget.require({'q': observed['q'], 'posteriors': observed['posteriors']} == hand,
                   'CORE_VS_INDEPENDENT:' + case_id)
    budget.require(core_input == canonical(request, budget), 'EXACT_CORE_INPUT_RECORD')
    parsed = json.loads(core_result)
    budget.require(digest(core_result, budget) == observed['result_record_sha256'], 'CORE_RESULT_SHA')
    bindings = observed['bindings']
    prior = {'hidden_states': request['hidden_states'], 'prior': request['prior']}
    kernel = {k: request[k] for k in ('hidden_states', 'actions', 'outcomes', 'kernel')}
    raw_bindings = {
        'request_sha256': core_input,
        'prior_content_sha256': canonical(prior, budget),
        'kernel_content_sha256': canonical(kernel, budget),
        'action_content_sha256': canonical({'action': request['selected_action'],
            'origin': request['origins']['action_sha256'], 'context': request['context']}, budget),
        'observation_content_sha256': canonical({'observed': request['observed_outcome'],
            'origin': request['origins']['observation_sha256'], 'context': request['context']}, budget),
    }
    expected = {key: digest(raw, budget) for key, raw in raw_bindings.items()}
    budget.require(bindings == expected and parsed['bindings'] == expected, 'ALL_CONTENT_BINDINGS')
    budget.require(observed['input_record_sha256'] == expected['request_sha256'], 'INPUT_VIEW_SHA')
    budget.require(observed['outcome_keys'] == request['outcomes'], 'OUTCOME_KEY_ORDER')
    budget.require(observed['status'] == declaration['expected_status'], 'FIXED_STATUS')
    reachable = [pair[0] != '0' for pair in hand['q']]
    budget.require(observed['reachable'] == reachable, 'ZERO_SUPPORT_BRANCHES')
    idx = None if request['observed_outcome'] is None else request['outcomes'].index(request['observed_outcome'])
    posterior = None if idx is None else hand['posteriors'][idx]
    updated = observed['status'] == 'UPDATED'
    budget.require(observed['posterior'] == posterior, 'OBSERVED_POSTERIOR')
    budget.require(observed['observed_q'] == (None if idx is None else hand['q'][idx]), 'OBSERVED_Q')
    budget.require(observed['observed_outcome'] == request['observed_outcome'], 'OBSERVED_KEY')
    budget.require(observed['next_step'] == (request['context']['step'] + 1 if updated else None), 'NEXT_STEP')
    budget.require(observed['next_visible_state'] ==
        (request['observed_outcome'][0] if updated else None), 'NEXT_VISIBLE_STATE')
    for key in ('natural_kernel_error', 'learned_prior_error', 'calibration_coverage',
                'physical_cost', 'integer_limb_work'):
        budget.require(parsed[key] is None, 'UNKNOWN_REMAINS_NULL:' + key)
    for key in ('provenance_authenticated', 'actual_encoder_connected', 'critic_evaluated'):
        budget.require(parsed[key] is False, 'UNCLAIMED_SCOPE:' + key)
    budget.require(parsed['context'] == request['context'] and parsed['origins'] == request['origins'],
                   'CONTEXT_AND_ORIGINS')
    budget.require(parsed['status'] == observed['status'], 'RECORD_STATUS')
    budget.require(parsed['predicted'] == [
        {'outcome': k, 'q': q, 'posterior': p, 'reachable': live}
        for k, q, p, live in zip(request['outcomes'], hand['q'], hand['posteriors'], reachable)],
        'RECORD_ALL_BRANCHES')
    for key in ('observed_outcome', 'observed_q', 'posterior', 'next_visible_state', 'next_step'):
        budget.require(parsed[key] == observed[key], 'RECORD_FIELD:' + key)
    work = observed['work']
    work_caps(work, budget)
    accounted_bytes = sum(len(raw) for raw in raw_bindings.values()) + len(core_result)
    budget.require(work['serialized_bytes'] == accounted_bytes and
                   work['hash_bytes'] == accounted_bytes, 'ALL_CORE_ENCODING_BYTES')
    coeff, adds, muls, divs, norms, zeros, supports = POSITIVE_COUNTS[case_id]
    values = dict(coefficient_checks=coeff, canonical_gcd_calls=coeff, fraction_copies=coeff,
        fraction_additions=adds, fraction_multiplications=muls, fraction_divisions=divs,
        normalization_checks=norms, zero_constructions=zeros, support_checks=supports,
        serializations=6, hash_calls=6)
    for key, expected_value in values.items():
        budget.require(work[key] == expected_value, 'POSITIVE_WORK:' + key)
    before = parsed['work_before_result_encoding']
    for key in CORE_CAPS:
        delta = 1 if key in ('serializations', 'hash_calls') else (
            len(core_result) if key in ('serialized_bytes', 'hash_bytes') else 0)
        budget.require(work[key] == before[key] + delta, 'FINAL_ENCODING_ACCOUNTING:' + key)
    return {'case_id': case_id, 'passed': True, 'independent': independent,
            'manual': hand, 'work': work, 'support_mismatch_is_model_success': False}


def rejection(case_id, declaration, observed, envelope, budget):
    budget.require(observed['kind'] == 'EXPECTED_REJECTION', 'REJECTION_KIND')
    budget.require(observed['error']['code'] == declaration['code'], 'EXACT_REJECTION_CODE')
    work = observed['error']['work']
    work_caps(work, budget)
    for key in ('fraction_multiplications', 'fraction_divisions', 'support_checks'):
        budget.require(work[key] == 0, 'REJECT_BEFORE_PREDICTION:' + key)
    expected = {key: 0 for key in CORE_CAPS}
    expected.pop('maximum_result_bits')
    if case_id == 'R04':
        expected['coefficient_checks'] = 1
    elif case_id == 'R05':
        expected.update(coefficient_checks=3, canonical_gcd_calls=2, fraction_copies=2)
    elif case_id in ('R06', 'R14'):
        expected['coefficient_checks'] = 1
    elif case_id in ('R07', 'R08'):
        expected.update(coefficient_checks=10, canonical_gcd_calls=10, fraction_copies=10,
            zero_constructions=1 if case_id == 'R07' else 2,
            fraction_additions=2 if case_id == 'R07' else 6,
            normalization_checks=1 if case_id == 'R07' else 2, serializations=5, hash_calls=5)
        request = plain(envelope['request_typed'], budget)
        budget.require(observed['error']['request_sha256'] ==
            digest(canonical(request, budget), budget), 'REJECTION_BOUND_INPUT')
    else:
        budget.require(observed['error']['request_sha256'] is None, 'EARLY_REJECT_UNBOUND_SHA')
    if case_id not in ('R07', 'R08'):
        budget.require(observed['error']['request_sha256'] is None, 'NO_CANONICAL_ON_EARLY_REJECT')
        budget.require(work['serialized_bytes'] == 0 and work['hash_bytes'] == 0,
                       'EARLY_REJECTION_NO_SERIALIZED_BYTES')
    else:
        values = [request,
            {k: request[k] for k in ('hidden_states', 'prior')},
            {k: request[k] for k in ('hidden_states', 'actions', 'outcomes', 'kernel')},
            {'action': request['selected_action'], 'origin': request['origins']['action_sha256'],
             'context': request['context']},
            {'observed': request['observed_outcome'], 'origin': request['origins']['observation_sha256'],
             'context': request['context']}]
        encoded_bytes = sum(len(canonical(v, budget)) for v in values)
        budget.require(work['serialized_bytes'] == encoded_bytes and
                       work['hash_bytes'] == encoded_bytes, 'REJECTION_ENCODING_BYTES')
    for key, value in expected.items():
        if key not in ('serialized_bytes', 'hash_bytes'):
            budget.require(work[key] == value, 'EXACT_REJECTION_WORK:' + key)
    if declaration.get('before_fraction_arithmetic'):
        budget.require(all(work[k] == 0 for k in ARITHMETIC), 'EARLY_ARITHMETIC_ZERO')
    return {'case_id': case_id, 'passed': True, 'error': observed['error'], 'work': work}


def aggregate(rows, budget):
    totals = {key: sum(row['work'][key] for row in rows) for key in AGGREGATE_EXPECTED}
    budget.require(totals == AGGREGATE_EXPECTED, 'AGGREGATE_CORE_WORK')
    return totals
