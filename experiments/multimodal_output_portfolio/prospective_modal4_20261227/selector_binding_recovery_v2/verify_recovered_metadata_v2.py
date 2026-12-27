"""Read saved H metadata only; never import or invoke the recovered receiver."""
from pathlib import Path
import hashlib
import json
import os


ROOT = Path('/workspace/scratch/29c21622cfa1')
OUT = ROOT / 'repo_audit_n7_selector_binding_v2'
RECOVER = ROOT / 'root_n7_public_plan_actual_v1/recover_selector'
V1 = ROOT / 'repo_audit_n7_selector_binding_v1'
WINDOW = ROOT / 'root_n7_cpu_port_v1/candidate_v2/frozen_source/dependencies/window'
EXPORT = ROOT / 'hepta-private-ci/experiments/multimodal_output_portfolio/prospective_modal4_20261227/checkpoint_export_actual_v2'
JOB = '1a2b790494a-d253-3db68'
EXPECTED = {
    'RUNTIME_REQUEST.original.json': (4644, '14d8deaea02de8609711441e4a6d087ea0e88d94bb922eda88c805b92dee7b68'),
    'PLAN.original.json': (5121, 'ae1cafd94f63771666dd97c4830c93ed015b37b1bd18017c7326caed8c05fefc'),
    'receive_checkpoint.original.py': (23521, '38de53a5061bbce768729e64dfa8909ef4cc10e9972bd6d62dd89a4ddfda2539'),
}
checks = []
inputs = []


