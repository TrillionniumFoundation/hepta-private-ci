"""Run repository finishing commands once the full Cell export package gate passed."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time

ROOT = Path('/home/qian-qi/cell-current-export-84ee')
Q = ROOT / 'qualification/cell_owner_current_export_20261202_84ee'
E = Q / 'finish'
BASE = 'b934ffe19ac3b58b17f65055a6530ccb2f0ff0e7'


def main():
    gate = json.loads((Q / 'native-full-1/receipt.json').read_text())
    assert gate['exit_code'] == 0 and gate['source_hashes_unchanged']
    assert '287 tests run: 287 passed, 0 skipped' in (Q / 'native-full-1/test.stderr.log').read_text()
    names = json.loads((Q / 'native-full-1/source_after.json').read_text())
    before = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in names}
    assert before == names
    E.mkdir(exist_ok=False)
    (E / 'source_before.json').write_text(json.dumps(before, indent=2) + '\n')
    env = dict(os.environ, CARGO_TARGET_DIR='/home/qian-qi/cell-current-export-84ee-target')
    records = []
    for name, command in [('fix', ['just', 'fix', '-p', 'codex-hepta-neuron', '--offline']),
                          ('fmt', ['just', 'fmt', '--base', BASE]),
                          ('diff-check', ['git', 'diff', '--check'])]:
        start = time.monotonic()
        with (E / (name + '.stdout.log')).open('w') as out, (E / (name + '.stderr.log')).open('w') as err:
            result = subprocess.run(command, cwd=ROOT / 'codex-rs', env=env, stdout=out, stderr=err)
        record = {'name': name, 'command': command, 'cwd': str(ROOT / 'codex-rs'),
                  'exit_code': result.returncode, 'seconds': time.monotonic() - start}
        records.append(record)
        (E / 'commands.json').write_text(json.dumps(records, indent=2) + '\n')
        print(json.dumps(record), flush=True)
        if result.returncode:
            raise RuntimeError(name + ' failed; no later command was run')
    after = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in names}
    (E / 'source_after.json').write_text(json.dumps(after, indent=2) + '\n')
    (E / 'source_diff.patch').write_bytes(subprocess.check_output(['git', 'diff', '--', 'codex-rs'], cwd=ROOT))
    report = {'tested_head': gate['tested_head'], 'recorded_inputs': len(before),
              'source_hashes_unchanged_after_finish': before == after,
              'changed_inputs': [p for p in names if before[p] != after[p]],
              'commands': records, 'tests_after_finish': False,
              'logs': {p.name: {'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                       for p in E.glob('*.log')}}
    (E / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
