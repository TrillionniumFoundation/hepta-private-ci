"""Pure checks of retained Kaggle bytes; no provider, Torch, or model calls."""
from kaggle_contract import (EVENT, RESOURCE_NAME, SUPERVISION_NAME, NATIVE_INPUT_NAME, BUNDLE_NAME,
    ATTEMPT_NAME, LOCK_NAME, INPUT_AFTER_NAME, BOOTSTRAP_FAILURE_NAME, PUBLISH_NAMES,
    STREAMS, PUBLISH_TOTAL, need, pin, native_binding, resource_pass)
from kaggle_io import unique
from kaggle_result import science_bundle
from kaggle_resources import GPU_PROFILE, gpu_ram_policy

WRAPPER_MANIFEST = 'hepta-execution-manifest.json'


def qualify_saved(record, spec, protocol, files):
    need(record['request_id'] == EVENT and record['provider'] == 'kaggle' and record['account'] == 'qiqian'
         and record['intent'] == spec['intent'] and record['digest'] == spec['intent_sha256'], 'FORMAL_INTENT')
    need(record['state'] == 'COLLECTED' and record['lease_until'] == 0
         and record['outcome']['compute_succeeded'] is True, 'FORMAL_COLLECTED_COMPLETE')
    need(type(files) is dict and set(files) <= PUBLISH_NAMES | {WRAPPER_MANIFEST}
         and sum(len(raw) for raw in files.values()) <= PUBLISH_TOTAL + 65536, 'COMPLETE_SMALL_OUTPUT_AXIS')
    need(BOOTSTRAP_FAILURE_NAME not in files, 'BOOTSTRAP_FAILURE_RETAINS_FAILURE')
    expected_names = PUBLISH_NAMES - {BOOTSTRAP_FAILURE_NAME}
    need(set(files) == expected_names | {WRAPPER_MANIFEST}, 'ALL_NINE_NORMAL_ARTIFACTS')
    stored = {row['name']: {k: row[k] for k in ('bytes', 'sha256')} for row in record['outputs']['files']}
    need(len(stored) == len(record['outputs']['files']) and set(stored) == set(files)
         and all(pin(raw) == stored[name] for name, raw in files.items()), 'FORMAL_COLLECTED_BYTES')
    manifest = unique(files[WRAPPER_MANIFEST])
    need(manifest['schema'] == 'hepta-artifact-manifest-v1'
         and manifest['request_id'] == record['provider_request_id'], 'ORIGINAL_WRAPPER_IDENTITY')
    declared = {row['path']: {k: row[k] for k in ('bytes', 'sha256')} for row in manifest['files']}
    need(len(declared) == len(manifest['files']) and declared == {name: pin(raw) for name, raw in files.items()
                                                               if name != WRAPPER_MANIFEST}, 'WRAPPER_FULL_MANIFEST')
    native = unique(files[NATIVE_INPUT_NAME])
    binding = native_binding(native, protocol, spec['protocol_pin'])
    need(binding['intent_sha256'] == record['digest']
         and binding['manifest_sha256'] == spec['manifest_pin']['sha256']
         and binding['dataset_ref'] == record['private_input_receipt']['dataset_ref']
         and binding['account_identity_sha256'] == record['account_identity_sha256']
         and record['input_verification']['state'] == 'all_mounted_bytes_verified_before_task', 'FORMAL_OWNER_AND_PRIVATE_BYTES')
    lock = unique(files[LOCK_NAME])
    need(lock == {'event': EVENT, 'framework_archive': spec['framework_archive'],
                  'protocol': spec['protocol_pin'], 'one_science_child_max': 1}, 'ORIGINAL_EVENT_LOCK')
    post = unique(files[INPUT_AFTER_NAME])
    need(post['schema'] == 'hepta-kaggle-sixff-input-postcheck-v1' and post['event'] == EVENT
         and post['binding'] == binding and post['passed'] is True
         and post['before_copy_files'] == post['after_files'] == spec['private_files'], 'AFTER_PRIVATE_BYTES')
    supervision = unique(files[SUPERVISION_NAME]); resources = unique(files[RESOURCE_NAME])
    resource_pass(resources, supervision, GPU_PROFILE, binding, gpu_ram_policy)
    need(set(supervision['streams']) == set(STREAMS), 'TWO_SCIENTIFIC_STREAMS')
    for name in STREAMS:
        row = supervision['streams'][name]
        need(row['stored'] == pin(files[name]) and row['seen_bytes'] == len(files[name])
             and row['eof'] is True and row['truncated'] is False, 'COMPLETE_EXACT_SCIENTIFIC_STREAM')
    bundle = science_bundle(files[BUNDLE_NAME])
    need(bundle['science_completed'] and bundle['new_epoch_repeat_qualification_passed'], 'SIX_FF_NUMERIC_QUALIFICATION')
    attempt = unique(files[ATTEMPT_NAME])
    need(attempt['schema'] == 'hepta-kaggle-sixff-attempt-v1' and attempt['event'] == EVENT
         and attempt['binding'] == binding and attempt['profile'] == GPU_PROFILE
         and attempt['framework_files'] == spec['framework_files'] and attempt['protocol'] == spec['protocol_pin'],
         'ATTEMPT_BOUND_TO_PROFILE_AND_SOURCES')
    need(attempt['science_qualification_passed'] is True and attempt['failures'] == []
         and attempt['resource_passed'] is True and attempt['input_postcheck_passed'] is True
         and attempt['parent_budget_passed'] is True and attempt['bundle_validation'] == bundle,
         'ALL_INDEPENDENT_QUALIFICATION_GATES')
    need(attempt['published_except_attempt'] == {name: pin(raw) for name, raw in files.items()
                                               if name not in (ATTEMPT_NAME, WRAPPER_MANIFEST)}, 'ATTEMPT_FULL_OUTPUT_PINS')
    need(0 <= attempt['parent_cpu_before_attempt_receipt'] < 10
         and 0 <= attempt['wall_seconds_before_attempt_receipt'] < 180
         and 0 <= attempt['reaped_child_cpu_seconds'] <= 240
         and attempt['production_adoption'] is False and attempt['unpriced_NDU_or_accuracy_claimed'] is False,
         'COMPLETE_RETAINED_COST_SCOPE')
    return {'schema': 'hepta-kaggle-sixff-collection-qualification-v1', 'event': EVENT,
            'qualified': True, 'source_sha256': spec['source_pin']['sha256'], 'intent_sha256': record['digest'],
            'protocol': spec['protocol_pin'], 'artifact_pins': {n: pin(b) for n, b in files.items()},
            'resource_profile': GPU_PROFILE, 'science': bundle, 'production_adoption': False,
            'economic_NDU_claimed': False, 'private_data_used_on_public_profile': False,
            'same_historical_ROCm_epoch': False, 'provider_monetary_price_unknown': True}
