"""Read only the explicit public N7 metadata/source allowlist; never import candidates.

This audit preserves original public bytes and checks saved identity/normal chains.
It does not read NPZ, F32, media, targets, scientific journals, or remote archives.
"""
from pathlib import Path, PurePosixPath
from fractions import Fraction
import ast
import hashlib
import json
import os
import stat
import time
import traceback

OUT = Path(__file__).resolve().parent
EXT = Path('/workspace/scratch/93254713cb3c')
GR = EXT / 'runtime_audit/public_n7_GR_actual_v1'
IO = EXT / 'runtime_audit/public_n7_io_v3'
NEW = EXT / 'runtime_audit/new7_candidate_draft_v1'
SCORE = EXT / 'new7_score_helper'
DIRECT = EXT / 'hepta-private-ci/experiments/multimodal_output_portfolio/supervised_direct_once_20261227_9325'
checks = []
snapshots = []


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return identity(raw)


def write_json(name, value):
    return save(OUT / name, (json.dumps(value, ensure_ascii=False, indent=2,
                                       sort_keys=True) + '\n').encode())


def need(label, condition, detail=None):
    row = {'name': label, 'passed': bool(condition)}
    if detail is not None:
        row['detail'] = detail
    checks.append(row)
    if not condition:
        raise ValueError(label)


def snapshot(source, relative):
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= 2 << 20:
            raise ValueError('Public allowlisted small regular file required')
        chunks = []
        remaining = before.st_size
        while remaining:
            b = os.read(fd, min(remaining, 65536))
            if not b:
                raise ValueError('Premature metadata EOF')
            chunks.append(b)
            remaining -= len(b)
        if os.read(fd, 1):
            raise ValueError('Metadata grew during read')
        after = os.fstat(fd)
    finally:
        os.close(fd)
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if any(getattr(before, k) != getattr(after, k) for k in fields):
        raise ValueError('Public source changed during snapshot')
    raw = b''.join(chunks)
    pin = save(OUT / relative, raw)
    snapshots.append({'source_path': str(source), 'snapshot': relative,
                      **pin, 'stable_during_this_read': True})
    return raw


def unwrap(value):
    need('tool wrapper not error', value.get('isError') is False)
    need('single complete text tool result', len(value['content']) == 1
         and value['content'][0]['type'] == 'text')
    return json.loads(value['content'][0]['text'])


