"""Run only repository-required finishing commands after the full native gate."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time

ROOT = Path('/home/qian-qi/neuron-runtime-cell-84ee')
Q = ROOT / 'qualification/neuron_runtime_cell_abi_integration_20261202'
E = Q / 'finish'
RUNTIME = '4beb35851a31254f42672a6323c1db1200d33d82'
SOURCE = '8e7b11e85bde177a9194f7c1ec477aa0a2d60ea0'


def write(name, value):
    (E / name).write_text(json.dumps(value, indent=2) + '\n')


def hashes():
    paths = json.loads((Q / 'native-full-retry/source_after.json').read_text())
    return {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in paths}


def main():
    receipt = json.loads((Q / 'native-full-retry/test_receipt.json').read_text())
    assert receipt['exit_code'] == 0 and receipt['source_hashes_unchanged']
    assert '282 tests run: 282 passed, 0 skipped' in (Q / 'native-full-retry/test.stderr.log').read_text()
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == SOURCE
    E.mkdir(exist_ok=False)
    before = hashes()
    assert before == json.loads((Q / 'native-full-retry/source_after.json').read_text())
    write('source_before.json', before)
    env = dict(os.environ, CARGO_TARGET_DIR='/home/qian-qi/neuron-runtime-cell-84ee-target')
    records = []
    for name, command in [('fix', ['just', 'fix', '-p', 'codex-hepta-neuron', '--offline']),
                          ('fmt', ['just', 'fmt', '--base', RUNTIME]),
                          ('diff-check', ['git', 'diff', '--check'])]:
        start = time.monotonic()
        with (E / (name + '.stdout.log')).open('w') as out, (E / (name + '.stderr.log')).open('w') as err:
            result = subprocess.run(command, cwd=ROOT / 'codex-rs', env=env, stdout=out, stderr=err)
        entry = {'name': name, 'command': command, 'cwd': str(ROOT / 'codex-rs'),
                 'seconds': time.monotonic() - start, 'exit_code': result.returncode}
        records.append(entry)
        write('commands.json', records)
        print(json.dumps(entry), flush=True)
        if result.returncode:
            raise RuntimeError(name + ' failed; evidence preserved')
    after = hashes()
    write('source_after.json', after)
    changed = [p for p in before if before[p] != after[p]]
    (E / 'rust_diff.patch').write_bytes(subprocess.check_output(['git', 'diff', '--', 'codex-rs'], cwd=ROOT))
    result = {'tested_source': SOURCE, 'source_files': len(before), 'source_hashes_unchanged': before == after,
              'changed_inputs': changed, 'commands': records, 'tests_after_finish': False,
              'logs': {p.name: {'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                       for p in E.glob('*.log')}}
    write('receipt.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
