"""Verify saved bytes and prepare a public metadata-only delivery. No remote read."""
from pathlib import Path
import difflib
import hashlib
import json

ROOT = Path(__file__).resolve().parent


def sha(body):
    return hashlib.sha256(body).hexdigest()


def read_json(name):
    return json.loads((ROOT / name).read_text())


def payload(name):
    obj = read_json(name)
    if obj.get('structuredContent') is not None:
        return obj['structuredContent']
    return json.loads(''.join(x['text'] for x in obj['content'] if x['type'] == 'text'))


def main():
    source = (ROOT / 'probe.py').read_bytes()
    protocol_bytes = (ROOT / 'PROTOCOL_FROZEN.json').read_bytes()
    protocol = json.loads(protocol_bytes)
    request = read_json('H_REQUEST.json')
    start, status, read = [payload(x) for x in ('H_START_RAW.json', 'H_STATUS_RAW.json', 'H_READ_RAW.json')]
    result, comparison = read_json('RESULT.json'), read_json('OBSERVED_COMPARISON.json')
    assert len(source) == protocol['source_bytes'] and sha(source) == protocol['source_sha256']
    assert request['args'] == ['-S', '-c', source.decode(), protocol_bytes.decode()]
    assert start['job']['args'] == request['args']
    job = '1a29dc1be19-d253-a4a5'
    assert start['job']['id'] == status['job_id'] == read['job_id'] == comparison['job_id'] == job
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
    assert not status['automatic_retry'] and not status['cancelled'] and not status['timed_out']
    for stream in ('stdout', 'stderr'):
        raw = (ROOT / (stream + '.raw')).read_bytes()
        observed = read[stream]
        assert observed['offset'] == 0 and observed['eof'] is True
        assert observed['size'] == observed['next_offset'] == len(raw)
        assert bytes.fromhex(observed['bytes_hex']) == raw == observed['text'].encode()
        assert status['log_bytes'][stream] == {'seen': len(raw), 'stored': len(raw)}
        assert status['log_synced'][stream] and not status['log_truncated'][stream]
    stdout = (ROOT / 'stdout.raw').read_bytes()
    lines = stdout.splitlines(keepends=True)
    assert len(lines) == 3 and len(stdout) == 6631 and (ROOT / 'stderr.raw').stat().st_size == 0
    first, middle, terminal = map(json.loads, lines)
    assert middle == result and first['source_sha256'] == sha(source)
    assert terminal['kind'] == 'TERMINAL' and terminal['complete'] is True
    assert terminal['stdout_bytes_before_terminal'] == len(lines[0]) + len(lines[1])
    assert result['complete'] and not result['failures']
    assert result['read_bytes'] == terminal['read_bytes'] == sum(x['identity']['bytes'] for x in result['files']) == 240830
    assert all(x['descriptor_stable'] for x in result['files'])
    assert all(result[k] == 0 for k in ('Torch_imports', 'model_calls', 'production_writes',
        'training_or_service_actions', 'broker_or_network_actions', 'systemctl_or_proc_reads', 'base_content_bytes'))
    previous = ROOT.parent / protocol['prior_observation']['path']
    old_bytes = previous.read_bytes()
    assert len(old_bytes) == protocol['prior_observation']['bytes'] and sha(old_bytes) == protocol['prior_observation']['sha256']
    old = json.loads(old_bytes)
    assert result['base_stat_only'] == old['base_stat_only']
    assert comparison['base_stat_equal_to_0920'] is True and comparison['base_new_content_hash'] is False
    old_source = (previous.parent / 'probe.py').read_bytes()
    expected_new = old_source.replace(b"EVENT = 'wsp0b80-pocket4-currentness-metadata-v1'", b"EVENT = 'wsp0b80-pocket4-currentness-final-observation-v1'")
    assert expected_new == source and old_source != source
    expected_diff = ''.join(difflib.unified_diff(old_source.decode().splitlines(keepends=True), source.decode().splitlines(keepends=True), fromfile='approved_previous', tofile='new_timed_observation'))
    assert expected_diff == (ROOT / 'SOURCE_EVENT_ONLY.diff').read_text()
    by_role, old_roles = [{x['role']: x for x in r['files']} for r in (result, old)]
    for role in ('candidate', 'base_manifest', 'adapter'):
        assert by_role[role]['sha256'] == old_roles[role]['sha256']
        assert by_role[role]['identity']['bytes'] == old_roles[role]['identity']['bytes']
    checks = {'schema': 'wsp.pocket4.final-currentness.saved-byte-check.v1', 'job_id': job,
        'source_bytes': len(source), 'source_sha256': sha(source), 'protocol_bytes': len(protocol_bytes),
        'protocol_sha256': sha(protocol_bytes), 'request_and_launch_exact_source_protocol': True,
        'source_change_is_event_name_only': True, 'original_stdout_full_readback': True,
        'stdout_bytes': 6631, 'stderr_bytes': 0, 'RESULT_matches_original_stdout_JSON': True,
        'base_stat_matches_previous': True, 'base_new_body_read_or_hash': False,
        'three_checkpoint_files_complete_hash_match_previous': True,
        'original_durable_success_verified': True, 'new_remote_probe': False,
        'new_model_or_training_or_production_write': False}
    (ROOT / 'SAVED_BYTE_CHECK.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2) + '\n')
    public = ROOT / 'publication'
    public.mkdir(exist_ok=False)
    names = ['prepare_publication.py', 'probe.py', 'SOURCE_EVENT_ONLY.diff', 'PROTOCOL_FROZEN.json', 'RESULT.json',
             'OBSERVED_COMPARISON.json', 'H_REQUEST.json', 'H_START_RAW.json', 'H_STATUS_RAW.json',
             'H_READ_RAW.json', 'stdout.raw', 'stderr.raw', 'SAVED_BYTE_CHECK.json', 'README.zh.md']
    entries = []
    for name in names:
        body = (ROOT / name).read_bytes()
        body.decode('utf-8')
        (public / name).write_bytes(body)
        entries.append({'relative': name, 'bytes': len(body), 'sha256': sha(body),
            'blob_sha': hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest(),
            'source_doc_lines': len(body.splitlines()) if name.endswith(('.py', '.md', '.diff')) else 0})
    assert sum(x['source_doc_lines'] for x in entries) < 500
    plan = {'repository': 'TrillionniumFoundation/hepta-private-ci',
        'prefix': 'research/wsp_pocket4_final_currentness_20261222_0b80', 'files': entries,
        'private_samples_tensor_payloads_or_unprojected_status_published': False,
        'new_scientific_execution': False, 'source_doc_lines': sum(x['source_doc_lines'] for x in entries)}
    (ROOT / 'PUBLICATION_PLAN.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'files': len(entries), 'bytes': sum(x['bytes'] for x in entries),
        'source_doc_lines': plan['source_doc_lines'], 'saved_byte_check': checks}, ensure_ascii=False))


if __name__ == '__main__':
    main()
