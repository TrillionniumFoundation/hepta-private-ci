"""Local resource provenance and saved-result checks. No policy evaluation."""
from pathlib import Path
import os
import migration_common_ordered as m


def prepared_slot(row, original, official):
    index = row['batch_index']
    m.need(1 <= index < 20 and row['scientific_batch_id'] == original['request_id'] and
           row['cases'] == original['cases'] and row['files'] == original['private_inventory'] and
           row['original_prepared_row'] == m.pin(m.jb(original)), 'exact original scientific batch')
    job = Path(row['directory'])
    m.need(job == m.ROOT / 'jobs' / ('audit_%02d' % index), 'declared local directory')
    m.read(job / 'code.py', 1 << 20, row['code'])
    m.need(row['code']['sha256'] == m.ENTRY_SHA, 'original Entry byte identity')
    payload_raw = m.read(job / 'LOCAL_PAYLOAD.json', 65536, row['payload'])
    payload = m.unique(payload_raw)
    specification = m.unique(m.read(job / 'LOCAL_EXECUTION_SPEC.json', 65536, row['execution_spec']))
    input_manifest = m.unique(m.read(job / 'LOCAL_INPUT_MANIFEST.json', 128 << 10, row['input_manifest']))
    owner = dict(host='rog', uid=os.geteuid(), resource_kind='local-supervised-process', event=m.EVENT)
    m.need(specification['owner'] == owner and input_manifest['owner'] == owner and
           specification['source'] == row['code'] and specification['profile'] == official.PROCESS_PROFILE and
           specification['input_manifest'] == row['input_manifest'] and
           specification['original_prepared_row'] == row['original_prepared_row'], 'actual local owner and inputs')
    local_id = row['local_execution_id']
    expected_identity = dict(job_id=local_id, payload_sha256=row['execution_spec']['sha256'],
        endpoint='local-process://rog/' + local_id, kernel_id='not-applicable/local-process',
        session_id=local_id + '/single-process-session')
    m.need(official.identity(payload) == expected_identity and payload['code_sha256'] == m.ENTRY_SHA and
           payload['compatibility_names_do_not_claim_colab_authentication'] is True and
           payload['legacy_task_field_is_scientific_batch_label_only'] is True,
           'explicit local identity, no fictional provider binding')
    private = payload['private_inputs']
    m.need(private == dict(process_profile=official.PROCESS_PROFILE.copy(),
        manifest_sha256=row['input_manifest']['sha256'], files=row['files'],
        total_bytes=sum(x['bytes'] for x in row['files']),
        router_binding=dict(task_id=row['scientific_batch_id'],
            intent_sha256=row['execution_spec']['sha256'], account_identity_sha256=m.pin(m.jb(owner))['sha256'])),
        'truthful local provenance in legacy-format fields')
    m.need({p.name for p in (job / 'inputs').iterdir()} == {x['name'] for x in row['files']},
           'same five-file namespace')
    for item in row['files']:
        m.read(job / 'inputs' / item['name'], 4 << 20, item)
    m.need(input_manifest['files'] == [dict(x, path=str(job / 'inputs' / x['name'])) for x in row['files']],
           'exact local path map')
    before_raw = m.read(job / 'work' / official.ATTESTATION, 65536, row['before_attestation'])
    m.need(before_raw == official.canonical(official.attestation(payload, job / 'inputs', after=False)),
           'actual before-child format-compatible attestation')
    bootstrap = m.read(job / 'bootstrap.py', 65536, row['bootstrap'])
    # The value was checked against PROCESS_PROFILE above. Restore its original
    # insertion order only for repr-based source regeneration; saved bytes stay fixed.
    generation_payload = dict(payload, private_inputs=dict(
        private, process_profile=official.PROCESS_PROFILE.copy()))
    m.need(bootstrap == official.child_bootstrap(generation_payload, job / 'work', job / 'inputs').encode(),
           'unchanged official limits generator applied to local identity')
    return job, payload, expected_identity


