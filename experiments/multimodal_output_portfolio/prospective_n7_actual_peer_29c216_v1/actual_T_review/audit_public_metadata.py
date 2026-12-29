"""Read-only audit of already published operator/T metadata; never opens targets.

This file imports only the Python standard library. It does not execute any
producer, admission, score, codec, native, target reader, or remote command.
"""
from pathlib import Path
import hashlib
import json
import os
import stat

HERE = Path(__file__).resolve().parent
PUBLIC = Path('/workspace/scratch/93254713cb3c/runtime_audit/public_target_release_actual_v2')
PREVIOUS = Path('/workspace/scratch/29c21622cfa1/repo_audit_new7_ts_controls_followup_v1')
ROOT_NORMAL = Path('/workspace/scratch/29c21622cfa1/root_new7_score_normal_v1')
checks = []


def need(value, label):
    checks.append({'label': label, 'passed': bool(value)})
    if not value:
        raise ValueError(label)


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def raw(path, cap=4 << 20):
    path = Path(path)
    if path.is_symlink():
        raise ValueError('No symlink input: ' + str(path))
    with path.open('rb') as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError('Bounded ordinary public file: ' + str(path))
        value = f.read(cap + 1)
        after = os.fstat(f.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if len(value) != before.st_size or any(getattr(before, k) != getattr(after, k) for k in fields):
        raise ValueError('Stable full public read: ' + str(path))
    return value


def parse(data):
    def unique(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError('Duplicate JSON key')
            d[k] = v
        return d
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))


def unwrap(value):
    if isinstance(value, dict) and 'content' in value:
        need(value.get('isError') is False, 'Public original tool response succeeded')
        content = value['content']
        need(len(content) == 1 and content[0]['type'] == 'text', 'One complete tool text')
        return parse(content[0]['text'])
    return value


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    need(raw(path) == data, 'Own original full readback: ' + str(path.relative_to(HERE)))


def save(name, value):
    data = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()
    write(HERE / name, data)


def original(rel):
    return parse(raw(HERE / 'public_originals' / rel))


def normal(label, folder, names, private_request=False):
    paths = {k: folder / v for k, v in names.items()}
    vals = {k: unwrap(parse(raw(v))) for k, v in paths.items() if k != 'request'}
    start, status, logs = (vals[k] for k in ('start', 'status', 'logs'))
    job = start['job']
    need(job['id'] == status['job_id'] == logs['job_id'], label + ': one actual job')
    need(start['launch']['ok'] is True and start['reused'] is False, label + ': original once launch')
    need(status['state'] == 'succeeded' and status['exit_code'] == 0, label + ': successful terminal')
    for key in ('automatic_retry', 'timed_out', 'cancelled'):
        need(status[key] is False, label + ': ' + key + ' false')
    for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        need(status[key] is True, label + ': ' + key)
    streams = {}
    for channel in ('stdout', 'stderr'):
        stream = logs[channel]
        data = bytes.fromhex(stream['bytes_hex'])
        need(stream['offset'] == 0 and stream['eof'] is True and
             stream['next_offset'] == stream['size'] == len(data), label + ': complete ' + channel)
        need(stream['text'].encode() == data, label + ': exact hex/text ' + channel)
        need(status['log_bytes'][channel] == {'seen': len(data), 'stored': len(data)} and
             status['log_synced'][channel] is True and status['log_truncated'][channel] is False and
             status['log_errors'][channel] is None, label + ': status/stream ' + channel)
        streams[channel] = pin(data)
    need(streams['stderr']['bytes'] == 0, label + ': no stderr')
    if not private_request:
        req = parse(raw(paths['request']))
        need(req['idempotency_key'] == job['idempotency_key'], label + ': request stable key')
        need(req['args'] == job['args'] and req['executable'] == job['executable'] and
             req['cwd'] == job['cwd'] and req['host'] == job['host'], label + ': exact invocation')
    else:
        req = parse(raw(paths['request']))
        need('private' in json.dumps(req).lower(), label + ': private request represented only by its public pin')
    out = {'label': label, 'job_id': job['id'], 'idempotency_key': job['idempotency_key'],
           'created_unix_ms': job['created_unix_ms'], 'terminal_observed_at_unix_ms': status['at_unix_ms'],
           'terminal_observation_is_not_exact_completion_time': True,
           'state': status['state'], 'exit_code': status['exit_code'], 'streams': streams,
           'request_was_private_pin_only': private_request,
           'originals': {k: {'local': str(v), **pin(raw(v))} for k, v in paths.items()},
           'stdout_value': parse(bytes.fromhex(logs['stdout']['bytes_hex']))}
    return out


