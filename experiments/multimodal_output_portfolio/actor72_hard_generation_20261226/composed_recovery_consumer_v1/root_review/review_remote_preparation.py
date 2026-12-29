"""Check direct remote preparation evidence against every frozen local file."""
from pathlib import Path
import hashlib
import json

B = Path(__file__).resolve().parent
C = B.parent / 'ndu_actor72_composed_recovery_consumer_v1'


def read_tool(name):
    value = json.loads((B / name).read_text())
    assert value.get('isError') is not True
    return value.get('structuredContent') or json.loads(''.join(x['text'] for x in value['content'] if x['type'] == 'text'))


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    status = read_tool('PREPARATION_STATUS.original.json')
    logs = read_tool('PREPARATION_LOGS.original.json')
    archive = read_tool('PREPARATION_ARCHIVE_INFO.original.json')
    batch = read_tool('PREPARATION_DIRECT_READBACK.original.json')
    rows = {x['path']: x for x in batch['files']}
    report_row = next(v for k, v in rows.items() if k.endswith('/STATIC_REPORT.json'))
    handoff_row = next(v for k, v in rows.items() if k.endswith('/STATIC_HANDOFF.json'))
    report_raw, handoff_raw = report_row['text'].encode(), handoff_row['text'].encode()
    assert report_raw == (C / 'REMOTE_STATIC_REPORT.json').read_bytes()
    assert handoff_raw == (C / 'REMOTE_STATIC_HANDOFF.json').read_bytes()
    report, handoff = json.loads(report_raw), json.loads(handoff_raw)
    assert report['normal_job_id'] == status['job_id'] == logs['job_id'] == '1a2b5788244-d253-38c66'
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
    for name, length in [('stdout', 1353), ('stderr', 0)]:
        row = logs[name]; raw = bytes.fromhex(row['bytes_hex'])
        assert len(raw) == row['size'] == row['next_offset'] == length
        assert row['offset'] == 0 and row['eof'] is True
        assert status['log_bytes'][name] == {'seen': length, 'stored': length}
        assert status['log_synced'][name] and not status['log_truncated'][name]
        assert status['log_errors'][name] is None
    assert json.loads(bytes.fromhex(logs['stdout']['bytes_hex'])) == handoff
    assert report['status'] == handoff['status'] == 'PASSED'
    assert report['candidate_imports'] == report['new_scientific_calls'] == report['target_reads'] == 0
    assert len(report['python_AST_compile_only']) == 56
    assert report['source_members'] == report['source_after']
    assert len(report['source_members']) == 75
    for path, expected in report['source_members'].items():
        assert pin((C / path).read_bytes()) == expected, path
    assert pin(report_raw) == {k: handoff['report'][k] for k in ('bytes', 'sha256')}
    assert pin((C / 'SOURCE_PACKET.json').read_bytes()) == handoff['packet']
    assert archive['sha256'] == handoff['archive']['sha256']
    assert archive['size'] == handoff['archive']['bytes'] == 1454092
    for part, filename in [('source', 'SOURCE_MANIFEST.json'), ('execution', 'EXECUTOR_MANIFEST.json')]:
        row = next(v for k, v in rows.items() if k.endswith('/' + part + '/' + filename))
        assert row['text'].encode() == (C / part / filename).read_bytes()
    result = {'schema': 'ndu.actor72.composed-preparation-root-review.v1', 'passed': True,
              'normal_job': status['job_id'], 'complete_stdout_stderr': [1353, 0],
              'exact_source_files_before_after_and_local': 75, 'AST_only': 56,
              'source_packet': handoff['packet'], 'archive': handoff['archive'],
              'static_report': pin(report_raw), 'candidate_imports': 0,
              'actual_C_generation_target_native_calls': 0}
    out = B / 'ROOT_REMOTE_PREPARATION_REVIEW.json'
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': True, 'files': 75, 'AST_only': 56, 'path': str(out)}))


if __name__ == '__main__':
    main()