def result_bytes(row, original, cases, seal, manifest, c, official):
    job, payload, identity = prepared_slot(row, original, official)
    end_raw = m.read(job / 'CHILD_END.json', 1 << 20)
    end = m.unique(end_raw)
    start_raw = m.read(job / 'CHILD_START.json', 1 << 20)
    start = m.unique(start_raw)
    pid_record = m.unique(m.read(job / 'CHILD_PID.json', 65536, end['pid_record']))
    m.need(pid_record['start'] == m.pin(start_raw) and
           pid_record['supervisor_pid'] == pid_record['process_group_id'] == end['supervisor_pid'] and
           pid_record['local_execution_id'] == row['local_execution_id'], 'observed local supervisor PID binding')
    expected_argv = ['/usr/bin/timeout', '--signal=KILL', '60s', '/usr/bin/python3',
                     '-I', '-B', str(job / 'bootstrap.py'), str(job / 'code.py')]
    m.need(start['argv'] == expected_argv and start['cwd'] == str(job / 'work') and
           start['local_execution_id'] == row['local_execution_id'] and
           start['scientific_batch_id'] == row['scientific_batch_id'] and
           start['before_inputs_verified'] is True and start['retry_count'] == 0,
           'single bounded local process request')
    m.need(end['start'] == m.pin(start_raw) and end['process_returned'] is True and
           end['returncode'] == 0 and end['parent_timeout_guard_triggered'] is False and
           end['process_group_absent_after_wait'] is True and
           end['local_execution_id'] == row['local_execution_id'] and
           end['private_inputs_unchanged_after_child'] is True,
           'known stopped local child and unchanged inputs')
    for name in ('stdout', 'stderr'):
        m.read(job / (name + '.log'), 4 << 20, end[name])
    after_raw = m.read(job / 'AFTER_ATTESTATION.json', 65536, end['after_attestation'])
    m.need(after_raw == official.canonical(official.attestation(payload, job / 'inputs', after=True)),
           'separate after-child observation; before record untouched')
    resource_raw = m.read(job / 'work' / official.RESOURCE_ATTESTATION, 65536, end['resources'])
    resources = m.unique(resource_raw)
    official.verify_resource_receipt(resources, payload)
    m.need(resources['source_imports_before_limits'] is False and type(resources['pid']) is int and
           resources['pid'] > 0 and resources['pid'] != end['supervisor_pid'] and
           resources['actual_rlimits'] == {'CPU': [45, 46], 'AS': [1 << 30, 1 << 30],
                'FSIZE': [4 << 20, 4 << 20], 'NOFILE': [64, 64], 'CORE': [0, 0]},
           'observed scientific-child profile, not a provider attestation')
    raw = m.read(job / 'work' / 'FIXED_C_RESULT.zip', 4 << 20, end['result'])
    report, decoded = c.read_case_archive(raw, row['batch_index'], cases)
    m.need(report['event'] == c.EVENT and report['phase'] == 'audit' and
           report['request_id'] == row['scientific_batch_id'] and report['batch_input'] == original['batch'] and
           report['entry_sha256'] == m.ENTRY_SHA and report['modules'] == manifest['modules'] and
           report['runtime_identity_sha256'] == m.pin(m.jb(identity))['sha256'] and
           report['input_attestation_sha256'] == row['before_attestation']['sha256'] and
           report['resources_sha256'] == m.pin(resource_raw)['sha256'], 'same scientific result and local resources')
    inventory = {r['name']: r for r in row['files']}
    m.need(report['payload_input'] == {k: inventory['PAYLOAD.zip'][k] for k in ('bytes', 'sha256')} and
           report['global_release'] == dict(global_seal=m.pin(m.read(m.ROOT / 'metadata' / 'GLOBAL_SEAL.json')),
               candidate_artifact=seal['batches'][row['batch_index']]['artifact'],
               all_case_byte_pins_verified_before_law_read=True), 'unchanged payload and global release')
    m.need(all(x['permitted'] is True for x in report['source_open_audit']) and
           all(report['counts'][k] == 0 for k in ('Actor', 'Bellman_max_DP', 'new_worlds')),
           'same scientific read boundary and zero new model work')
    for key, value in report['counts'].items():
        m.need(type(value) is int and value >= 0, 'exact work count')
    for (_record, value, _expanded), case in zip(decoded, cases):
        m.need(value['group'] == case['group'] and value['split'] == case['split'] and
               value['outcome'] == 'AUDITED' and
               value['candidate_outcome'] == seal['cases'][case['index']]['record']['outcome'] and
               value['extra_price'] == '0' and value['production_NDU'] is False and
               value['all_state_gate_claim'] is False and value['independent_law_used_for_construction'] is False,
               'complete exact original audit scope; quality may be negative')
    binding = dict(execution_kind='local-supervised-process', local_execution_id=row['local_execution_id'],
        scientific_batch_id=row['scientific_batch_id'], job_id=row['local_execution_id'],
        endpoint=identity['endpoint'], runtime_identity_sha256=report['runtime_identity_sha256'],
        before_attestation_sha256=row['before_attestation']['sha256'], resources_sha256=m.pin(resource_raw)['sha256'],
        start=m.pin(start_raw), end=m.pin(end_raw), result=m.pin(raw), child_pid=resources['pid'],
        provider_receipt_claim=False, process_group_stopped=True, private_inputs_after_unchanged=True,
        raw_legacy_colab_receipts_not_fabricated=True)
    return raw, report, decoded, binding