def main():
    manifest_raw = snapshot(GR / 'MANIFEST.json', 'original_gr/MANIFEST.json')
    mf = json.loads(manifest_raw)
    need('public GR manifest fixed identity', identity(manifest_raw) == {
        'bytes': 3592, 'sha256': '4e9a4ea5c6ea77e5b3b072ca0431b96e9d56863d1a8bd3e0e7c2555515d4a522'})
    need('public GR 22 members plus own manifest', len(mf['files']) == 22)
    need('public GR exact observed member names',
         {str(p.relative_to(GR)) for p in GR.rglob('*') if p.is_file()}
         == set(mf['files']) | {'MANIFEST.json'})
    originals = {}
    for rel, pin in sorted(mf['files'].items()):
        path = PurePosixPath(rel)
        need('safe metadata relative path ' + rel, not path.is_absolute() and '..' not in path.parts)
        raw = snapshot(GR / rel, 'original_gr/' + rel)
        need('exact original bytes ' + rel, identity(raw) == pin)
        originals[rel] = raw

    def obj(rel):
        return json.loads(originals[rel])

    ids = {'G': '1a2b8cc57d2-49c7-9bc', 'R': '1a2b8d2092f-49c7-a1f',
           'GR_qualification': '1a2b8d617b9-49c7-a54'}
    expected_lengths = {'G': 267, 'R': 264, 'GR_qualification': 538}
    normal = {}
    for phase, job_id in ids.items():
        request = obj('normal/' + phase + '.REQUEST.original.json')
        start = unwrap(obj('normal/' + phase + '.START.original.json'))
        status = unwrap(obj('normal/' + phase + '.STATUS.original.json'))
        logs = unwrap(obj('normal/' + phase + '.LOGS.original.json'))
        job = start['job']
        need(phase + ' same original job', job['id'] == status['job_id'] == logs['job_id'] == job_id)
        for k in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
            need(phase + ' request/start ' + k, request[k] == job[k])
        need(phase + ' environment key set', sorted(request['env']) == sorted(job['env_keys']))
        need(phase + ' first launch evidence', start['reused'] is False and start['launch']['ok'] is True
             and job['launch_state'] == 'launched' and job['launch_error'] is None)
        need(phase + ' terminal success', status['state'] == 'succeeded' and status['exit_code'] == 0
             and status['output_complete'] is True and status['output_durable'] is True
             and status['terminal_publication_confirmed'] is True)
        need(phase + ' no timeout cancellation retry', all(status[k] is False
             for k in ('automatic_retry', 'cancelled', 'timed_out')))
        streams = {}
        for stream in ('stdout', 'stderr'):
            item = logs[stream]
            raw = bytes.fromhex(item['bytes_hex'])
            need(phase + ' ' + stream + ' complete exact original stream', item['offset'] == 0
                 and item['eof'] is True and item['next_offset'] == item['size'] == len(raw)
                 and raw.decode('utf-8') == item['text']
                 and status['log_bytes'][stream]['seen'] == status['log_bytes'][stream]['stored'] == len(raw)
                 and status['log_synced'][stream] is True and status['log_errors'][stream] is None
                 and status['log_truncated'][stream] is False)
            need(phase + ' ' + stream + ' fixed recorded length',
                 len(raw) == (expected_lengths[phase] if stream == 'stdout' else 0))
            pin = save(OUT / 'decoded_streams' / (phase + '.' + stream + '.original'), raw)
            streams[stream] = pin
        stdout = json.loads(bytes.fromhex(logs['stdout']['bytes_hex']))
        normal[phase] = {'job_id': job_id, 'idempotency_key': request['idempotency_key'],
            'request_digest': job['request_digest'], 'request': request,
            'remote_job_dir': job['remote_job_dir'], 'created_unix_ms': job['created_unix_ms'],
            'terminal_unix_ms': status['at_unix_ms'], 'streams': streams, 'stdout_value': stdout,
            'normal_success_verified_from_originals': True}

    gr = obj('actual/G_R_FROZEN_BINDINGS_v1/RESULT.json')
    gbind = obj('actual/stage_controls_R_v1/GENERATION_BINDING.json')
    rbind = obj('actual/G_R_FROZEN_BINDINGS_v1/READBACK_BINDING.json')
    need('complete GR saved result pin in full stdout', normal['GR_qualification']['stdout_value']['result']
         == {'path': normal['GR_qualification']['request']['cwd'] + '/G_R_FROZEN_BINDINGS_v1/RESULT.json',
             **identity(originals['actual/G_R_FROZEN_BINDINGS_v1/RESULT.json'])})
    need('complete R binding pin in stdout and result', normal['GR_qualification']['stdout_value']['readback_binding']
         == gr['independent_readback_binding']
         == {'path': normal['R']['request']['cwd'] + '/G_R_FROZEN_BINDINGS_v1/READBACK_BINDING.json',
             **identity(originals['actual/G_R_FROZEN_BINDINGS_v1/READBACK_BINDING.json'])})
    need('complete G binding pin', {k: gr['generation_binding'][k] for k in ('bytes', 'sha256')}
         == identity(originals['actual/stage_controls_R_v1/GENERATION_BINDING.json']))
    req = normal['GR_qualification']['request']
    need('actual inline read-only source exact saved source', req['args'][:3] == ['-I', '-B', '-c']
         and req['args'][3].encode() == originals['source/COMPLETE_GR_ADMISSION.py'])
    ast.parse(originals['source/COMPLETE_GR_ADMISSION.py'])
    stdin = json.loads(req['stdin'])
    need('original R normal values inherited by qualification', all(
        stdin['R_normal'][n] == obj('normal/R.' + n.upper() + '.original.json')
        for n in ('request', 'start', 'status', 'logs')))
    need('fixed GR source and executor identities', gr['source_manifest_sha256']
         == 'd9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c'
         and gr['executor_manifest_sha256']
         == '0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed')
    need('old actual model freeze and seven-window plan', gr['model_freeze_identity']
         == 'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9'
         and gr['preparation_plan_identity']
         == 'fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8')
    need('actual G and read-only result counters', gr['passed'] is True
         and (gr['G_inputs_named'], gr['G_prediction_named'], gr['G_phases'], gr['R_payloads_read_in_full'])
         == (119, 616, 35, 112) and gr['new_scientific_calls_in_this_qualification'] == 0
         and gr['new_private_targets_read_or_transferred'] == 0)
    need('saved T barrier flags recorded not substituted for future admission',
         gr['T_barrier_active'] is True and gr['T_requires_new_joint_Direct_frozen_code_and_actual_G_R'] is True)
    repr_pins = []
    for phase, binding, rootname in [('G', gbind, 'first_generation_r3'), ('R', rbind, 'first_generation_readback_r3')]:
        need(phase + ' binding job', binding['job_id'] == ids[phase])
        receipt = obj('actual/' + rootname + '/OUTER_RECEIPT.json')
        process = obj('actual/' + rootname + '/science/PROCESS.json')
        need(phase + ' outer receipt and body passed', receipt['passed'] is True and receipt['error'] is None
             and receipt['finalization_errors'] == [] and receipt['automatic_followup'] is False
             and process['passed'] is True and process['stage_body_entered'] is True
             and process['error'] is None and process['finalization_errors'] == [])
        need(phase + ' outer exact byte pin', {k: binding['outer_receipt'][k] for k in ('bytes', 'sha256')}
             == identity(originals['actual/' + rootname + '/OUTER_RECEIPT.json']))
        for our_key, receipt_key in [('science_archive', 'science_archive'), ('control_archive', 'archive')]:
            item = receipt[receipt_key]
            pin = {k: binding[our_key][k] for k in ('bytes', 'sha256')}
            need(phase + ' ' + our_key + ' all saved receipt identities agree', pin
                 == item['archive_record'] == item['verification']['archive_record']
                 == normal[phase]['stdout_value'][our_key])
            need(phase + ' ' + our_key + ' saved full archive verifier passed',
                 item['preservation_passed'] is True and item['within_fixed_cap'] is True
                 and item['full_member_sha_and_eof_crc_checked'] is True
                 and item['verification']['full_member_sha_and_eof_crc_checked'] is True
                 and item['errors'] == [] and item['maximum_written_extent'] == pin['bytes'])
        # The on-host admission saves canonical JSON wrappers. Public original tool
        # wrappers use indentation. Check the declared canonical identity without
        # pretending that we fetched or copied those remote files as raw originals.
        for n in ('request', 'start', 'status', 'logs'):
            value = obj('normal/' + phase + '.' + n.upper() + '.original.json')
            canonical = (json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')) + '\n').encode()
            pin = binding['normal_originals'][n]
            same = identity(canonical) == {k: pin[k] for k in ('bytes', 'sha256')}
            need(phase + ' ' + n + ' remote canonical encoding matches pinned public value', same)
            repr_pins.append({'phase': phase, 'kind': n, 'remote_pin': pin,
                'public_original': identity(originals['normal/' + phase + '.' + n.upper() + '.original.json']),
                'canonical_encoding_matches': same, 'remote_raw_file_fetched_by_this_audit': False})
    need('G request equals fully admitted request', gr['generation_admission']['normal']['request'] == normal['G']['request'])
    need('R request equals fully admitted request', gr['readback_admission']['independent_readback_normal']['request'] == normal['R']['request'])
    need('same old G proof preserved in R', all(gr['generation_admission'][k] == gr['readback_admission'][k]
         for k in gr['generation_admission']))
    need('actual independent R reports full payload readback',
         gr['readback_admission']['independent_full_payload_readback_passed'] is True)
    public = gr['public_binding']
    expected_episodes = ['P17_01', 'P17_02', 'P17_03', 'P17_04', 'P37_101', 'P37_102', 'P37_103']
    need('seven unchanged public identities and two participant clusters',
         [r['episode_id'] for r in public['rows']] == expected_episodes
         and [r['participant_id'] for r in public['rows']] == ['P17'] * 4 + ['P37'] * 3
         and public['target_bodies_present_in_public_binding'] is False)
    for row in public['rows']:
        need(row['episode_id'] + ' four public/embedding descriptors only', len(row['observed']) == len(row['embeddings']) == 4
             and [x['mode'] for x in row['embeddings']] == list(range(4))
             and all(e['input_sha256'] == o['sha256'] and e['file']['bytes'] == 6144
                     for e, o in zip(row['embeddings'], row['observed'])))
    weights = [Fraction(x) for x in gr['actual_matrix']['participant_context_weights']]
    need('participant balanced saved weights', sum(weights[:4]) == sum(weights[4:]) == Fraction(1, 2))

    source_pins = []
    for rel in ['frozen_source/source/run_n7.py', 'frozen_source/source/n7_contract.py',
                'frozen_source/SOURCE_MANIFEST.json']:
        raw = snapshot(IO / rel, 'source_review/old_runtime_v3/' + rel)
        source_pins.append({'source': 'old_runtime_v3/' + rel, **identity(raw)})
        if rel.endswith('.py'):
            ast.parse(raw)
    new_names = ['new7_common.py', 'new7_generate.py', 'new7_readback.py', 'new7_artifacts.py', 'run_new7.py']
    for name in new_names:
        raw = snapshot(NEW / name, 'existing_new7_snapshot/draft/' + name)
        ast.parse(raw)
        source_pins.append({'source': 'new7_draft/' + name, **identity(raw)})
    draft_inventory = [{'name': f.name, 'bytes': f.stat().st_size} for f in sorted(NEW.iterdir()) if f.is_file()]
    score_mf_raw = snapshot(SCORE / 'SOURCE_MANIFEST.json', 'existing_new7_snapshot/score_helper/SOURCE_MANIFEST.json')
    score_mf = json.loads(score_mf_raw)
    for name, pin in score_mf['files'].items():
        raw = snapshot(SCORE / name, 'existing_new7_snapshot/score_helper/' + name)
        need('existing scorer exact frozen member ' + name, identity(raw) == pin)
        if name.endswith('.py'):
            ast.parse(raw)
        source_pins.append({'source': 'score_helper/' + name, **identity(raw)})
    install = json.loads(snapshot(SCORE / 'INSTALL.json', 'existing_new7_snapshot/score_helper/INSTALL.json'))
    need('scorer install metadata names same manifest', install['manifest'] == identity(score_mf_raw)
         and install['files'] == score_mf['files'] and install['source_only'] is True
         and install['new_science_calls'] == 0)

    direct_names = ['README_ZH.md', 'SOURCE_FREEZE.json', 'original/STATUS.json', 'original/RESULT.json',
                    'independent_readback/RESULT.json', 'LOCAL_READBACK.json', 'ROOT_PUBLICATION_READBACK.json']
    for name in direct_names:
        snapshot(DIRECT / name, 'direct_metadata_snapshot/' + name)

    write_json('NORMAL_REVIEW.json', normal)
    write_json('NORMAL_REPRESENTATION_BRIDGE.json', {'items': repr_pins,
        'remote_normal_originals_not_fetched': True,
        'public_originals_preserved_exactly': True})
    write_json('SOURCE_SNAPSHOT_SCOPE.json', {'sources': source_pins,
        'new7_draft_directory_inventory_at_observation': draft_inventory,
        'new7_draft_registration_manifest_normal_or_actual_observed': False,
        'score_helper_install_normal_not_present_in_this_allowlist': True,
        'no_claim_about_unobserved_remote_new7_jobs': True})
    write_json('SAVED_ACTUAL_SUMMARY.json', {'normal': {k: {n: v[n] for n in (
        'job_id', 'idempotency_key', 'request_digest', 'remote_job_dir', 'streams')} for k, v in normal.items()},
        'complete_GR_result': identity(originals['actual/G_R_FROZEN_BINDINGS_v1/RESULT.json']),
        'source_manifest_sha256': gr['source_manifest_sha256'],
        'executor_manifest_sha256': gr['executor_manifest_sha256'],
        'model_freeze_identity': gr['model_freeze_identity'],
        'preparation_plan_identity': gr['preparation_plan_identity'],
        'G_inputs_named': 119, 'G_prediction_named': 616, 'G_phases': 35,
        'G_bundles': 28, 'G_payloads': 112, 'R_full_readback_payloads': 112,
        'G_and_R_bindings': {'G': gbind, 'R': rbind},
        'matrix_has_future_S_counts_not_actual_S': True,
        'T_absent_observation_scope': 'Only the qualification job time and original profile T output path',
        'own_full_science_archive_or_journal_read': False,
        'upstream_full_archive_checks_inherited_from_saved_successful_admission': True})


if __name__ == '__main__':
    began = time.monotonic()
    failure = None
    try:
        main()
    except BaseException as exc:
        failure = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    write_json('SNAPSHOT_INDEX.json', {'files': snapshots, 'count': len(snapshots),
        'external_inputs_unchanged_by_this_audit': True})
    result = {'schema': 'repo-audit.n7.public-originals-readonly.v1',
        'passed': failure is None, 'checks': checks, 'checks_count': len(checks),
        'failure': failure, 'elapsed_seconds': time.monotonic() - began,
        'candidate_imports': 0, 'candidate_function_calls': 0, 'new_remote_or_Git_calls': 0,
        'new_scientific_calls': 0, 'target_payload_media_embedding_weight_reads': 0,
        'own_full_scientific_archives_read': 0}
    write_json('CHECKS.json', result)
    print(json.dumps({'passed': result['passed'], 'checks': len(checks), 'snapshots': len(snapshots),
                      'failure': failure, 'elapsed_seconds': result['elapsed_seconds']}))
    raise SystemExit(0 if failure is None else 1)
