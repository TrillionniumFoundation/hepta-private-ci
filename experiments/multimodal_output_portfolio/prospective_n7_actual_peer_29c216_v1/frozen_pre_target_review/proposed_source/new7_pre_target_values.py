"""SOURCE-ONLY proposal: join already-admitted new7 public G/R values.

NO TARGET AUTHORITY. The future T wrapper must first call the pinned
new7_artifacts.admit for BOTH stages (full normals, full two archives,
sources, receipts, processes). It must also validate and freeze its own
T/S executors and the scoring source before any operator-history/private
packet read. Passing this value checker cannot replace those operations.

This module opens no file, imports no candidate, performs no inference,
scoring, native call or target access, and has no executable entry point.
It has been AST-parsed only, not imported or called for this review.
"""
import hashlib
import json

SOURCE_SHA = '1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0'
REGISTRATION_SHA = '86642ae7f35d86757553a593f8dd15680520d959af77c787dee5b956c52f1655'
REGISTRATION_BYTES = 55936
REGISTRATION_ID = '5cea6f87e854ef7d316e6b9ade28d12bf77646f5db7cf89246798b031efb592c'
SCORE_SOURCE_SHA = 'aafa94ee6aa07f2a31286500083c74d4714542e116455c4fb88e2979f9ab6cbd'
ROOT = '/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1'
OUTPUTS = {'G': ROOT + '/first_generation_v1', 'R': ROOT + '/first_readback_v1'}
KEYS = {'G': 'ndu-new7-joint-direct-generation-93254713-v1',
        'R': 'ndu-new7-joint-direct-readback-93254713-v1'}
EPISODES = ('P17_01', 'P17_02', 'P17_03', 'P17_04', 'P37_101', 'P37_102', 'P37_103')
PARTICIPANTS = ('P17',) * 4 + ('P37',) * 3
CANDIDATES = ('joint', 'direct')
PLAN = 'fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8'
OLD_FREEZE = 'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9'


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(value):
    _require(type(value) is str and len(value) == 64 and
             all(c in '0123456789abcdef' for c in value), 'Complete SHA256')
    return value


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _no_duplicates(pairs):
    answer = {}
    for key, value in pairs:
        _require(key not in answer, 'Duplicate JSON key')
        answer[key] = value
    return answer


def _reject_constant(value):
    raise ValueError('Nonfinite JSON constant: ' + value)


def _load(raw, limit):
    _require(type(raw) is bytes and 0 < len(raw) <= limit, 'Bounded complete JSON bytes')
    return json.loads(raw, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)


def _pin_matches(raw, pin):
    _require(type(pin) is dict and type(pin.get('bytes')) is int and pin['bytes'] > 0,
             'Actual byte identity')
    _require(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == _sha(pin['sha256']),
             'All original bytes match their supplied actual pin')


def _argument(args, key):
    _require(type(args) is list and args.count(key) == 1, 'Unique original argv field')
    i = args.index(key)
    _require(i + 1 < len(args), 'Original argv value exists')
    return args[i + 1]


def _binding(binding, stage):
    _require(type(binding) is dict and set(binding) ==
             {'root', 'job_id', 'normal_originals', 'result', 'receipt',
              'science_archive', 'control_archive'}, 'Complete existing new7 artifact binding')
    _require(binding['root'] == OUTPUTS[stage] and type(binding['job_id']) is str and
             bool(binding['job_id']), 'Original distinct stage/output identity')
    for field, suffix in (('result', '/science/RESULT.json'),
                          ('receipt', '/ARTIFACT_RECEIPT.json'),
                          ('science_archive', '/science.original.zip'),
                          ('control_archive', '/control.original.zip')):
        pin = binding[field]
        _require(type(pin) is dict and set(pin) == {'path', 'bytes', 'sha256'} and
                 pin['path'] == OUTPUTS[stage] + suffix and type(pin['bytes']) is int and
                 pin['bytes'] > 0, 'Actual complete stage artifact pin')
        _sha(pin['sha256'])


