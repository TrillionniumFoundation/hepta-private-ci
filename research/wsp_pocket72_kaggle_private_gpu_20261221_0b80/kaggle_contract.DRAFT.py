"""Pure Kaggle six-call contract checks. No I/O, provider, or Torch import."""
import hashlib
import math
import re

EVENT = 'wsp0b80-pocket72-kaggle-private-t4-sixff-v1'
PROFILE_NAME = 'private-kaggle-t4-process-160-v1'
RESOURCE_NAME = 'hepta-process-resources.json'
SUPERVISION_NAME = 'hepta-gpu-supervision.json'
NATIVE_INPUT_NAME = 'hepta-input-attestation.json'
BUNDLE_NAME = 'SCIENCE_RESULT_BUNDLE.zip'
ATTEMPT_NAME = 'KAGGLE_ATTEMPT.json'
LOCK_NAME = 'KAGGLE_EVENT_LOCK.json'
INPUT_AFTER_NAME = 'KAGGLE_INPUT_POSTCHECK.json'
BOOTSTRAP_FAILURE_NAME = 'KAGGLE_BOOTSTRAP_FAILURE.json'
STREAMS = ('SCIENTIFIC_STDOUT.bin', 'SCIENTIFIC_STDERR.bin')
PUBLISH_NAMES = frozenset((RESOURCE_NAME, SUPERVISION_NAME, NATIVE_INPUT_NAME,
    BUNDLE_NAME, ATTEMPT_NAME, LOCK_NAME, INPUT_AFTER_NAME, BOOTSTRAP_FAILURE_NAME, *STREAMS))
PUBLISH_TOTAL = 3 << 20
STREAM_CAP = RECEIPT_CAP = 64 << 10


def need(ok, code):
    if not ok:
        raise ValueError(code)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def digest_word(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def complete_inventory(protocol, protocol_pin):
    need(set(protocol_pin) == {'bytes', 'sha256'}
         and type(protocol_pin['bytes']) is int and 0 < protocol_pin['bytes'] <= RECEIPT_CAP
         and digest_word(protocol_pin['sha256']), 'PROTOCOL_FILE_PIN')
    result = {name: {'bytes': row['bytes'], 'sha256': row['sha256']}
              for name, row in protocol['private_files'].items()}
    need('SCIENCE_PROTOCOL.json' not in result and len(result) == 6, 'SIX_DATA_FILES_PLUS_PROTOCOL')
    result['SCIENCE_PROTOCOL.json'] = dict(protocol_pin)
    for name, row in result.items():
        need(type(name) is str and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,119}', name)
             and type(row['bytes']) is int and 0 < row['bytes'] <= 4 << 20
             and digest_word(row['sha256']), 'INPUT_INVENTORY')
    need(sum(x['bytes'] for x in result.values()) <= 1 << 20, 'INPUT_TOTAL_1M')
    return result


def native_binding(value, protocol, protocol_pin):
    fields = {'schema', 'request_id', 'intent_sha256', 'manifest_sha256', 'dataset_ref',
              'files', 'all_file_bytes_verified', 'before_task_execution'}
    need(type(value) is dict and set(value) == fields
         and value['schema'] == 'hepta-input-attestation-v1' and value['request_id'] == EVENT
         and digest_word(value['intent_sha256']) and digest_word(value['manifest_sha256'])
         and value['all_file_bytes_verified'] is True and value['before_task_execution'] is True,
         'ORIGINAL_KAGGLE_INPUT_ATTESTATION')
    ref = value['dataset_ref']
    need(type(ref) is str and re.fullmatch('[A-Za-z0-9_-]{1,80}/hepta-input-[a-f0-9]{24}', ref),
         'ORIGINAL_PRIVATE_DATASET_REFERENCE')
    need(type(value['files']) is list and len(value['files']) == 7, 'SEVEN_NATIVE_FILES')
    rows = {}
    for row in value['files']:
        need(type(row) is dict and set(row) == {'name', 'bytes', 'sha256'}
             and type(row['name']) is str and row['name'] not in rows, 'NATIVE_FILE_FIELDS')
        rows[row['name']] = {k: row[k] for k in ('bytes', 'sha256')}
    need(rows == complete_inventory(protocol, protocol_pin), 'NATIVE_COMPLETE_BYTE_INVENTORY')
    return {'task_id': EVENT, 'intent_sha256': value['intent_sha256'],
            'manifest_sha256': value['manifest_sha256'], 'dataset_ref': ref,
            'account_identity_sha256': hashlib.sha256(('kaggle:' + ref.split('/')[0].casefold()).encode()).hexdigest()}


