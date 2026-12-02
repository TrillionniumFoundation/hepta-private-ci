"""Verify saved native evidence; never re-execute the model or test suite."""

import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    qualification = Path(__file__).resolve().parent
    repo = qualification.parents[1]
    evidence = qualification / 'native'
    raw = gzip.decompress((evidence / 'inventory_base.json.gz').read_bytes())
    base = json.loads(raw)
    snapshots = {}
    for digest, delta in json.loads((evidence / 'inventory_deltas.json').read_text()).items():
        rows = {row['path']: row for row in base['files']}
        for path in delta['removed_paths']:
            del rows[path]
        rows.update({row['path']: row for row in delta['overrides']})
        restored = dict(base, files=[rows[path] for path in sorted(rows)])
        encoded = json.dumps(restored, sort_keys=True, separators=(',', ':')).encode() + b'\n'
        assert sha(encoded) == digest
        assert len(rows) == delta['materialized_files']
        snapshots[digest] = restored
    receipts = []
    for index in range(2):
        directory = evidence / f'gate_{index}'
        receipt = json.loads((directory / 'receipt.json').read_text())
        receipts.append(receipt)
        for phase in receipt['phases']:
            for stream in ('stdout', 'stderr'):
                log = directory / f"{phase['name']}.{stream}.log"
                assert sha(log.read_bytes()) == phase[stream + '_sha256']
        for value in receipt.values():
            if isinstance(value, dict) and 'inventory_sha256' in value:
                assert value['inventory_sha256'] in snapshots
    assert not receipts[0]['complete'] and receipts[1]['complete']
    assert receipts[0]['phases'][-1]['exit_code'] == 101
    for label in ('after_test', 'after_fix', 'after_fmt'):
        assert receipts[1][label] == receipts[1]['before_test']
    for pin in json.loads((evidence / 'source_verification.json').read_text()):
        data = subprocess.check_output(['git', '-C', str(repo), 'show', pin['commit'] + ':' + pin['path']])
        assert sha(data) == pin['sha256']
        receipt = receipts[pin['gate']]
        rows = snapshots[receipt['before_test']['inventory_sha256']]['files']
        actual = next(row for row in rows if row['path'] == pin['path'])
        assert actual['sha256'] == pin['sha256']
    log = (evidence / 'gate_1/test.stderr.log').read_text()
    result = re.search(r'Summary \[\s*([\d.]+)s\] (\d+) tests run: (\d+) passed, (\d+) skipped', log)
    assert result and result.group(2, 3, 4) == ('329', '329', '0')
    transport = json.loads((evidence / 'transport.json').read_text())
    for name, state, exit_code in (('gate_0', 'failed', 1), ('gate_1', 'succeeded', 0)):
        terminal = transport[name]['terminal']
        assert terminal['state'] == state and terminal['exit_code'] == exit_code
        assert terminal['output_complete'] and terminal['output_durable']
        assert terminal['terminal_publication_confirmed']
    print(json.dumps({'verified': True, 'reconstructed_full_inventories': len(snapshots),
                      'materialized_source_files': len(base['files']),
                      'sparse_omissions': len(base['sparse_omitted']),
                      'native_passed': 329, 'native_skipped': 0,
                      'new_native_execution': False}, indent=2))


if __name__ == '__main__':
    main()