def parse(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError('Duplicate JSON field: ' + k)
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check(name, value):
    row = {'name': name, 'passed': value is True}
    checks.append(row)
    if value is not True:
        raise ValueError(name)


def save(name, raw):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if name.startswith(('tool_originals/', 'extracted/', 'normal_streams/')) and path.read_bytes() == raw:
            return {'path': str(path), **pin(raw)}
        raise FileExistsError('Only the already exact extracted originals may be reused: ' + name)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise OSError('Local exact artifact readback')
    return {'path': str(path), **pin(raw)}


def jsave(name, obj):
    return save(name, (json.dumps(obj, ensure_ascii=False, sort_keys=True,
                                  indent=2, allow_nan=False) + '\n').encode('utf8'))


def input_bytes(path):
    raw = path.read_bytes()
    inputs.append({'path': str(path), **pin(raw)})
    return raw


def unwrap(raw):
    obj = parse(raw)
    check('saved tool has no error', obj.get('isError') is False)
    texts = [x['text'] for x in obj['content'] if x.get('type') == 'text']
    check('exactly one saved text result', len(texts) == 1)
    check('no alternate structured tool value', obj.get('structuredContent') is None)
    return parse(texts[0])


extracted = {}
for filename in ('REQUEST_FILE.original.json', 'RECEIVER_SOURCE_PLAN.original.json'):
    raw = input_bytes(RECOVER / filename)
    save('tool_originals/' + filename, raw)
    value = unwrap(raw)
    check(filename + ' is untruncated UTF8 complete-file return',
          value['truncated'] is False and value['encoding'] == 'utf-8')
    for item in value['files']:
        raw_file = item['text'].encode('utf8')
        check(item['path'] + ': complete original bytes/SHA',
              item['eof'] is True and pin(raw_file) == {'bytes': item['size'], 'sha256': item['sha256']})
        name = {'request.json': 'RUNTIME_REQUEST.original.json',
                'PLAN.json': 'PLAN.original.json',
                'receive_checkpoint.py': 'receive_checkpoint.original.py'}[Path(item['path']).name]
        check(name + ': expected frozen pin',
              (len(raw_file), pin(raw_file)['sha256']) == EXPECTED[name])
        rec = save('extracted/' + name, raw_file)
        extracted[name] = {'original_remote_path': item['path'], 'remote_version': item['version'],
                           'tool_original': filename, 'local_exact_original': rec}

request = parse((OUT / 'extracted/RUNTIME_REQUEST.original.json').read_bytes())
plan = parse((OUT / 'extracted/PLAN.original.json').read_bytes())
receiver = (OUT / 'extracted/receive_checkpoint.original.py').read_bytes()
installer = request['args'][4].encode('utf8')
installer_pin = save('extracted/INSTALLER_FROM_RUNTIME_REQUEST.original.py', installer)
check('recovered runtime request exact job and job directory', request['job_id'] == JOB
      and request['job_dir'] == '/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/' + JOB)
check('request pins the same original receiver and plan', request['args'][:4] == ['-I', '-B', '-S', '-c']
      and request['args'][-2:] == [EXPECTED['receive_checkpoint.original.py'][1], EXPECTED['PLAN.original.json'][1]])
check('request and plan use the original desktop codec interpreter', request['executable'] == plan['interpreter_entry'])
check('normal resource parameters match plan', request['timeout_seconds'] == plan['resource_contract']['normal_seconds'] == 180
      and request['memory_max_bytes'] == plan['resource_contract']['memory_bytes'] == 536870912
      and request['cpu_quota_percent'] == plan['resource_contract']['cpu_quota_percent'] == 100
      and request['nice'] == plan['resource_contract']['nice'] == 15)
check('original runtime request is not the exporter four-original request',
      'idempotency_key' not in request and request['job_id'] != plan['export_job_id'])

normal = {}
for name in ('desktop_status.original.json', 'desktop_logs.original.json'):
    raw = input_bytes(RECOVER / name)
    save('tool_originals/' + name, raw)
    normal[name] = unwrap(raw)
status, logs = normal['desktop_status.original.json'], normal['desktop_logs.original.json']
check('same receiver job, terminal exit0', status['job_id'] == logs['job_id'] == JOB
      and status['state'] == 'succeeded' and status['exit_code'] == 0)
check('receiver terminal complete/durable; no retry/timeout/cancellation',
      all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
      and all(status[k] is False for k in ('automatic_retry', 'timed_out', 'cancelled')))
check('same launch nonce in actual runtime request/status', request['launch_nonce'] == status['launch_nonce'])
for stream in ('stdout', 'stderr'):
    row = logs[stream]
    data = bytes.fromhex(row['bytes_hex'])
    check(stream + ': complete exact durable stream', row['offset'] == 0
          and row['next_offset'] == row['size'] == len(data) and row['eof'] is True
          and row['text'].encode('utf8') == data
          and status['log_bytes'][stream] == {'seen': len(data), 'stored': len(data)}
          and status['log_errors'][stream] is None and status['log_synced'][stream] is True
          and status['log_truncated'][stream] is False)
    save('normal_streams/' + stream + '.original.bin', data)
stdout_value = parse(bytes.fromhex(logs['stdout']['bytes_hex']))
check('actual stdout complete byte-admission success', stdout_value == {
    'error': None, 'new_scientific_calls': 0, 'passed': True, 'stage': 'complete_original_byte_admission'})

known = parse(input_bytes(V1 / 'EXPORTER_KNOWN_PINS.json'))
base = Path(plan['staged_root']).parent
transport_root = Path(extracted['PLAN.original.json']['original_remote_path']).parent
output = Path(plan['output'])
check('actual staged and receiver paths from fixed installed PLAN', str(base) == request['cwd']
      and transport_root == base / 'root_checkpoint_transport_destination_v1'
      and output == transport_root / 'first_receive_v1'
      and plan['transport_receipt'] == str(transport_root / 'CHECKPOINT_TRANSPORT_RECEIPT.json'))
check('source/destination and no-science plan', plan['schema'] == 'ndu.modal4.checkpoint-destination-plan.v1'
      and plan['source_host'] == 'rog' and plan['destination_host'] == 'desktop'
      and plan['no_model_media_target_native_or_selection_calls'] is True
      and plan['original_MODEL_FREEZE_paths_not_rewritten'] is True)
check('same original exporter identity', plan['export_job_id'] == known['job_id']
      and plan['export_normal_key'] == known['normal_key']
      and plan['original_root'] == known['original_root']
      and plan['export_commit'] == known['published_commit']
      and plan['export_source_manifest_sha256'] == known['source_manifest_sha256']
      and plan['model_freeze_identity'] == known['model_freeze_identity'])

for key, descriptor in plan['normal_originals'].items():
    expected = known['normal_originals'][key]
    local_raw = input_bytes(Path(expected['path']))
    check(key + ': destination will consume exact source exporter tool original',
          pin(local_raw) == {k: descriptor[k] for k in ('bytes', 'sha256')}
          == {k: expected[k] for k in ('bytes', 'sha256')}
          and descriptor['path'] == str(transport_root / ('normal_export/' + key.upper() + '.original.json')))

local_receipt = input_bytes(EXPORT / 'export_originals/first_checkpoint_export_v2.RECEIPT.json')
old_receipt = parse(local_receipt)
check('unchanged original exporter receipt staged beside original ZIP',
      pin(local_receipt) == {k: plan['accepted_local_receipt'][k] for k in ('bytes', 'sha256')}
      and plan['accepted_local_receipt']['path'] == plan['staged_root'] + '.RECEIPT.json')
check('whole original ZIP and manifest pin agree with retained exporter receipt',
      plan['original_archive_identity'] == old_receipt['archive']['archive_record']
      == old_receipt['archive']['verification']['archive_record']
      and plan['original_manifest_identity'] == old_receipt['archive']['verification']['manifest']
      and plan['archive_members'] == old_receipt['archive']['verification']['members'] == 39
      and plan['expanded_bytes'] == old_receipt['archive']['verification']['expanded_bytes'] == 16538951)
for key, name in (('result', 'EXPORT_RESULT.json'), ('model_freeze', 'MODEL_FREEZE.proposed.json')):
    check(key + ': original retained public bytes match receiver frozen input',
          pin(input_bytes(EXPORT / 'export_originals' / name)) == plan['required_archived_originals'][name]
          == {k: known['products'][key]['original_ROG'][k] for k in ('bytes', 'sha256')})

binding = {
    'root': plan['original_root'], 'staged_root': plan['staged_root'],
    'job_id': plan['export_job_id'], 'normal_key': plan['export_normal_key'],
    'normal_originals': plan['normal_originals'],
    'source_manifest_sha256': plan['export_source_manifest_sha256'],
    'published_commit': plan['export_commit'], 'receipt': plan['accepted_local_receipt'],
    'archive': {'path': plan['staged_root'] + '.original.zip', **plan['original_archive_identity']},
    'result': {'path': str(Path(plan['staged_root']) / 'EXPORT_RESULT.json'),
               **plan['required_archived_originals']['EXPORT_RESULT.json']},
    'model_freeze': {'path': str(Path(plan['staged_root']) / 'MODEL_FREEZE.proposed.json'),
                     **plan['required_archived_originals']['MODEL_FREEZE.proposed.json']},
    'transport_receipt': {'path': plan['transport_receipt'], 'bytes': None, 'sha256': None},
}
check('exact twelve-key checkpoint binding shape', set(binding) == {'root', 'staged_root', 'job_id', 'normal_key', 'normal_originals', 'source_manifest_sha256', 'published_commit', 'receipt', 'archive', 'result', 'model_freeze', 'transport_receipt'})
outer = parse(input_bytes(V1 / 'SELECTOR_BINDING.unresolved.json'))
outer['checkpoint_export'] = binding
extra = parse(input_bytes(V1 / 'SELECTOR_PUBLICATION_EXTRA_FIELDS.json'))
publication = parse(input_bytes(V1 / 'SELECTOR_PUBLICATION.unresolved.json'))
check('preselection exact plan and encoder lock retained', all(publication[k] == extra[k] for k in extra))
check('publication is deliberately not an authorization', publication['commit'] is None
      and publication['binding_sha256'] is None and publication['source_full_readback_passed'] is False
      and publication['actual_checkpoint_export_and_mode_freeze_verified'] is False)
jsave('SELECTOR_BINDING.paths_resolved.pending_transport_pin.json', outer)
jsave('SELECTOR_PUBLICATION.pending_root_authorization.json', publication)
jsave('SELECTOR_PUBLICATION_EXTRA_FIELDS.json', extra)

pathmap = {'schema': 'repo-audit.n7.selector-recovered-path-map.v2',
    'receiver_job': JOB, 'recovered_originals_verified': extracted,
    'inline_installer_from_runtime_request': installer_pin,
    'receiver_output_root': str(output), 'transport_control_root': str(transport_root),
    'export_original_root_rog': plan['original_root'], 'desktop_staged_original_root': plan['staged_root'],
    'checkpoint_export_binding_expected': binding,
    'actual_receiver_generated_binding_path': str(output / 'CHECKPOINT_EXPORT_BINDING.proposed.json'),
    'actual_receiver_result_path': str(output / 'RESULT.json'),
    'actual_receiver_process_path': str(output / 'PROCESS.json'),
    'complete_archive_readback_path': str(output / 'COMPLETE_ARCHIVE_READBACK.json'),
    'source_after_path': str(output / 'SOURCE_AFTER.json'),
    'staged_manifest': {'path': str(Path(plan['staged_root']) / 'FILE_MANIFEST.json'), **plan['original_manifest_identity']},
    'staged_checkpoint': {'path': str(Path(plan['staged_root']) / 'CHECKPOINT_WORDS.npz'),
                          **plan['required_archived_originals']['CHECKPOINT_WORDS.npz']},
    'compressed_input': plan['compressed_input'],
    'new_file_content_reads_needed': ['CHECKPOINT_TRANSPORT_RECEIPT.json',
        'first_receive_v1/CHECKPOINT_EXPORT_BINDING.proposed.json',
        'first_receive_v1/RESULT.json', 'first_receive_v1/PROCESS.json'],
    'path_basis': 'Exact actual runtime request, source and PLAN; not a prospective template.',
    'product_body_and_current_destination_identity_not_yet_independently_read_here': True,
    'normal104_0_is_actual_but_does_not_replace_current_product_readback': True,
    'original_model_freeze_paths_must_remain_unchanged': True,
    'receiver_runtime_request_must_not_replace_original_exporter_request': True}
jsave('ACTUAL_PATH_MAP.json', pathmap)

mandatory = []
for label, path, purpose in [
    ('transport_receipt', plan['transport_receipt'], 'Obtain exact bytes/SHA; validate same job, plan, source, source-normal and original archive fields.'),
    ('producer_saved_binding', str(output / 'CHECKPOINT_EXPORT_BINDING.proposed.json'), 'Use the actual producer-saved twelve-field binding, comparing every field against ACTUAL_PATH_MAP.'),
    ('receiver_result', str(output / 'RESULT.json'), 'Bind the two previous exact outputs, same freeze, zero scientific calls and full original-byte readback.'),
    ('receiver_process', str(output / 'PROCESS.json'), 'Confirm PASSED/error null/finalization_errors empty, same job/source/plan and complete stage.')]:
    mandatory.append({'name': label, 'host': 'desktop', 'path': path, 'max_bytes': 1 << 20,
                      'bytes': None, 'sha256': None, 'purpose': purpose})
known_controls = [{'name': 'source_export_receipt', **plan['accepted_local_receipt']}]
known_controls += [{'name': 'source_export_normal_' + k, **v} for k, v in plan['normal_originals'].items()]
fetch = {'schema': 'repo-audit.n7.selector-minimal-readonly-fetch.v2',
    'no_calls_issued_by_this_peer': True,
    'priority_0_actual_small_outputs_full_read': mandatory,
    'priority_1_source_original_destination_controls': known_controls,
    'priority_1_comment': 'These five pins already match retained published source originals. Direct destination full read can be batched (6989 B total); selector independently enforces exact bytes again.',
    'priority_2_receiver_full_claim_evidence': [
        {'path': str(output / 'COMPLETE_ARCHIVE_READBACK.json'), 'max_bytes': 1 << 20},
        {'path': str(output / 'SOURCE_AFTER.json'), 'max_bytes': 65536}],
    'no_retransfer_or_decompression_or_receiver_start': True,
    'large_staged_files_need_not_be_downloaded_for_this_metadata_gate': True,
    'selector_admit_export_will_read_full_zip_and_all_expanded_originals': True,
    'preserve_exact_outer_normal_tool_bytes_and_inner_large_integers': True}
check('five destination source-original controls exact total', sum(x['bytes'] for x in known_controls) == 6989)
jsave('MINIMAL_READONLY_FETCH.json', fetch)

read_source_names = ('source/pp_admission.py', 'source/pp_io.py', 'source/pp_selection.py',
                     'source/pp_contract.py', 'source/run_prospective_windows.py')
source_reads = []
for rel in read_source_names:
    p = WINDOW / rel
    source_reads.append({'path': str(p), **pin(input_bytes(p)), 'scope': 'Full source read; no import or invocation.'})
p = ROOT / 'root_n7_cpu_port_v1/candidate_v2/frozen_source/source/n7_upstream.py'
source_reads.append({'path': str(p), **pin(input_bytes(p)), 'scope': 'Full source read; preselection publication and CPU lock equality.'})
source_reads.append({'path': str(OUT / 'extracted/receive_checkpoint.original.py'), **pin(receiver),
                     'scope': 'Full recovered receiver source; not executed.'})
source_reads.append({'path': str(OUT / 'extracted/INSTALLER_FROM_RUNTIME_REQUEST.original.py'), **pin(installer),
                     'scope': 'Full inline installer source from original runtime request; not executed.'})
jsave('SOURCE_READ_IDENTITIES.json', source_reads)
jsave('EXTRACTED_FILES.json', extracted)
jsave('INPUT_IDENTITIES.json', inputs)
summary = {'schema': 'repo-audit.n7.selector-recovered-metadata-checks.v2',
    'passed': True, 'checks': checks, 'checks_count': len(checks),
    'receiver_normal': {'job_id': JOB, 'state': status['state'], 'exit_code': status['exit_code'],
                        'complete_durable_stream_bytes': {'stdout': 104, 'stderr': 0}},
    'candidate_or_receiver_execution': 0, 'h_calls': 0, 'git_operations': 0,
    'csv_media_target_model_reads': 0, 'transfers_or_selections': 0,
    'readiness': 'Actual path and invocation established; four produced controls still need direct root readback.'}
jsave('METADATA_CHECKS.json', summary)
print(json.dumps({'passed': True, 'checks': len(checks), 'source_and_plan_extracted': True,
                  'receiver_normal': JOB, 'science_calls': 0, 'h_calls': 0}, sort_keys=True))
