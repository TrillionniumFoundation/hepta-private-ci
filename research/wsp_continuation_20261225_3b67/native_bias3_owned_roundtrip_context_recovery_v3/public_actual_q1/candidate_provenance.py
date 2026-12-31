"""Bind one existing actual TRAIN proposal; no selection, rounding or model call.

Trust in original provider terminal/collection evidence is an explicit root
approval boundary, not something a local JSON document can grant itself.
"""
import hashlib
import json
import re
import struct

PARENT = {'bytes': 32, 'sha256':
    '6a8edcfb42dc20ee12c37ab7c4841a4f65eef3d7e36703eb854e7ccae3f5c999'}
FRONTIER_SOURCE = {'bytes': 18602, 'sha256':
    'd834973c02240f594907c3b32631942b93f5bfe3b6edd099a892b651e527c15e'}
FRONTIER_OPERATION = 'wsp-3b67-e6-actual-radius-frontier-v1-q1'
RADIUS_WORD = 0x3ff0000000000000
MAXIMUM_WORD = 1026 << 52
TICKS = [128, 124, 122, 130, 184, 298, 400]
REFERENCES = {'threshold_trusted_terminal', 'threshold_collection_receipt',
              'event_trusted_terminal', 'event_collection_receipt',
              'frontier_trusted_terminal', 'frontier_source_and_dependency_receipt'}


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    need(type(raw) is bytes, 'original candidate provenance bytes')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def identity(value):
    need(type(value) is dict and set(value) == {'bytes', 'sha256'}
         and type(value['bytes']) is int and 0 <= value['bytes'] <= 8 << 20
         and type(value['sha256']) is str
         and re.fullmatch('[0-9a-f]{64}', value['sha256']) is not None,
         'exact original evidence identity')
    return value


def document(raw):
    need(type(raw) is bytes and len(raw) <= 8 << 20, 'bounded original JSON bytes')
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'duplicate provenance JSON key')
            out[key] = value
        return out
    def bad(_):
        raise ValueError('nonfinite provenance JSON value')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def nonnegative_radius_fraction(value):
    need(type(value) is dict and set(value) == {'numerator', 'denominator'},
         'recorded exact distance fraction')
    n, d = value['numerator'], value['denominator']
    need(type(n) is str and type(d) is str and 1 <= len(n) <= 10000
         and 1 <= len(d) <= 10000 and n.isascii() and d.isascii(),
         'bounded exact distance text')
    a, b = int(n), int(d)
    need(str(a) == n and str(b) == d and 0 <= a <= b and b > 0
         and max(a.bit_length(), b.bit_length()) <= 32768,
         'saved nonnegative distance does not exceed fixed radius squared')


