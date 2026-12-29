"""Read only retained source/normal/receipt metadata; never import producer code."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
ACTUAL = BASE / 'root_n7_select_actual_v1/actual_recovery'
N7 = BASE / 'root_n7_cpu_port_v1/candidate_v2'
OLD = N7 / 'frozen_source/dependencies/window'
NEW_SHA = 'ce2abc2d1b6a965cf6029eb82c3f794351eb5fc0beca927f2de7a55e98dd3dcf'
OLD_SHA = 'afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def decode(raw):
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def tool(raw):
    value = decode(raw)
    if 'content' in value:
        if value.get('isError'):
            raise ValueError('Retained tool error')
        if value.get('structuredContent') is not None:
            value = value['structuredContent']
        else:
            texts = [item['text'] for item in value['content'] if item.get('type') == 'text']
            if len(texts) != 1:
                raise ValueError('One original JSON result')
            value = decode(texts[0])
    return value


def put(name, value):
    raw = value if isinstance(value, bytes) else (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()
    path = OUT / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError('Complete report readback')
    return pin(raw)


def main():
    checks = []

    def check(label, condition):
        checks.append({'label': label, 'passed': bool(condition)})
        if not condition:
            raise ValueError(label)

    old_raw = (OLD / 'SOURCE_MANIFEST.json').read_bytes()
    source_raw = (ACTUAL / 'SOURCE_MANIFEST.json').read_bytes()
    check('original_source_manifest', pin(old_raw)['sha256'] == OLD_SHA)
    check('actual_recovery_source_manifest', pin(source_raw)['sha256'] == NEW_SHA)
    old = decode(old_raw)['files']
    files = decode(source_raw)['files']
    changed, same, added, ast_files, diffs = [], [], [], [], []
    for name, expected in files.items():
        raw = (ACTUAL / name).read_bytes()
        check('source_bytes:' + name, pin(raw) == expected)
        raw.decode('utf-8')
        if name.endswith('.py'):
            ast.parse(raw, filename=name)
            ast_files.append(name)
        if name not in old:
            added.append(name)
        elif expected == old[name]:
            check('original_member:' + name, (OLD / name).read_bytes() == raw)
            same.append(name)
        else:
            before = (OLD / name).read_bytes()
            check('changed_member_original:' + name, pin(before) == old[name])
            changed.append(name)
            diffs.extend(difflib.unified_diff(before.decode().splitlines(True), raw.decode().splitlines(True),
                         fromfile='original_afc/' + name, tofile='actual_ce2/' + name))
    check('no_original_source_deleted', set(old) <= set(files))
    lineage_raw = (ACTUAL / 'metadata/RECOVERY_LINEAGE.json').read_bytes()
    lineage = decode(lineage_raw)
    check('explicit_changed_set', set(changed) == set(lineage['changed_original_files']))
    check('original_25_identity', lineage['original_source_files'] == old)
    check('original_source_still_afc', lineage['original_source_manifest_sha256'] == OLD_SHA)
    plan_raw = (BASE / 'root_n7_public_plan_actual_v1/originals/PREPARATION_PLAN.json').read_bytes()
    plan = decode(plan_raw)
    check('same_actual_preselection_identity', plan['identity'] == lineage['preparation_plan_identity'])
    check('plan_did_not_rewrite_source', plan['value']['producer_source']['sha256'] == OLD_SHA)
    check('same_plan_encoder_lock', plan['value']['encoder_lock'] == lineage['encoder_lock'])
    check('same_model_freeze', plan['value']['model_freeze_identity'] == lineage['model_freeze_identity'])
    for flag in ('selection_or_HEAD_recomputed', 'old_once_keys_replayed',
                 'window_rule_model_modes_targets_or_scoring_changed', 'git_publication_before_recovery_execution_claimed'):
        check('lineage:' + flag, lineage[flag] is False)
    check('seven_prior_failed_ordinals', [row['ordinal'] for row in lineage['prior_failed_attempts']] == list(range(7)))
    normals, receipts = {}, []
    for phase in ['window_%02d' % i for i in range(7)] + ['collect']:
        raw = {name: (ACTUAL / 'normals' / phase / ('NORMAL_' + name.upper() + '.json')).read_bytes()
               for name in ('request', 'start', 'status', 'logs')}
        request = decode(raw['request'])
        start, status, logs = (tool(raw[name]) for name in ('start', 'status', 'logs'))
        key = lineage['recovery_key_pattern'].format(phase=phase)
        job = status['job_id']
        check(phase + ':normal_job', start['job']['id'] == job == logs['job_id'])
        check(phase + ':normal_key', request['idempotency_key'] == key)
        check(phase + ':normal_exit0', status['state'] == 'succeeded' and status['exit_code'] == 0
              and start['launch']['ok'] is True)
        for field in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
            check(phase + ':' + field, status[field] is True)
        for field in ('automatic_retry', 'timed_out', 'cancelled'):
            check(phase + ':' + field, status[field] is False)
        for field in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
            check(phase + ':request_start:' + field, request[field] == start['job'][field])
        args = request['args']
        argument = lambda flag: args[args.index(flag) + 1]
        ordinal = int(phase[-2:]) if phase.startswith('window') else None
        output_root = lineage['recovery_root'] + '/first_' + phase
        check(phase + ':host', request['host'] == 'desktop')
        check(phase + ':entry', args[:3] == ['-I', '-B', lineage['recovery_root'] + '/source/run_prospective_windows.py'])
        check(phase + ':source', argument('--source-manifest') == NEW_SHA)
        check(phase + ':honest_source_publication', argument('--published-commit') == 'sha256:' + NEW_SHA)
        check(phase + ':output', argument('--output') == output_root)
        check(phase + ':phase', argument('--phase') == ('window' if ordinal is not None else 'collect'))
        if ordinal is not None:
            check(phase + ':ordinal', argument('--ordinal') == str(ordinal))
        streams = {}
        for name in ('stdout', 'stderr'):
            item = logs[name]
            data = bytes.fromhex(item['bytes_hex'])
            check(phase + ':whole_stream:' + name,
                  item['offset'] == 0 and item['next_offset'] == item['size'] == len(data)
                  and item['eof'] is True and item['text'].encode() == data
                  and status['log_bytes'][name] == {'seen': len(data), 'stored': len(data)}
                  and status['log_errors'][name] is None and status['log_synced'][name] is True
                  and status['log_truncated'][name] is False)
            streams[name] = pin(data)
        check(phase + ':stderr_empty', streams['stderr']['bytes'] == 0)
        receipt_path = ACTUAL / ('first_' + phase + '.RECEIPT.json')
        receipt_raw = receipt_path.read_bytes()
        receipt = decode(receipt_raw)
        archive = receipt['archive']
        check(phase + ':receipt_pass', receipt['passed'] is True and receipt['error'] is None)
        check(phase + ':receipt_source', receipt['source_manifest_sha256'] == NEW_SHA
              and receipt['source_commit'] == 'sha256:' + NEW_SHA)
        check(phase + ':receipt_binding', receipt['binding_sha256'] == argument('--binding-sha256'))
        check(phase + ':receipt_phase', receipt['phase'] == ('window' if ordinal is not None else 'collect')
              and receipt['ordinal'] == ordinal)
        check(phase + ':source_run_archive_success', archive['preservation_passed'] is True
              and archive['full_member_sha_and_eof_crc_checked'] is True and archive['errors'] == []
              and archive['verification']['all_member_SHA_CRC_EOF'] is True)
        check(phase + ':member_count', len(archive['members']) == archive['verification']['members'])
        check(phase + ':expanded_byte_count', sum(x['bytes'] for x in archive['members'].values())
              == archive['verification']['uncompressed_bytes'])
        normal_row = {'job_id': job, 'normal_key': key, 'root': output_root,
                      'originals': {name: pin(value) for name, value in raw.items()},
                      'request': request, 'streams': streams, 'normal_terminal_success': True}
        normals[phase] = normal_row
        receipts.append({'phase': phase, 'receipt': pin(receipt_raw), 'binding_sha256': receipt['binding_sha256'],
                         'result': archive['members']['RESULT.json'], 'source_after': archive['members']['SOURCE_AFTER.json'],
                         'recovery_admission': archive['members']['RECOVERY_ADMISSION.json'],
                         'recovery_lineage': archive['members']['RECOVERY_LINEAGE.original.json'],
                         'archive': archive['archive_record'], 'members': len(archive['members']),
                         'expanded_bytes': archive['verification']['uncompressed_bytes'],
                         'source_run_elapsed_seconds': receipt['elapsed_seconds'],
                         'whole_archive_read_in_this_review': False})
    report = {'schema': 'repo-audit.n7-existing-recovery.metadata-review.v1', 'passed_in_stated_scope': True,
              'source_manifest': pin(source_raw), 'original_source_manifest': pin(old_raw),
              'actual_source_members_full_bytes_read': len(files), 'actual_Python_AST_only': ast_files,
              'changed_original_members': changed, 'unchanged_original_members': same, 'new_members': added,
              'lineage': pin(lineage_raw), 'preparation_plan': pin(plan_raw),
              'normal_jobs': normals, 'receipts': receipts, 'checks': checks,
              'actual_archive_and_typed_graphs_not_replayed_or_reopened': True,
              'no_new_H_Git_CSV_media_codec_target_encoder_science': True,
              'semantic_review_and_downstream_fix_follow_in_separate_source_package': True}
    dif = put('ACTUAL_SOURCE_VS_AFC.patch', ''.join(diffs).encode())
    result = put('METADATA_REVIEW.json', report)
    print(json.dumps({'review': result, 'diff': dif, 'checks': len(checks), 'changed': changed,
                      'same': len(same), 'added': added, 'normal_jobs': len(normals)}, sort_keys=True))


if __name__ == '__main__':
    main()