def derive_cohort(registration_raw):
    """Validate exact immutable registration; derive the scorer's INTEGER ABI.

    This returns both representations. It never rewrites the registered file.
    The only accepted numerals are its exact original strings 1, 8 and 6.
    """
    _pin_matches(registration_raw, {'bytes': REGISTRATION_BYTES, 'sha256': REGISTRATION_SHA})
    reg = _load(registration_raw, 1 << 20)
    _require(_digest(reg) == REGISTRATION_ID and reg['T_access_permitted'] is False,
             'Pinned registration has no target release authority')
    _require(reg['Direct_primary_static_mask'] == 15 and
             reg['T_requires_actual_complete_new7_G_and_independent_R'] is True and
             reg['T_requires_scoring_source_frozen_and_independently_reviewed_before_target_transfer'] is True,
             'Same registered scientific restrictions')
    original = reg['cohort_weights']
    _require(type(original) is list and len(original) == 7, 'Seven explicitly registered observations')
    derived = []
    fields = {'episode_id', 'participant_id', 'observation_identity', 'numerator', 'denominator'}
    for i, value in enumerate(original):
        _require(type(value) is dict and set(value) == fields and value['episode_id'] == EPISODES[i]
                 and value['participant_id'] == PARTICIPANTS[i], 'Fixed row/participant ordering')
        _sha(value['observation_identity'])
        denominator = '8' if i < 4 else '6'
        _require(type(value['numerator']) is str and value['numerator'] == '1' and
                 type(value['denominator']) is str and value['denominator'] == denominator,
                 'Exact registered decimal strings, no permissive int coercion')
        derived.append(dict(value, numerator=1, denominator=8 if i < 4 else 6))
    _require(len({x['observation_identity'] for x in original}) == 7, 'Distinct observations')
    return reg, original, derived