def resource_pass(resource, supervision, profile, binding, ram_policy):
    """Receipts are mandatory; exit0 alone is never scientific acceptance."""
    need(type(resource) is dict and resource.get('schema') == 'hepta-private-gpu-resources-v1'
         and resource.get('profile') == profile and profile.get('name') == PROFILE_NAME
         and resource.get('binding') == binding and resource.get('phase') == 'final', 'RESOURCE_IDENTITY')
    need(resource.get('scientific_source_entered') is True
         and resource.get('scientific_source_returned') is True
         and 'failure_class' not in resource and 'finalization_failure_class' not in resource,
         'RESOURCE_NORMAL_RETURN_REQUIRED')
    need(resource.get('torch_import_attempts') == resource.get('torch_import_returned') == 1
         and resource.get('child_cuda_visible_devices') == '0'
         and resource.get('cgroup_enforced_by_this_runner') is False, 'RESOURCE_SCOPE')
    limits = resource['actual_rlimits']
    need(limits['AS'] == [-1, -1] and type(limits['CPU']) is list and len(limits['CPU']) == 2
         and all(type(x) is int for x in limits['CPU'])
         and 0 < limits['CPU'][0] <= limits['CPU'][1] <= profile['cpu_hard_seconds']
         and limits['CPU'][0] <= profile['cpu_soft_seconds']
         and len(resource['affinity']) == len(set(resource['affinity'])) == profile['affinity_count']
         and all(type(x) is int and x >= 0 for x in resource['affinity'])
         and type(resource['nice']) is int and resource['nice'] >= profile['nice'],
         'RESOURCE_LIMITS')
    for name, cap in (('FSIZE', profile['file_bytes']), ('NOFILE', profile['nofile']), ('CORE', 0)):
        need(type(limits[name]) is list and len(limits[name]) == 2
             and all(type(x) is int and 0 <= x <= cap for x in limits[name])
             and limits[name][0] <= limits[name][1], 'RESOURCE_OTHER_LIMITS')
    for side in ('before', 'after'):
        ram = resource['instance_' + side]
        kind = ram_policy(ram['memory'], ram['finite_ancestor_memory_max'], ram['vendor'], ram['product'],
                          admission=side == 'before', headroom=ram['finite_ancestor_headroom_bytes'])
        need(ram['kind'] == kind and ram['cgroup_write_count'] == 0
             and ram['provider_api_ram_quota_observed'] is False, 'INSTANCE_RECEIPT')
    before, after = resource['instance_before'], resource['instance_after']
    need(before['kind'] == after['kind']
         and before['finite_ancestor_memory_max'] == after['finite_ancestor_memory_max']
         and before['memory']['MemTotal'] == after['memory']['MemTotal'], 'INSTANCE_STABLE_CAPACITY')
    gpu = resource['gpu']
    need(gpu['name'] in profile['gpu_names'] and (gpu['major'], gpu['minor']) == (7, 5)
         and type(gpu['total_bytes']) is int and gpu['total_bytes'] >= profile['gpu_total_min_bytes']
         and type(gpu['free_before_bytes']) is int and gpu['free_before_bytes'] >= profile['gpu_free_min_bytes']
         and gpu['allocator_budget_is_not_all_driver_allocations'] is True, 'DEVICE_RECEIPT')
    for field in ('torch_peak_allocated_bytes', 'torch_peak_reserved_bytes'):
        need(type(resource.get(field)) is int
             and 0 <= resource[field] <= profile['torch_allocator_limit_bytes'], 'ALLOCATOR_PEAK')
    need(type(resource['self_peak_rss_bytes']) is int
         and 0 <= resource['self_peak_rss_bytes'] <= profile['group_rss_sample_limit_bytes'], 'CHILD_MAXRSS')
    for field in ('self_cpu_seconds_before_receipt', 'reaped_child_cpu_seconds_before_receipt',
                  'wall_seconds_before_receipt'):
        need(type(resource[field]) in (int, float) and math.isfinite(resource[field])
             and resource[field] >= 0, 'CHILD_TIME_VALUES')
    need(resource['self_cpu_seconds_before_receipt'] + resource['reaped_child_cpu_seconds_before_receipt']
         <= profile['group_cpu_sample_limit_seconds']
         and resource['wall_seconds_before_receipt'] <= profile['wall_seconds'], 'CHILD_TIME_LIMITS')
    need(type(supervision) is dict and supervision.get('schema') == 'hepta-private-gpu-supervision-v1'
         and supervision.get('profile') == profile and supervision.get('binding') == binding
         and supervision.get('reason') is None and supervision.get('cloud_execution_stopped') is True
         and supervision.get('cloud_process_group_alive') is False
         and supervision.get('child_exit_code') == 0, 'SUPERVISION_IDENTITY')
    need(supervision.get('popen_attempts') == supervision.get('popen_returned') == 1
         and type(supervision.get('owned_pid')) is int and supervision['owned_pid'] > 1
         and resource['pid'] == supervision['owned_pid'], 'ONE_OWNED_CHILD_PID')
    need(type(supervision.get('root_start_ticks')) is int and supervision['root_start_ticks'] > 0
         and type(supervision.get('samples')) is int and supervision['samples'] > 0,
         'SUPERVISION_ROOT_OBSERVED')
    elapsed = supervision.get('child_wall_before_cleanup_seconds')
    need(type(elapsed) in (int, float) and math.isfinite(elapsed)
         and 0 <= elapsed <= profile['wall_seconds'], 'COMPLETE_CHILD_WALL_ACCEPTANCE')
    for field, cap in (('peak_group_rss_sample_bytes', profile['group_rss_sample_limit_bytes']),
                       ('peak_group_cpu_sample_seconds', profile['group_cpu_sample_limit_seconds']),
                       ('peak_group_process_count', profile['owned_group_process_max']),
                       ('max_proc_entries_scanned', profile['proc_scan_max'])):
        value = supervision.get(field)
        need(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= cap, 'SUPERVISION_LIMIT')
    need(supervision.get('output_truncated') is False, 'COMPLETE_STREAMS')
    return True
