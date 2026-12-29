"""Bind the one real candidate before entropy; no caller-created profile rights."""
from fractions import Fraction as F
import gzip
import io
import json
import struct
from domain import need, pin
import selection_contract as original

INPUT_NAMES = frozenset({'CHECKPOINT.json.gz', 'B2_CANDIDATE.f64le',
    'FULL_ACTOR_RESULT.json', 'FULL_ACTOR_TERMINAL.json', 'FULL_ACTOR_REQUEST.json',
    'FULL_ACTOR_APPROVAL.json', 'FULL_ACTOR_INPUT_BINDING.json',
    'evaluation/joint_law.py', 'evaluation/truth_transitions.npz'})
ORIGINAL_ENTRY = {'bytes': 25954,
    'sha256': '1f7e2abc653bff460ae09260bef759a856ed890463e7d943e3a480d49f3f3b17'}


def admit(data, candidate_pin, trusted_job_id, full_actor_source, counts):
    need(type(data) is dict and set(data) == INPUT_NAMES, 'CLOSED_FRESH_INPUT_SET_NO_OLD_TEST')
    original.check_pin(candidate_pin)
    need(candidate_pin['bytes'] == 32 and pin(data['B2_CANDIDATE.f64le']) == candidate_pin,
         'ONE_PRESELECTED_CANDIDATE')
    need(type(full_actor_source) is dict and set(full_actor_source)=={'entry','freeze','protocol'},
         'ROOT_APPROVED_ORIGINAL_ACTOR_SOURCE_BINDING')
    for identity in full_actor_source.values():
        original.check_pin(identity)
    need(full_actor_source['entry']==ORIGINAL_ENTRY,
         'UNCHANGED_FULL_ACTOR_EXECUTION_ENTRY')
    result = original.document(data['FULL_ACTOR_RESULT.json'])
    terminal = original.document(data['FULL_ACTOR_TERMINAL.json'])
    request = original.document(data['FULL_ACTOR_REQUEST.json'])
    approval = original.document(data['FULL_ACTOR_APPROVAL.json'])
    binding = original.document(data['FULL_ACTOR_INPUT_BINDING.json'])
    need(type(trusted_job_id) is str and 1 <= len(trusted_job_id) <= 128
         and terminal.get('job_id') == trusted_job_id and terminal.get('state') == 'succeeded'
         and type(terminal.get('exit_code')) is int and terminal['exit_code'] == 0
         and terminal.get('output_complete') is True and terminal.get('output_durable') is True
         and terminal.get('terminal_publication_confirmed') is True
         and terminal.get('cancelled') is False and terminal.get('timed_out') is False,
         'ROOT_INDEPENDENTLY_AUTHENTICATED_ORIGINAL_FULL_ACTOR_TERMINAL')
    need(all(request.get(k) == full_actor_source[k] for k in ('entry','freeze','protocol'))
         and request.get('prepared_unbound') is False and request.get('candidate_identity') == candidate_pin
         and request.get('input_binding') == pin(data['FULL_ACTOR_INPUT_BINDING.json']),
         'EXACT_COMPLETED_ACTOR_SOURCE_AND_REQUEST')
    need(approval.get('request') == pin(data['FULL_ACTOR_REQUEST.json'])
         and approval.get('candidate_identity') == candidate_pin
         and approval.get('entry') == full_actor_source['entry']
         and approval.get('freeze') == full_actor_source['freeze']
         and approval.get('authorized') is True and type(approval.get('allowed_runs')) is int
         and approval['allowed_runs'] == 1, 'ORIGINAL_BOUND_ACTOR_APPROVAL')
    need(result.get('schema') == 'hepta.e6.full-actor-bias.result.v1'
         and result.get('passed') is True and result.get('phase') == 'completed'
         and result.get('full_Actor_equivalence_verified') is True
         and result.get('saved_event_PMF_candidate_identity_established') is True
         and result.get('source_and_inputs_after_equal') is True
         and result.get('original_checkpoint_unchanged') is True
         and result.get('complete_rows') == 1386 and result.get('complete_worlds') == 128
         and result.get('failure') is None and result.get('after_errors') == []
         and result.get('candidate') == candidate_pin
         and result.get('request') == pin(data['FULL_ACTOR_REQUEST.json'])
         and result.get('root_approval') == pin(data['FULL_ACTOR_APPROVAL.json'])
         and result.get('input_binding') == pin(data['FULL_ACTOR_INPUT_BINDING.json']),
         'ACTUAL_FULL_ACTOR_EQUIVALENCE_NOT_TINY_OR_PROJECTION')
    need(binding.get('candidate_identity') == candidate_pin
         and binding['files']['B2_CANDIDATE.f64le'] == candidate_pin
         and binding['files']['CHECKPOINT.json.gz'] == original.CHECKPOINT_PIN,
         'COMPLETED_ACTOR_EXACT_INPUT_IDENTITY')
    c = result.get('counters')
    need(type(c) is dict and all(type(c.get(k)) is int and c[k] == 1386 for k in
         ('state_pairs_verified', 'parent_full_Actor_predict_returns',
          'candidate_full_Actor_predict_returns', 'prefix_preserving_actions_verified')),
         'COMPLETED_REAL_ACTOR_COUNTS')
    need(pin(data['CHECKPOINT.json.gz']) == original.CHECKPOINT_PIN, 'ORIGINAL_CHECKPOINT_PIN')
    with gzip.GzipFile(fileobj=io.BytesIO(data['CHECKPOINT.json.gz'])) as f:
        decoded = f.read((1 << 20) + 1)
    need(len(decoded) <= 1 << 20 and pin(decoded) == original.DECODED_CHECKPOINT_PIN,
         'ORIGINAL_DECODED_CHECKPOINT_PIN')
    artifact = original.document(decoded)
    parent_raw = struct.pack('<4d', *artifact['network']['b2'])
    need(pin(parent_raw) == original.PARENT_BIAS_PIN, 'DIRECT_PARENT_B2_EXTRACTION')
    parent_words = original.words(parent_raw, 4)
    candidate_words = original.words(data['B2_CANDIDATE.f64le'], 4)
    need(parent_raw != data['B2_CANDIDATE.f64le'], 'IDENTICAL_MODEL_CANNOT_HAVE_STRICT_IMPROVEMENT')
    need(parent_words[3] == candidate_words[3], 'UNCHANGED_BELIEF_STORAGE_WORD')
    distance2 = sum(((original.decode_word(candidate_words[i]) -
                      original.decode_word(parent_words[i])) ** 2 for i in range(3)), F())
    need(distance2 <= 1, 'ORIGINAL_FIXED_R1_TRUE_STORAGE_DISTANCE')
    counts['fresh_preflight_checkpoint_decodes'] += 1
    counts['fresh_preflight_bias_words_validated'] += 8
    counts['fresh_preflight_bias_exact_real_decodes'] += 6
    return artifact, {'candidate': candidate_pin, 'parent_checkpoint': original.CHECKPOINT_PIN,
                      'full_Actor_result': pin(data['FULL_ACTOR_RESULT.json']),
                      'full_Actor_terminal': pin(data['FULL_ACTOR_TERMINAL.json']),
                      'root_approved_actual_full_Actor_source': full_actor_source,
                      'root_authenticated_prior_job_id': trusted_job_id,
                      'distance_squared': str(distance2), 'radius': '1',
                      'parent_bias': original.PARENT_BIAS_PIN,
                      'candidate_fixed_before_new_entropy': True,
                      'new_holdout_quality_proved_by_this_admission': False,
                      'decision': None, 'adoption_authorized': False}
