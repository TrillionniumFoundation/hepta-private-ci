"""Once-only combined-head regression in this task's exclusively owned checkout."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import resource
import subprocess
import time
import traceback
import xml.etree.ElementTree as ET

ROOT = Path('/home/qq/hepta-native-generator-3aaa-20261227')
REPO = ROOT / 'repo-v2'
JUST = '/home/qq/hepta-head-bank-3aaa-20261226/bin/just'
BASE = '42a5717d4c79f04160998724c8efb3b3eb366475'
EXISTING = {'codex-rs/hepta-agentd/src/lib.rs',
            'codex-rs/hepta-agentd/src/plasticity_runtime.rs',
            'codex-rs/hepta-agentd/src/plasticity_runtime_lifetime_tests.rs'}
ENV = dict(os.environ, PATH='/home/qq/.cargo/bin:/usr/bin:/bin',
           RUSTUP_TOOLCHAIN='1.96.0', RUSTUP_AUTO_INSTALL='0',
           CARGO_NET_OFFLINE='true', CARGO_BUILD_JOBS='2',
           CARGO_TARGET_DIR=str(ROOT / 'target'), TMPDIR=str(ROOT / 'tmp'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--head', required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{40}', args.head), 'Expected full immutable commit')
    evidence = ROOT / 'evidence/combined-v1'
    evidence.mkdir(mode=0o700)
    started = time.monotonic_ns()
    report = {'schema': 'hepta.native-generator.combined-build.v1',
              'requested_head': args.head, 'passed': False, 'commands': [],
              'service_invoked': False, 'automatic_retries': 0}

    def save():
        report['elapsed_ns'] = str(time.monotonic_ns() - started)
        (evidence / 'RESULT.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')

    def command(name, argv, required=True, timeout=1200):
        row = {'name': name, 'argv': argv, 'cwd': str(REPO / 'codex-rs')}
        begin = time.monotonic_ns()
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        print(json.dumps({'stage': name, 'state': 'started'}), flush=True)
        with (evidence / (name + '.stdout')).open('xb') as out, (evidence / (name + '.stderr')).open('xb') as err:
            try:
                done = subprocess.run(argv, cwd=REPO / 'codex-rs', env=ENV,
                                      stdout=out, stderr=err, timeout=timeout)
                row['exit_code'] = done.returncode
            except BaseException:
                row['exception'] = traceback.format_exc()
                raise
            finally:
                after = resource.getrusage(resource.RUSAGE_CHILDREN)
                row.update(wall_ns=str(time.monotonic_ns() - begin),
                           child_user_seconds=after.ru_utime - usage.ru_utime,
                           child_system_seconds=after.ru_stime - usage.ru_stime,
                           aggregate_child_maxrss_kib=after.ru_maxrss)
                out.flush(); err.flush()
                for stream in ['stdout', 'stderr']:
                    raw = (evidence / (name + '.' + stream)).read_bytes()
                    row[stream + '_sha256'] = sha(raw)
                    row[stream + '_bytes'] = len(raw)
                report['commands'].append(row)
                save()
        if required:
            require(done.returncode == 0, name + ' exited nonzero')
        return (evidence / (name + '.stdout')).read_bytes(), done.returncode

    def git(name, *argv, **kwargs):
        return command(name, ['git', '-C', str(REPO), *argv], **kwargs)

    try:
        rows = json.loads((ROOT / 'evidence/build-v4/FORMATTED_SOURCE.json').read_text())
        owned = {r['path'] for r in rows}
        require(len(owned) == 10 and EXISTING <= owned, 'Fixed ten-file scope')
        for row in rows:
            require(sha((REPO / row['path']).read_bytes()) == row['sha256'], 'Prior final source differs: ' + row['path'])
        head, _ = git('prior-head', 'rev-parse', 'HEAD')
        require(head.decode().strip() == BASE, 'Unexpected existing checkout')
        status, _ = git('prior-status', 'status', '--porcelain=v1', '-z', '--untracked-files=all')
        records = [x.decode() for x in status.split(b'\0') if x]
        require({x[3:] for x in records} == owned, 'Unexpected dirty paths')
        require(all(x[:3] == (' M ' if x[3:] in EXISTING else '?? ') for x in records),
                'Unexpected dirty status')
        git('fetch-merged-head', 'fetch', '--depth', '1', '--filter=blob:none', 'origin', args.head)
        for index, row in enumerate(rows):
            data, _ = git('merged-source-' + str(index), 'show', args.head + ':' + row['path'])
            require(sha(data) == row['sha256'], 'Merged source differs: ' + row['path'])
        # Only previously archived and byte-checked files owned by this task are removed.
        git('restore-three-base-files', 'restore', '--source=HEAD', '--', *sorted(EXISTING))
        for path in sorted(owned - EXISTING):
            (REPO / path).unlink()
        git('checkout-merged-head', 'checkout', '--detach', args.head)
        head, _ = git('actual-head', 'rev-parse', 'HEAD')
        require(head.decode().strip() == args.head, 'Checkout identity')
        tree, _ = git('actual-codex-tree', 'rev-parse', 'HEAD:codex-rs')
        report['actual_codex_tree'] = tree.decode().strip()
        status, _ = git('clean-before', 'status', '--porcelain=v1', '--untracked-files=all')
        require(status == b'', 'Merged checkout must be clean')
        report['source_pins'] = rows
        report['cargo_lock_sha256'] = sha((REPO / 'codex-rs/Cargo.lock').read_bytes())
        _, code = command('tests', [JUST, 'test', '-p', 'codex-hepta-agentd', '--lib',
                                   '--test-threads', '2', '--retries', '0'], required=False)
        raw = (REPO / 'codex-rs/target/nextest/local/junit.xml').read_bytes()
        (evidence / 'TESTS.xml').write_bytes(raw)
        cases = ET.fromstring(raw).findall('.//testcase')
        report['test_cases'] = len(cases)
        report['junit_sha256'] = sha(raw)
        report['failed_cases'] = [c.attrib for c in cases
                                  if c.find('failure') is not None or c.find('error') is not None]
        status, _ = git('clean-after', 'status', '--porcelain=v1', '--untracked-files=all')
        require(status == b'', 'Tests modified tracked or untracked source')
        for row in rows:
            require(sha((REPO / row['path']).read_bytes()) == row['sha256'], 'Post-test source identity')
        require(code == 0 and len(cases) >= 279 and not report['failed_cases'], 'Combined regression failed')
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
    finally:
        save()
        print(json.dumps({'passed': report['passed'], 'evidence': str(evidence),
                          'test_cases': report.get('test_cases'), 'error': report.get('error')}), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