def main():
    metadata = raw(PUBLIC / 'MANIFEST.json')
    manifest = parse(metadata)
    need(manifest['private_target_bodies_in_bundle'] is False and
         manifest['private_requests_indexed_not_reproduced'] == 2 and
         manifest['scientific_jobs_replayed_for_packaging'] == 0,
         'Public original package declares two omitted private requests and no target bodies')
    expected = set(manifest['files']) | {'MANIFEST.json'}
    actual = {str(p.relative_to(PUBLIC)) for p in PUBLIC.rglob('*') if p.is_file()}
    need(actual == expected, 'Exact complete public package membership at this snapshot')
    read_list = []
    for rel, expected_pin in sorted(manifest['files'].items()):
        need(not Path(rel).is_absolute() and '..' not in Path(rel).parts, 'Contained public path: ' + rel)
        need(not any(p in ('private', 'targets') for p in Path(rel).parts) and
             not rel.endswith(('.raw', '.npz', '.f32', '.zip')), 'Metadata/source file only: ' + rel)
        data = raw(PUBLIC / rel)
        need(pin(data) == expected_pin, 'Published full public bytes: ' + rel)
        write(HERE / 'public_originals' / rel, data)
        read_list.append({'local_source': str(PUBLIC / rel), 'saved': 'public_originals/' + rel, **pin(data)})
    write(HERE / 'public_originals' / 'MANIFEST.json', metadata)
    source = original('source/SOURCE_MANIFEST.json')
    plan = original('source/RELEASE_PLAN.json')
    review = original('reviews/T_CONTROLS_REVIEW.json')
    source_identity = pin(raw(HERE / 'public_originals/source/SOURCE_MANIFEST.json'))
    for name, desc in source['files'].items():
        need(pin(raw(HERE / 'public_originals/source' / name)) == desc, 'Formal full operator source: ' + name)
    need(set(source['files']) == set(plan['reviewed_four_source_files']) | {'RELEASE_PLAN.json'},
         'Formal five source members include the actual plan')
    for row in review['files']:
        name = Path(row['path']).name
        need(source['files'][name] == plan['reviewed_four_source_files'][name] ==
             {k: row[k] for k in ('bytes', 'sha256')}, 'Four reviewed bytes remain exact: ' + name)
    need(plan['operator_source_review'] == {'path': '/home/qian-qi/work/ndu-n7-target-controls-independent-review-93254713-20261227-v3/REVIEW.json',
            'bytes': 2005, 'sha256': '9bf279657c62d51a0317195cf6b13edb8e628ce91de5638dbb87e515564340dc'},
         'Existing actual operator review makes proposed new install unnecessary')
    need(pin(raw(HERE / 'public_originals/reviews/T_CONTROLS_REVIEW.json')) ==
         {k: plan['operator_source_review'][k] for k in ('bytes', 'sha256')}, 'Actual review pin equals public original')
    install = original('OPERATOR/SOURCE_INSTALL_RESULT.json')
    need(install['passed'] is True and source_identity ==
         {k: install['source_manifest'][k] for k in ('bytes', 'sha256')}, 'Actual source install binds this manifest')
    need(pin(raw(HERE / 'public_originals/source/RELEASE_PLAN.json')) ==
         {k: install['formal_frozen_plan'][k] for k in ('bytes', 'sha256')}, 'Actual source install binds this full plan')
    freeze_input = parse(original('FREEZE_NORMAL/REQUEST.original.json')['stdin'])
    for key in ('new_G_R_complete', 'scoring_source', 'scoring_source_review', 'scoring_source_qualification',
                'operator_source_review', 'source_collect_metadata'):
        need(freeze_input[key] == plan[key], 'Actual FREEZE_INPUT exact field: ' + key)
    gate = original('OPERATOR/first_gate_v1/RESULT.json')
    assembly = original('OPERATOR/first_assembly_v1/RESULT.json')
    need(gate['passed'] is True and gate['private_target_reads'] == 0 and gate['new_model_encoder_codec_native_score_calls'] == 0,
         'Gate returned success without target or scientific calls')
    need(gate['operator_source_manifest_sha256'] == assembly['operator_source_manifest_sha256'] == source_identity['sha256'],
         'Gate and assembly bind the one formal source')
    need(gate['release_plan_identity'] == assembly['release_plan_identity'], 'Gate and assembly use the same plan identity')
    need(assembly['passed'] is True and assembly['source_calls'] == assembly['whole_return_files'] == 35 and
         assembly['descriptors'] == 7 and assembly['payloads'] == 28 and
         assembly['target_decode_score_encoder_model_calls'] == 0,
         'Saved assembly public count and zero numerical scope')
    need({k: assembly['gate_result'][k] for k in ('bytes', 'sha256')} == pin(raw(HERE / 'public_originals/OPERATOR/first_gate_v1/RESULT.json')),
         'Assembly result pins this exact gate result')
    expected_requests = []
    for i, row in enumerate(plan['rows']):
        expected_requests.append({'episode_id': row['episode_id'], 'id': i+1, 'index': i, 'mode': -1,
            'request': {'host': 'desktop', 'path': row['original_window_root']+'/private/TARGET_RETURN.json', 'offset': 0, 'limit': 65536}})
    for i, row in enumerate(plan['rows']):
        for mode in range(4):
            expected_requests.append({'episode_id': row['episode_id'], 'id': 8+4*i+mode, 'index': i, 'mode': mode,
                'request': {'host': 'desktop', 'path': row['original_window_root']+'/private/targets/'+str(mode)+'.raw', 'offset': 0, 'limit': 65536}})
    need(gate['requests'] == expected_requests, 'Exact planned seven descriptor and 28 payload request metadata/order')
    need(plan['global_never_exposed_claim'] is False and gate['historical_exposure_not_erased'] is True,
         'No global never-exposed claim')
    normals = []
    for stage in ('FREEZE', 'QUALIFICATION', 'GATE', 'ASSEMBLY', 'T_PREPARATION', 'POST_T_ADMISSION'):
        private = stage in ('ASSEMBLY', 'T_PREPARATION')
        names = {k.lower(): k + '.original.json' for k in ('START', 'STATUS', 'LOGS')}
        names['request'] = 'REQUEST_PRIVATE_PIN.json' if private else 'REQUEST.original.json'
        normals.append(normal(stage, HERE / 'public_originals' / (stage+'_NORMAL'), names, private))
    t = normal('T', HERE / 'public_originals/ORIGINAL_N7/stage_controls_S_v1/T_NORMAL',
               {k: 'NORMAL_'+k.upper()+'.json' for k in ('request', 'start', 'status', 'logs')})
    normals.append(t)
    by_label = {x['label']: x for x in normals}
    order = ('FREEZE', 'QUALIFICATION', 'GATE', 'ASSEMBLY', 'T_PREPARATION', 'T', 'POST_T_ADMISSION')
    for first, second in zip(order, order[1:]):
        need(by_label[first]['terminal_observed_at_unix_ms'] < by_label[second]['created_unix_ms'],
             'Observed terminal before next creation: '+first+' -> '+second)
    previous_raw = raw(PREVIOUS / 'ACTUAL_CHRONOLOGY.json')
    write(HERE / 'previous_pre_T_chronology.original.json', previous_raw)
    previous = parse(previous_raw)
    need(max(x['terminal_status_observed_at_unix_ms'] for x in previous['normals']) <
         by_label['FREEZE']['created_unix_ms'], 'Prior G/R and scoring source qualifications precede formal operator freeze')
    binding = original('ORIGINAL_N7/stage_controls_S_v1/TARGET_RELEASE_BINDING.json')
    need(binding['job_id'] == t['job_id'], 'Actual T binding job identity')
    for role, desc in binding['normal_originals'].items():
        need(pin(raw(HERE/'public_originals/ORIGINAL_N7/stage_controls_S_v1/T_NORMAL'/('NORMAL_'+role.upper()+'.json'))) ==
             {k: desc[k] for k in ('bytes', 'sha256')}, 'T binding original '+role+' raw bytes')
    outer = original('ORIGINAL_N7/first_target_install_r3/OUTER_RECEIPT.json')
    science = original('ORIGINAL_N7/first_target_install_r3/control/science.RECEIPT.json')
    process = original('ORIGINAL_N7/first_target_install_r3/science/PROCESS.json')
    for label, obj in (('outer', outer), ('science', science), ('process', process)):
        need(obj['passed'] is True and obj['error'] is None and obj['finalization_errors'] == [], 'T '+label+' successful original')
    for name, record in (('science_archive', outer['science_archive']), ('control_archive', outer['archive'])):
        expected_pin = {k: binding[name][k] for k in ('bytes', 'sha256')}
        need(record['archive_record'] == expected_pin == t['stdout_value'][name], 'T '+name+' pins agree')
        need(record['preservation_passed'] is True and record['errors'] == [] and
             record['full_member_sha_and_eof_crc_checked'] is True and
             record['verification']['archive_record'] == expected_pin and
             record['verification']['full_member_sha_and_eof_crc_checked'] is True,
             'T source-run '+name+' full verifier returned success (not independent byte re-read)')
    need(science['archive']['archive_record'] == outer['science_archive']['archive_record'], 'Two science archive receipts agree')
    score_snapshot = {}
    for label in ('OLD', 'NEW'):
        for kind in ('STATUS', 'LOGS'):
            p = ROOT_NORMAL / (label+'_'+kind+'.original.json')
            data = raw(p)
            write(HERE / 'score_normal_snapshot' / p.name, data)
            value = unwrap(parse(data))
            score_snapshot[label+'_'+kind] = {'original': {'path': str(p), **pin(data)}, 'value': value}
    need(score_snapshot['OLD_STATUS']['value']['state'] == 'succeeded' and
         score_snapshot['OLD_STATUS']['value']['exit_code'] == 0, 'Root old S terminal snapshot success')
    need(score_snapshot['NEW_STATUS']['value']['state'] == 'running', 'Root new S snapshot is running, not relabeled complete')
    save('OPERATOR_REVIEW_REUSE.json', {'status': 'DO_NOT_INSTALL_OR_REFREEZE_ALREADY_ACTUAL',
         'local_original': {'path': str(PUBLIC/'reviews/T_CONTROLS_REVIEW.json'), **pin(raw(PUBLIC/'reviews/T_CONTROLS_REVIEW.json'))},
         'FREEZE_INPUT.operator_source_review': plan['operator_source_review'],
         'cancelled_proposed_new_copy': '/home/qian-qi/work/ndu-direct-text-boundary-readonly-29c21622-v1/NEW7_OPERATOR_SOURCE_REVIEW.original.json',
         'reason': 'The exact original is already installed and bound by the completed formal freeze, gate and T.'})
    save('NORMAL_CHRONOLOGY.json', {'normals': normals, 'previous_snapshot': pin(previous_raw),
         'exact_private_source_acquisition_timestamps_independently_read': False,
         'public_causal_scope': 'Gate implementation and saved assembly bind gate-before-acquisition; this auditor did not open the private 35 returns/history.'})
    save('PUBLIC_FILE_READ_LIST.json', {'files': read_list, 'manifest': pin(metadata)})
    save('REVIEW.json', {'schema': 'repo_audit.new7.public-operator-T-actual-review.v1',
         'status': 'PUBLIC_OPERATOR_AND_T_CHAIN_CHECKED_S_ACTUAL_RESULTS_PENDING',
         'passed_in_declared_public_metadata_scope': True, 'operator_source_manifest': source_identity,
         'release_plan': pin(raw(HERE/'public_originals/source/RELEASE_PLAN.json')),
         'release_plan_identity': assembly['release_plan_identity'], 'actual_T_binding': pin(raw(HERE/'public_originals/ORIGINAL_N7/stage_controls_S_v1/TARGET_RELEASE_BINDING.json')),
         'read_scope': 'Complete public metadata and operator source; no private targets, descriptors, packet, request stdin, archive, codec or model.',
         'private_request_bodies_read': 0, 'private_target_bodies_read': 0,
         'scientific_or_remote_calls': 0, 'source_imports': 0, 'archives_independently_read': 0,
         'source_run_archive_verification_is_not_this_auditors_independent_archive_readback': True,
         'source_packaging_failure_v1_preserved': original('PACKAGING_HISTORY.json'),
         'S_snapshot': {'old_job': score_snapshot['OLD_STATUS']['value']['job_id'],
                        'old_state': score_snapshot['OLD_STATUS']['value']['state'],
                        'new_job': score_snapshot['NEW_STATUS']['value']['job_id'],
                        'new_state': score_snapshot['NEW_STATUS']['value']['state']},
         'assembly_public_wrappers_not_claimed_byte_identical_to_separately_pinned_T_private_control_copies': True,
         'checks': checks.copy(), 'check_count': len(checks),
         'remaining': ['Read actual public old/new S result and readback when delivered; new S is currently running in root snapshot.',
                       'Independently assess fixed masks, actual same-row fees, seven exact participant-balanced weights, complete branches and source/run bindings.',
                       'No global never-exposed or population generalization inference.']})
    print(json.dumps({'passed': True, 'public_files': len(read_list), 'normal_jobs': len(normals),
                      'checks': len(checks), 'output': str(HERE)}, sort_keys=True))


if __name__ == '__main__':
    main()