def verify(evidence, approval, expected_provenance):
    """No RN/evaluation: inspect immutable saved selection and exact buffer words."""
    threshold_raw = evidence['THRESHOLD_SOURCE_RECEIPT.json']
    event_raw = evidence['EVENT_SELECTION_RECEIPT.json']
    radius_raw = evidence['RADIUS_RECEIPT.json']
    binding_raw = evidence['CANDIDATE_DERIVATION_RECEIPT.json']
    threshold, event, radius, binding = map(document,
        (threshold_raw, event_raw, radius_raw, binding_raw))
    parent, candidate, packet = (evidence[n] for n in
        ('PARENT4.bin', 'CANDIDATE4.bin', 'PACKET.bin'))
    need(pin(parent) == PARENT and len(candidate) == 32 and len(packet) == 56,
         'actual fixed parent and candidate byte extents')
    old_words, new_words = struct.unpack('<4Q', parent), struct.unpack('<4Q', candidate)
    need(parent[24:] == candidate[24:] and packet[48:] == RADIUS_WORD.to_bytes(8, 'little'),
         'belief and predeclared radius preserved')
    need(packet[:48] == b''.join(parent[8*i:8*i+8] + candidate[8*i:8*i+8]
                                 for i in range(3)), 'packet contains the actual word pairs')

    need(threshold.get('passed') is True
         and threshold.get('source_and_read_inputs_after_equal') is True
         and type(threshold.get('after_errors')) is dict and threshold['after_errors'] == {},
         'original complete threshold record')
    ts = threshold['summary']
    need(ts['input_and_exact_arithmetic_passed'] is True
         and type(ts['worlds']) is int and ts['worlds'] == 128
         and type(ts['physical_rows']) is int and ts['physical_rows'] == 1386
         and ts['positive_rows_by_tick'] == TICKS
         and type(ts['scale_exponent']) is int and ts['scale_exponent'] == 0
         and type(ts['maximum_parameter_word']) is int and ts['maximum_parameter_word'] == MAXIMUM_WORD
         and ts['all_old_support_continuation_ranks_proved'] is True
         and type(ts['unproved_rank_rows']) is list and ts['unproved_rank_rows'] == [],
         'original complete specified machine family')
    need(event.get('schema') == 'hepta.e6.saved-event-curve-local.result.v1'
         and event.get('task_id') == 'wsp3b67-local-e6-event-sweep-v2-q1'
         and event.get('passed') is True and event.get('source_and_inputs_after_equal') is True
         and type(event.get('after_errors')) is list and event['after_errors'] == [],
         'original complete event result')
    es = event['summary']
    need(es['arithmetic_passed'] is True and es['all_intervals_retained'] is True
         and type(es['worlds']) is int and es['worlds'] == 128
         and type(es['physical_rows']) is int and es['physical_rows'] == 1386
         and es['scope'] == 'SPECIFIED_TWO_RN_FAMILY'
         and type(es['rank_unproved_rows']) is list and es['rank_unproved_rows'] == []
         and type(es['parameter_last_word']) is int and es['parameter_last_word'] == MAXIMUM_WORD
         and type(es['curve_cells']) is int and 1 <= es['curve_cells'] <= 1387
         and es['source_threshold_result'] == pin(threshold_raw)
         and es['decision'] is None and es['adoption_authorized'] is False,
         'all cells retained with complete rank and threshold source binding')
    need(radius.get('schema') == 'hepta.e6.actual-radius-frontier.result.v1'
         and radius.get('operation_key') == FRONTIER_OPERATION
         and radius.get('passed') is True and radius.get('phase') == 'completed'
         and radius.get('source_and_inputs_after_equal') is True
         and type(radius.get('after_errors')) is list and radius['after_errors'] == []
         and canonical(radius['source_and_inputs_before']) == canonical(radius['source_and_inputs_after'])
         and radius.get('proposal_emitted') is True
         and radius['proposal_identity'] == pin(candidate)
         and radius['artifacts_before_result']['B2_CANDIDATE.private.f64le'] == pin(candidate)
         and radius['original_bias4'] == PARENT
         and radius['threshold_result'] == pin(threshold_raw)
         and radius['event_result'] == pin(event_raw)
         and radius['curve'] == event['artifacts_before_result']['CURVE.private.jsonl.gz']
         and radius['adoption_authorized'] is False and radius['production_eligible'] is False
         and radius['decision'] is None and radius['original_checkpoint_modified'] is False,
         'actual successfully emitted source-bound research proposal')
    entries = [record['identity'] for path, record in radius['source_and_inputs_before'].items()
               if path.endswith('/SELECT_ACTUAL.py')]
    need(entries == [FRONTIER_SOURCE], 'exact previously reviewed frontier source')
    selection = radius['selection']
    need(selection['status'] == 'COMPLETE_CURVE_RADIUS_OPTIMUM'
         and selection['candidate_authorized'] is False
         and type(selection['radius_word']) is int and selection['radius_word'] == RADIUS_WORD
         and selection['radius_squared'] == {'numerator': '1', 'denominator': '1'}
         and type(selection['original_bias3_words']) is list
         and all(type(w) is int for w in selection['original_bias3_words'])
         and selection['original_bias3_words'] == list(old_words[:3])
         and type(selection['maximum_parameter_word']) is int
         and selection['maximum_parameter_word'] == MAXIMUM_WORD
         and type(selection['full_curve_cells_validated']) is int
         and selection['full_curve_cells_validated'] == es['curve_cells']
         and selection['tie_rule'] == 'maximal exact J, then smallest parameter word',
         'predeclared R=1 complete-curve source selection')
    selected = selection['selected']
    need(type(selected) is dict and set(selected) == {'cell_index', 'parameter_word',
         'new_bias3_words', 'distance_squared', 'cell'}, 'recorded selection schema')
    t = selected['parameter_word']
    need(type(t) is int and 0 <= t <= MAXIMUM_WORD
         and type(selected['cell_index']) is int and 0 <= selected['cell_index'] < es['curve_cells']
         and type(selected['cell']['word_start']) is int and selected['cell']['word_start'] == t
         and type(selected['cell']['word_end_exclusive']) is int
         and t < selected['cell']['word_end_exclusive'] <= MAXIMUM_WORD + 1
         and type(selected['new_bias3_words']) is list
         and all(type(w) is int for w in selected['new_bias3_words'])
         and selected['new_bias3_words'] == list(new_words[:3]),
         'same actual selected words; no new parameter choice')
    nonnegative_radius_fraction(selected['distance_squared'])

    required = {'schema', 'status', 'source_kind', 'parent4', 'candidate4', 'packet',
                'threshold_result', 'event_result', 'frontier_result', 'frontier_source',
                'parameter_word_hex', 'radius_word_hex', 'trusted_original_references',
                'decision', 'adoption_authority', 'quality_evaluated'}
    need(type(binding) is dict and set(binding) == required
         and binding['schema'] == 'hepta.bias3-owned.actual-candidate-binding.v1'
         and binding['status'] == 'bound_existing_frontier_outputs'
         and binding['source_kind'] == 'actual_saved_TRAIN_frontier'
         and binding['parent4'] == PARENT and binding['candidate4'] == pin(candidate)
         and binding['packet'] == pin(packet) and binding['threshold_result'] == pin(threshold_raw)
         and binding['event_result'] == pin(event_raw) and binding['frontier_result'] == pin(radius_raw)
         and binding['frontier_source'] == FRONTIER_SOURCE
         and binding['parameter_word_hex'] == f'{t:016x}'
         and binding['radius_word_hex'] == '3ff0000000000000'
         and binding['decision'] is None and binding['adoption_authority'] is None
         and binding['quality_evaluated'] is False, 'exact actual candidate derivation receipt')
    refs = binding['trusted_original_references']
    need(type(refs) is dict and set(refs) == REFERENCES, 'all original trusted provenance references')
    for value in refs.values():
        identity(value)
    expected = {'binding': pin(binding_raw), 'threshold_result': pin(threshold_raw),
                'event_result': pin(event_raw), 'frontier_result': pin(radius_raw),
                'candidate4': pin(candidate), 'trusted_original_references': refs}
    need(canonical(expected_provenance) == canonical(expected)
         and approval.get('independently_verified_actual_candidate_and_original_producers') is True
         and canonical(approval['candidate_provenance']) == canonical(expected),
         'root authenticated original provider and collection gate, bound to actual bytes')
    return {'schema': 'hepta.bias3-owned.candidate-provenance-receipt.v1', 'passed': True,
            'source_chain': expected, 'parent4': PARENT, 'packet': pin(packet),
            'source_kind': 'existing actual saved TRAIN frontier',
            'root_authentication_is_explicit_external_boundary': True,
            'selection_reexecuted': False, 'new_RN_or_model_or_PMF': 0,
            'full_Actor_equivalence_claimed': False, 'three_budgets_claimed': False,
            'quality_evaluated': False, 'decision': None, 'adoption_authority': None}
