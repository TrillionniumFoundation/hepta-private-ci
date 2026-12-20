"""Verify retained original logs and terminal records; does not rerun Rust."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
records = json.loads((ROOT / 'ROOT_FEATURE_AND_SERIAL_ORIGINALS.json').read_text())
checks = 0


def check(value):
    global checks
    assert value
    checks += 1


def unwrap(value):
    if value.get('structuredContent'):
        return value['structuredContent']
    return json.loads('\n'.join(x['text'] for x in value['content'] if x['type'] == 'text'))


def receive(prefix, status_suffix, reads, expected_job, expected_summary):
    start = unwrap(records[prefix + '_start'])
    status = unwrap(records[prefix + status_suffix])
    check(start['job']['id'] == expected_job == status['job_id'])
    check(status['state'] == 'succeeded' and status['exit_code'] == 0)
    check(status['output_complete'] and status['output_durable'])
    check(status['terminal_publication_confirmed'])
    check(not status['timed_out'] and not status['cancelled'])
    streams = {'stdout': bytearray(), 'stderr': bytearray()}
    for suffix in reads:
        response = unwrap(records[prefix + suffix])
        check(response['job_id'] == expected_job)
        for stream, contents in streams.items():
            part = response[stream]
            check(part['offset'] == len(contents))
            raw = bytes.fromhex(part['bytes_hex'])
            check(raw.decode('utf-8') == part['text'])
            check(part['next_offset'] == len(contents) + len(raw))
            contents.extend(raw)
    names = []
    for stream, contents in streams.items():
        check(len(contents) == status['log_bytes'][stream]['seen'] == status['log_bytes'][stream]['stored'])
        check(status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None)
        name = 'ROOT_' + ('FEATURE' if prefix.endswith('feature') else 'SERIAL') + '_' + stream.upper() + '.txt'
        (ROOT / name).write_bytes(contents)
        names.append({'path': name, 'bytes': len(contents), 'sha256': hashlib.sha256(contents).hexdigest()})
    text = streams['stderr'].decode('utf-8')
    check(expected_summary in text)
    return {'job_id': expected_job, 'request_digest': start['job']['request_digest'],
            'request': records[prefix + '_request'], 'terminal': status, 'logs': names,
            'summary_line': next(line.strip() for line in text.splitlines() if expected_summary in line)}


feature = receive('desktop_supervisor_feature', '_status3', ['_read1', '_read2', '_read3'],
                  '1a294ad5794-d253-568', '10 tests run: 10 passed')
serial = receive('desktop_supervisor_serial', '_status1', ['_read1', '_read2'],
                 '1a294b35566-d253-5be', '2 tests run: 2 passed')
ftext = (ROOT / 'ROOT_FEATURE_STDERR.txt').read_text()
stext = (ROOT / 'ROOT_SERIAL_STDERR.txt').read_text()
check('2 flaky' in ftext)
check(ftext.count('TRY 1 TMT') == 2 and ftext.count('(test timed out)') == 2)
check('TRY 2 PASS' in ftext)
check(' TMT ' not in stext and '(test timed out)' not in stext and 'TRY 2' not in stext)
result = {'schema': 'hepta.root.supervisor-feature-and-serial-reception.v1',
          'source_commit': 'c7261cbc7e4893b69c0e20702ec184dfbe09f89b',
          'normal': True, 'checks': checks, 'feature': feature, 'serial_recheck': serial,
          'feature_flaky_tests': [
              'prepared_write_errors_preserve_recovery_without_starting_lifecycle',
              'queued_write_errors_preserve_recovery_and_live_evidence'],
          'original_60_second_test_watchdog_retained': True,
          'serial_recheck_changed_only_test_threads': True,
          'parallel_latency_variability_resolved': False,
          'CI_pass_or_merge_claimed': False, 'new_project_execution': False}
(ROOT / 'ROOT_FEATURE_NORMAL.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'normal': True, 'checks': checks, 'feature': feature['summary_line'], 'serial': serial['summary_line']}))
