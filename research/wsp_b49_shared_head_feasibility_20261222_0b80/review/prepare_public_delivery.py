"""Only saved public source/summary byte identities; no target imports or payload reads."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'public_delivery'


def identity(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def unwrap(x):
    s = x.get('structuredContent')
    return s if isinstance(s, dict) else json.loads(x['content'][0]['text'])


def read_h(directory):
    raw = json.loads((directory / 'H_ORIGINAL_TERMINAL.json').read_bytes())
    assert isinstance(raw, list) and len(raw) == 2
    status, read = map(unwrap, raw)
    assert status['exit_code'] == 0 and status['state'] == 'succeeded'
    assert status['output_complete'] and status['output_durable']
    assert status['terminal_publication_confirmed']
    assert status['cancelled'] is False and status['timed_out'] is False
    assert read['job_id'] == status['job_id']
    channels = {}
    for name in ('stdout', 'stderr'):
        ch = read[name]
        data = bytes.fromhex(ch['bytes_hex'])
        assert ch['offset'] == 0 and ch['eof'] is True
        assert len(data) == ch['size'] == ch['next_offset']
        assert status['log_bytes'][name]['seen'] == len(data)
        assert status['log_bytes'][name]['stored'] == len(data)
        assert status['log_synced'][name] is True
        assert status['log_truncated'][name] is False
        assert status['log_errors'][name] is None
        shown = ch['text']
        plain = data.decode('utf-8')
        assert shown == plain or json.loads('"' + shown + '"') == plain
        channels[name] = data
    terminal = json.loads(channels['stdout'])
    result_path = directory / 'downloaded_output' / 'RESULT.json'
    assert identity(result_path) == {k: terminal['result'][k] for k in ('bytes', 'sha256')}
    return status, terminal, channels


def main():
    OUT.mkdir(exist_ok=True)
    index = json.loads((ROOT / 'source_review_v1' / 'REVIEW_INDEX.json').read_bytes())
    protocols = {mode: json.loads((ROOT / f'{mode.upper()}_PROTOCOL_FROZEN.json').read_bytes()) for mode in ('synthetic', 'real')}
    assert protocols['synthetic']['source_files'] == protocols['real']['source_files'] == index['sources']
    checks = []
    for name, pin in index['sources'].items():
        actual = identity(ROOT / 'source_review_v1' / name)
        assert actual == pin, name
        checks.append({'path': 'source_review_v1/' + name, **actual, 'matches_protocol': True})
    summaries = {}
    jobs = {}
    for mode in ('synthetic', 'real'):
        directory = ROOT / f'{mode}_execution_v1'
        status, terminal, channels = read_h(directory)
        result_file = directory / 'downloaded_output' / 'RESULT.json'
        result = json.loads(result_file.read_bytes())
        assert result['complete'] is True
        pp = identity(ROOT / f'{mode.upper()}_PROTOCOL_FROZEN.json')
        assert result['protocol_sha256'] == pp['sha256']
        jobs[mode] = {'job_id': status['job_id'], 'exit_code': status['exit_code'],
                      'durable_complete': True, 'result': identity(result_file),
                      'protocol': pp, 'terminal': terminal}
        for name, data in channels.items():
            dest = OUT / 'receipts' / mode / (name + '.log')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        summaries[mode] = result
    real = summaries['real']
    phase_checks = {}
    for phase in ('prepare', 'solve', 'actual'):
        path = ROOT / 'real_execution_v1' / 'downloaded_output' / phase / 'RESULT.json'
        data = json.loads(path.read_bytes())
        assert data['analysis'] == real['phases'][phase]
        assert data['complete'] is True
        assert data['protocol_sha256'] == real['protocol_sha256']
        phase_checks[phase] = {**identity(path), 'parent_embedded_analysis_equal': True}
    p, s, a = (real['phases'][x] for x in ('prepare', 'solve', 'actual'))
    assert real['worlds'] == p['worlds'] == a['worlds'] == 177
    assert real['support_states'] == p['support_rows'] == a['support_rows'] == 1236
    assert p['zero_rows'] == 0 and p['row_count'] == 1977
    assert s['solver_calls'] == 1 and s['exact_inner_row_failures'] == 10
    assert s['exact_radius_pass'] and s['protected147_exact']
    assert a['candidate_sha256'] == s['files']['candidate']['sha256']
    assert a['parent_head_calls'] == a['candidate_head_calls'] == 1236
    assert a['parent_all_Q_bytes_match'] and a['fixed_Q0_to_Q3_mismatches'] == 0
    assert a['teacher_action_mismatches'] == 1 and a['changed_supported_actions_vs_parent'] == 25
    assert a['accepted'] is False and a['teacher_PMF_reused'] is False
    assert real['actual_F64_family_excluded'] is False and real['ideal_family_excluded'] is False
    qual = summaries['synthetic']['analysis']
    assert qual['passed'] is True and qual['actual_payload_reads'] == 0
    record = {'schema': 'hepta.shared49.saved-summary-and-source-byte-check.v1',
              'mode': 'saved source and aggregate metadata only',
              'new_models': 0, 'new_solvers': 0, 'new_BFS_DP_PMF': 0,
              'actual_parameter_or_state_payloads_opened': 0,
              'sources': checks, 'jobs': jobs, 'phase_checks': phase_checks,
              'original_rejection_retained': True, 'scientific_result_recomputed': False,
              'qualification_counts_copied': qual['counts']}
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    (OUT / 'SAVED_RESULT_AND_IDENTITY_READBACK.json').write_bytes(raw)
    print(json.dumps({'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'source_count': len(checks), 'jobs': {k: v['job_id'] for k, v in jobs.items()},
                      'retained_acceptance': a['accepted'], 'metadata_only': True}))


if __name__ == '__main__':
    main()
