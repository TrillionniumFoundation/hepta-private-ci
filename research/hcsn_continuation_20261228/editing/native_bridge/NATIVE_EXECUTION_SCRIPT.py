"""One prescribed ROG native qualification; retains failures and process costs."""

import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback


ROOT = Path('/home/qian-qi/hcsn_native_event_bridge_20261228_898e2b25')
SOURCE = ROOT / 'source'
EVIDENCE = ROOT / 'evidence'
OUTPUT = ROOT / 'native_qualification'
CRATE = SOURCE / 'tools/hcsn/editing_continuation_20261228/native_bridge/rust'
EXPECTED_CASES = '3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71'
EXPECTED_BINARY = 'a933961ee6d5b7ee0d1b48b3400afea11604371735f499f8a354053e47e1994f'
BINARY = ROOT / 'target/debug/qualify-event-bridge'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_snapshot():
    capsule = json.loads((EVIDENCE / 'CAPSULE_SOURCE.json').read_text())
    frozen = json.loads((EVIDENCE / 'FROZEN_SOURCES.json').read_text())
    expected = capsule['original_source_sha256'].copy()
    expected['codex-rs/Cargo.toml'] = capsule['generated_workspace_sha256']
    for name, pin in frozen['source_sha256'].items():
        if '/rust/' in name:
            expected[name] = pin
    actual = {name: sha(SOURCE / name) for name in expected}
    assert actual == expected, 'original or native source identity changed'
    for name in ['PROTOCOL.json', 'produce.py']:
        key = 'tools/hcsn/editing_continuation_20261228/native_bridge/' + name
        assert sha(EVIDENCE / name) == frozen['source_sha256'][key]
    transfer = json.loads((ROOT / 'FIXTURE_TRANSFER.json').read_text())
    for name, item in transfer['files'].items():
        path = EVIDENCE / name
        assert path.stat().st_size == item['bytes'] and sha(path) == item['sha256']
    assert sha(EVIDENCE / 'fixtures/CASES.json') == EXPECTED_CASES
    assert sha(BINARY) == EXPECTED_BINARY
    return actual


def main():
    OUTPUT.mkdir(exist_ok=False)
    start = time.perf_counter()
    cpu_start = time.process_time()
    report = {
        'schema': 'hepta.hcsn.native-event-execution.v1',
        'status': 'running',
        'native_qualification_attempts': 0,
        'new_body_executions': 0,
        'cases_sha256': EXPECTED_CASES,
        'binary_sha256': EXPECTED_BINARY,
        'binary_bytes': BINARY.stat().st_size,
        'cost_scope': 'process wall and child CPU/RSS include just, cargo startup and native qualification; no repeated timing; not a speed comparison',
    }
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        report['source_before'] = source_snapshot()
        env = os.environ.copy()
        env['PATH'] = '/home/qian-qi/.cargo/bin:/usr/bin:/bin'
        env['CARGO_TARGET_DIR'] = str(ROOT / 'target')
        args = ['/home/qian-qi/.cargo/bin/just', 'test', str(EVIDENCE / 'fixtures'), EXPECTED_CASES]
        report['argv'] = args
        report['cwd'] = str(CRATE)
        report['native_qualification_attempts'] = 1
        command_start = time.perf_counter()
        with (OUTPUT / 'stdout.json').open('xb') as out, (OUTPUT / 'stderr.txt').open('xb') as err:
            result = subprocess.run(args, cwd=CRATE, env=env, stdout=out, stderr=err, check=False)
        report['command_wall_seconds'] = time.perf_counter() - command_start
        report['returncode'] = result.returncode
        report['stdout_sha256'] = sha(OUTPUT / 'stdout.json')
        report['stderr_sha256'] = sha(OUTPUT / 'stderr.txt')
        native = json.loads((OUTPUT / 'stdout.json').read_bytes())
        report['native_check_count'] = len(native.get('checks', []))
        report['native_rows_recorded'] = len(native.get('rows', []))
        report['native_report_passed'] = native.get('passed') is True
        report['source_after'] = source_snapshot()
        report['source_unchanged'] = report['source_before'] == report['source_after']
        assert result.returncode == 0 and report['native_report_passed']
        report['status'] = 'passed'
    except BaseException:
        report['status'] = 'failed'
        report['error'] = traceback.format_exc()
        report['unreported_partial_native_work_may_exist'] = report['native_qualification_attempts'] > 0
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        report['child_user_cpu_seconds'] = after.ru_utime - before.ru_utime
        report['child_system_cpu_seconds'] = after.ru_stime - before.ru_stime
        report['child_peak_rss_kib'] = after.ru_maxrss
        report['wrapper_cpu_seconds'] = time.process_time() - cpu_start
        report['wall_seconds_including_identity_checks'] = time.perf_counter() - start
        report['wrapper_peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        (OUTPUT / 'EXECUTION.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps({key: report.get(key) for key in ['status', 'native_check_count', 'native_rows_recorded', 'command_wall_seconds', 'error']}))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
