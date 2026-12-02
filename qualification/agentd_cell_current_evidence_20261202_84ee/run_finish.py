"""Finish the Agentd change after its original full native package gate."""
from pathlib import Path
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import time

ROOT = Path('/home/qian-qi/agentd-cell-current-evidence-84ee')
Q = ROOT / 'qualification/agentd_cell_current_evidence_20261202_84ee'
BASE = '1ffbd1abfaf8eb66f49574e19a591393db9e435d'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('full_attempt')
    parser.add_argument('finish_attempt')
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(
        'native', '/home/qian-qi/agentd-cell-current-evidence-84ee-run.py')
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    gate_dir = Q / ('full-' + args.full_attempt)
    gate = json.loads((gate_dir / 'receipt.json').read_text())
    assert gate['exit_code'] == 0 and gate['source_hashes_unchanged']
    assert re.search(r'\d+ tests run: \d+ passed', (gate_dir / 'stderr.log').read_text())
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    assert head == gate['tested_head']
    before = native.source_hashes()
    assert before == json.loads((gate_dir / 'source_after.json').read_text())
    evidence = Q / ('finish-' + args.finish_attempt)
    evidence.mkdir(exist_ok=False)
    native.dump(evidence / 'source_before.json', before)
    native.dump(evidence / 'load_before.json', native.load())
    env = dict(os.environ, CARGO_TARGET_DIR=str(native.TARGET), CARGO_BUILD_JOBS='2',
               CARGO_INCREMENTAL='0', CARGO_PROFILE_DEV_DEBUG='0')
    env.update(json.loads((Q / 'preflight/v8_env.json').read_text()))
    commands = [
        ('fix', ['just', 'fix', '-p', 'codex-hepta-agentd', '--offline']),
        ('fmt', ['just', 'fmt', '--base', BASE]),
        ('diff-check', ['git', 'diff', '--check']),
    ]
    records = []
    for name, command in commands:
        started = time.monotonic()
        with (evidence / (name + '.stdout.log')).open('w') as out, \
             (evidence / (name + '.stderr.log')).open('w') as err:
            result = subprocess.run(command, cwd=ROOT / 'codex-rs', env=env,
                                    stdout=out, stderr=err)
        record = {'name': name, 'command': command, 'cwd': str(ROOT / 'codex-rs'),
                  'exit_code': result.returncode, 'seconds': time.monotonic() - started}
        records.append(record)
        native.dump(evidence / 'commands.json', records)
        print(json.dumps(record), flush=True)
        if result.returncode:
            raise RuntimeError(name + ' failed; subsequent commands did not run')
    after = native.source_hashes()
    native.dump(evidence / 'source_after.json', after)
    native.dump(evidence / 'load_after.json', native.load())
    diff = subprocess.check_output(['git', 'diff', '--', 'codex-rs', 'defs.bzl'], cwd=ROOT)
    (evidence / 'source_diff.patch.gz').write_bytes(gzip.compress(diff, mtime=0))
    report = {'tested_head': head, 'source_inputs': len(before),
              'source_hashes_unchanged_after_finish': before == after,
              'changed_inputs': [name for name in before if before[name] != after.get(name)],
              'raw_diff_bytes': len(diff), 'raw_diff_sha256': hashlib.sha256(diff).hexdigest(),
              'commands': records, 'tests_after_finish': False,
              'logs': {p.name: {'bytes': p.stat().st_size,
                               'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                       for p in evidence.glob('*.log')}}
    native.dump(evidence / 'receipt.json', report)
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