def check_after_actual_artifact_admission(*, registration_raw, generation_result_raw,
        readback_result_raw, generation_binding, readback_binding,
        readback_input_raw, readback_original_request):
    """Check public cross-links after BOTH original artifact admissions.

    Inputs must be the exact bytes/objects used by those admissions, not
    freshly invented summaries. The caller preserves this complete return,
    source/normal/archives proof and its own pre-T source review before T.
    This function deliberately returns can_read_private_targets=False.
    """
    reg, original_cohort, scorer_cohort = derive_cohort(registration_raw)
    _binding(generation_binding, 'G')
    _binding(readback_binding, 'R')
    _require(generation_binding['job_id'] == '1a2b8e286e9-49c7-b3d' and
             readback_binding['job_id'] != generation_binding['job_id'],
             'Original successful G and a distinct independent R')
    _pin_matches(generation_result_raw, generation_binding['result'])
    _pin_matches(readback_result_raw, readback_binding['result'])
    g_result = _load(generation_result_raw, 16 << 20)
    r_result = _load(readback_result_raw, 16 << 20)
    for stage, result in (('G', g_result), ('R', r_result)):
        _require(result['schema'] == 'ndu.new7.actual-stage-result.v1' and result['passed'] is True
                 and result['stage'] == stage and result['source_manifest_sha256'] == SOURCE_SHA
                 and result['registration_identity'] == REGISTRATION_ID
                 and type(result['new_training_encoder_private_target_calls']) is int
                 and result['new_training_encoder_private_target_calls'] == 0
                 and result['T_access_permitted'] is False, 'Same complete target-free G/R results')
    request = readback_original_request
    _require(request['host'] == 'rog' and request['executable'] == '/usr/bin/python3.14'
             and request['idempotency_key'] == KEYS['R']
             and request['args'][:3] == ['-I', '-B', ROOT + '/source/run_new7.py']
             and _argument(request['args'], '--stage') == 'R'
             and _argument(request['args'], '--source-sha') == SOURCE_SHA
             and _argument(request['args'], '--output') == OUTPUTS['R'], 'Exact independent R original request')
    _require(hashlib.sha256(readback_input_raw).hexdigest() ==
             _argument(request['args'], '--input-sha'), 'R input is bound by its actual normal request')
    r_input = _load(readback_input_raw, 1 << 20)
    _require(set(r_input) == {'schema', 'stage', 'source_manifest_sha256', 'registration_identity', 'generation'}
             and r_input['schema'] == 'ndu.new7.stage-input.v1' and r_input['stage'] == 'R'
             and r_input['source_manifest_sha256'] == SOURCE_SHA
             and r_input['registration_identity'] == REGISTRATION_ID
             and r_input['generation'] == generation_binding, 'R consumed this exact G binding')
    g = g_result['study']
    r = r_result['study']
    closure = g['closure']
    _require(g['schema'] == 'ndu.new7.target-free-generation-return.v1' and g['passed'] is True
             and g['closure_identity'] == _digest(closure)
             and g['original_input_plan_identity'] == PLAN
             and g['original_model_freeze_identity'] == OLD_FREEZE
             and g['actual_candidates'] == reg['candidates'] and g['T_access_permitted'] is False,
             'The two registered actual checkpoints and original fixed public selection')
    _require(closure['schema'] == 'ndu.new7.actual-complete-generation-seal.v1'
             and closure['source_manifest_sha256'] == SOURCE_SHA
             and closure['registration_identity'] == REGISTRATION_ID
             and closure['episodes'] == list(EPISODES) and closure['participants'] == list(PARTICIPANTS)
             and closure['cohort_weights'] == original_cohort, 'The registered seven-row law')
    exact_counts = {'bundles': 280, 'payloads': 1120, 'phases': 21, 'named_calls': 5271,
                    'new_physical_ticks': 896, 'new_actor_calls': 56, 'new_kernel_calls': 56,
                    'new_foundation_encoder_calls': 0, 'new_native_C0_calls': 0,
                    'training_reselection_DP_LP_VJP_FD': 0, 'scientific_private_target_reads': 0}
    for name, value in exact_counts.items():
        _require(type(closure[name]) is int and closure[name] == value, 'New G exact count: ' + name)
    _require(r['schema'] == 'ndu.new7.independent-all-payload-readback.v1' and r['passed'] is True
             and r['source_manifest_sha256'] == SOURCE_SHA
             and r['registration_identity'] == REGISTRATION_ID
             and r['generation_closure_identity'] == g['closure_identity']
             and type(r['payloads_read_in_full']) is int and r['payloads_read_in_full'] == 1120
             and r['both_candidates_all7_complete'] is True
             and r['full_typed_parameters_state_policy_event_law_and_hard_bytes_read_back'] is True
             and r['new_model_codec_native_target_calls'] == 0 and r['T_access_permitted'] is False,
             'Independent complete typed and1120-byte-return readback, not old112')
    _require(set(closure['inputs']) == set(closure['predictions']) == set(r['rows']) == set(EPISODES),
             'Complete G/R row sets')
    joined = []
    for i, episode in enumerate(EPISODES):
        inp = closure['inputs'][episode]
        _require(inp['observation_identity'] == original_cohort[i]['observation_identity']
                 and inp['participant_id'] == PARTICIPANTS[i] and inp['alpha'] == original_cohort[i]
                 and inp['window_identity'] == reg['public_rows'][i]['window_identity'],
                 'Same public observation/window and context weight')
        _require(set(closure['predictions'][episode]) == set(r['rows'][episode]) == set(CANDIDATES),
                 'Both candidates retained without target-dependent omission')
        for name in CANDIDATES:
            predicted = closure['predictions'][episode][name]
            retained = r['rows'][episode][name]
            _require(predicted['fees'] == reg['per_row_fees'][i]
                     and predicted['actual_npz'] == reg['candidates'][name]['npz'],
                     'Pre-G actual same-row prices and candidate checkpoint')
            _require(retained['passed'] is True and retained['row_identity'] == predicted['row_identity']
                     and type(retained['payload_count']) is int
                     and retained['payload_count'] == (96 if name == 'joint' else 64)
                     and retained['full_policy_and_event_words_equal'] is True
                     and retained['new_model_codec_target_calls'] == 0, 'G/R row and all retained payloads match')
            policy = predicted['policy_words']
            if name == 'direct':
                _require(predicted['primary_static_mask'] == 15 and policy ==
                         {'mode': 'fixed_static', 'mask': 15, 'no_critic_or_event_law_forward': True},
                         'Pre-target Direct fixed15, not diagnostic best mask')
            else:
                _require(predicted['primary_static_mask'] is None and policy['mode'] == 'input_only_soft_policy'
                         and policy['inverse_temperature_hex'] == '0x1.0000000000000p+2'
                         and policy['deployment_sampler_implemented'] is False
                         and policy['target_tilt_is_not_this_policy'] is True,
                         'Retained input-only joint policy with temperature4')
            joined.append({'episode_id': episode, 'candidate': name, 'row_identity': predicted['row_identity'],
                           'payload_count': retained['payload_count'], 'readback': retained['readback']})
    return {'schema': 'repo-audit.new7.pre-target-public-values.v1', 'values_consistent': True,
            'registration_sha256': REGISTRATION_SHA, 'registration_identity': REGISTRATION_ID,
            'generation_binding': generation_binding, 'readback_binding': readback_binding,
            'generation_closure_identity': g['closure_identity'], 'rows': joined,
            'original_registered_cohort': original_cohort, 'scorer_cohort_binding': scorer_cohort,
            'required_score_helper_manifest_sha256': SCORE_SOURCE_SHA,
            'new_science_or_target_calls_by_this_function': 0,
            'can_read_private_targets': False,
            'requires_independent_full_artifact_admissions_and_frozen_T_S_wrapper': True}
