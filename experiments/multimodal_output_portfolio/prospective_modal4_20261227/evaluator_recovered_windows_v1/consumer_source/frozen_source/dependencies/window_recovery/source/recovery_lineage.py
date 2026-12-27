"""Explicit read-only lineage between original selection and amended runtime IO."""
from pathlib import Path
from pp_io import (read, parse, external, source, pin, normal, tool, require_archive,
                   verify_archive, verify_expanded)


ROOT = Path(__file__).resolve().parents[1]


def lineage():
    value = parse(read(ROOT / 'metadata/RECOVERY_LINEAGE.json', 1 << 20))
    if value['schema'] != 'ndu.modal4.prospective-native-link-recovery-lineage.v1':
        raise ValueError('Explicit independent recovery lineage')
    return value


def inherited_phase(binding, phase, current_source_sha):
    saved = lineage()
    if phase in ('select', 'head'):
        expected = saved['original_selection' if phase == 'select' else 'original_head']
        if binding != expected:
            raise ValueError('Exact inherited original selection or HEAD proof')
        return Path(saved['original_root']), saved['original_source_manifest_sha256']
    return ROOT, current_source_sha


def _failed_attempt(value, expected_source):
    records = value['normal_originals']
    request = parse(external(records['request'], 1 << 20))
    start, status, logs = (tool(external(records[k], 1 << 20)) for k in ('start', 'status', 'logs'))
    if (request['idempotency_key'] != value['normal_key'] or start['job']['id'] != value['job_id']
            or status['job_id'] != value['job_id'] or logs['job_id'] != value['job_id']
            or start['launch']['ok'] is not True or status['state'] != 'failed' or status['exit_code'] != 1
            or any(status[k] is not True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
            or any(status[k] is not False for k in ('automatic_retry', 'timed_out', 'cancelled'))):
        raise ValueError('Original failed attempt retained as failed, complete and terminal')
    for k in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        if start['job'][k] != request[k]:
            raise ValueError('Failed request/start original mismatch')
    for name in ('stdout', 'stderr'):
        item = logs[name]
        raw = bytes.fromhex(item['bytes_hex'])
        if (item['offset'] != 0 or item['next_offset'] != item['size'] or len(raw) != item['size']
                or item['eof'] is not True or item['text'].encode() != raw
                or status['log_bytes'][name] != {'seen': len(raw), 'stored': len(raw)}
                or status['log_errors'][name] is not None or status['log_synced'][name] is not True
                or status['log_truncated'][name] is not False):
            raise ValueError('Original failed attempt full durable streams')
    receipt = parse(external(value['receipt'], 1 << 20))
    archived = require_archive(receipt['archive'])
    if (receipt['passed'] is not False or receipt['error']['message'] != 'Bounded regular input'
            or receipt['phase'] != 'window' or receipt['ordinal'] != value['ordinal']
            or receipt['source_manifest_sha256'] != expected_source
            or archived['archive_record'] != {k: value['archive'][k] for k in ('bytes', 'sha256')}):
        raise ValueError('Exact preserved failed codec-admission prefix')
    verify_archive(value['archive']['path'], archived['archive_record'], archived['members'], cap=2 << 20)
    verify_expanded(value['root'], archived['members'], cap=2 << 20)
    process = parse(read(Path(value['root']) / 'PROCESS.json', 1 << 20))
    operations = parse(read(Path(value['root']) / 'ACTUAL_OPERATOR_IO.json', 65536))
    if (process['status'] != 'FAILED' or process['error']['message'] != 'Bounded regular input'
            or operations['encoder_or_model_calls'] != 0 or operations['prospective_score_or_training_calls'] != 0
            or any(name.startswith(('records/', 'captures/', 'public/observed/', 'private/targets/'))
                   for name in archived['members'])):
        raise ValueError('Failure stayed before media/codec extraction and model evaluation')
    return {'job_id': value['job_id'], 'ordinal': value['ordinal'], 'archive': value['archive'],
            'state': 'failed', 'exit_code': 1, 'full_original_prefix_retained': True}


def admit_recovery(binding, publication, args, output):
    saved = lineage()
    original_files = source(Path(saved['original_root']), saved['original_source_manifest_sha256'])
    if original_files != saved['original_source_files']:
        raise ValueError('Every original frozen producer member is unchanged')
    current = source(ROOT, args.source_manifest)
    changed = set(saved['changed_original_files'])
    for name, expected in original_files.items():
        if name not in changed and current.get(name) != expected:
            raise ValueError('Original extraction, cohort, codec, or generic IO member changed: ' + name)
    if (binding['selection_job'] != saved['original_selection'] or binding['head_job'] != saved['original_head']
            or binding['checkpoint_export'] != saved['checkpoint_export']
            or binding['model_freeze_identity'] != saved['model_freeze_identity']):
        raise ValueError('Same original model, mode freeze, selection, and HEAD')
    selected_publication = parse(external(saved['selection_publication'], 65536))
    if (selected_publication['prospective_plan_identity'] != saved['preparation_plan_identity']
            or selected_publication['prospective_encoder_lock'] != saved['encoder_lock']
            or publication['prospective_plan_identity'] != saved['preparation_plan_identity']
            or publication['prospective_encoder_lock'] != saved['encoder_lock']):
        raise ValueError('Original preselection plan and encoder lock, no retrospective rewrite')
    phase = 'collect' if args.phase == 'collect' else 'window_%02d' % args.ordinal
    expected_key = saved['recovery_key_pattern'].format(phase=phase)
    if (binding['normal_key'] != expected_key or publication['authorize_once'] != expected_key
            or str(args.output) != saved['recovery_root'] + '/first_' + phase
            or publication['commit'] != 'sha256:' + args.source_manifest
            or publication['source_publication_kind'] != 'immutable_runtime_source_package'
            or publication['github_commit_before_execution'] is not None):
        raise ValueError('Independent recovery operation key, output, and honest artifact publication')
    preflight = saved['preflight']
    proof = normal(preflight['normal_originals'], expected_job=preflight['job_id'], expected_key=preflight['normal_key'])
    receipt = parse(external(preflight['receipt'], 1 << 20))
    result = parse(external(preflight['result'], 65536))
    archive = require_archive(receipt['archive'])
    if (receipt['passed'] is not True or receipt['error'] is not None or result['passed'] is not True
            or result['new_component_manifest_sha256'] != preflight['new_component_manifest_sha256']
            or result['original_source_unchanged'] is not True
            or any(result[k] != 0 for k in ('system_file_mutations', 'media_opens', 'codec_decode_calls', 'encoder_calls', 'target_payload_reads'))
            or archive['archive_record'] != {k: preflight['archive'][k] for k in ('bytes', 'sha256')}):
        raise ValueError('Actual complete zero-media native-reader preflight')
    verify_archive(preflight['archive']['path'], archive['archive_record'], archive['members'], cap=4 << 20)
    verify_expanded(preflight['root'], archive['members'], cap=4 << 20)
    if len(saved['prior_failed_attempts']) != 7 or [x['ordinal'] for x in saved['prior_failed_attempts']] != list(range(7)):
        raise ValueError('All seven original failed attempts retained without survivor selection')
    failed = [_failed_attempt(x, saved['original_source_manifest_sha256']) for x in saved['prior_failed_attempts']]
    output.put('RECOVERY_LINEAGE.original.json', read(ROOT / 'metadata/RECOVERY_LINEAGE.json', 1 << 20))
    return {'schema': 'ndu.modal4.prospective-native-link-recovery-admission.v1', 'passed': True,
            'original_producer_source': saved['original_source_manifest_sha256'],
            'recovery_producer_source': args.source_manifest, 'native_exception': saved['native_exception'],
            'preparation_plan_identity': saved['preparation_plan_identity'],
            'model_freeze_identity': saved['model_freeze_identity'], 'original_selection_and_HEAD_inherited': True,
            'failed_attempts': failed, 'preflight_normal': proof,
            'original_generic_input_and_output_single_link_rule_unchanged': True,
            'actual_runtime_amendment_explicit': True, 'no_original_once_key_replay': True,
            'github_publication_before_recovery_execution_claimed': False}
