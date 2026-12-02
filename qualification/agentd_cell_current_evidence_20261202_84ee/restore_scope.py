"""Remove only unrelated automatic Clippy edits; preserve every original record."""
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import subprocess
import time

ROOT = Path('/home/qian-qi/agentd-cell-current-evidence-84ee')
Q = ROOT / 'qualification/agentd_cell_current_evidence_20261202_84ee/finish-1'
TESTED = '84f3e4eba54ebab638a38d994242aa46b95adbf6'
PATHS = ['codex-rs/hepta-agentd/src/cell_split_owner_tests.rs',
         'codex-rs/hepta-agentd/src/cognitive_context.rs']


def main():
    with (Q / 'scope-restoration-started.json').open('x') as stream:
        json.dump({'tested_head': TESTED, 'restore_only': PATHS, 'started_unix': time.time()}, stream)
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == TESTED
    finish = json.loads((Q / 'receipt.json').read_text())
    assert not finish['tests_after_finish'] and all(c['exit_code'] == 0 for c in finish['commands'])
    after_fix = json.loads((Q / 'source_after.json').read_text())
    tested = json.loads((Q.parent / 'full-1/source_after.json').read_text())
    for name in PATHS:
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == after_fix[name]
        original = subprocess.check_output(['git', 'show', TESTED + ':' + name], cwd=ROOT)
        assert hashlib.sha256(original).hexdigest() == tested[name]
    records = []
    for name, command in [
        ('restore', ['git', 'restore', '--source', TESTED, '--worktree', '--', *PATHS]),
        ('scope-fmt', ['just', 'fmt', '--base', '1ffbd1abfaf8eb66f49574e19a591393db9e435d']),
        ('scope-diff-check', ['git', 'diff', '--check']),
    ]:
        started = time.monotonic()
        result = subprocess.run(command, cwd=ROOT / 'codex-rs' if name == 'scope-fmt' else ROOT,
                                capture_output=True)
        (Q / (name + '.stdout.log')).write_bytes(result.stdout)
        (Q / (name + '.stderr.log')).write_bytes(result.stderr)
        records.append({'command': command, 'exit_code': result.returncode,
                        'seconds': time.monotonic() - started})
        assert result.returncode == 0, records[-1]
    spec = importlib.util.spec_from_file_location('native', '/home/qian-qi/agentd-cell-current-evidence-84ee-run.py')
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    after = native.source_hashes()
    assert all(after[name] == tested[name] for name in PATHS)
    changed = [name for name in tested if tested[name] != after[name]]
    assert set(changed) == set(finish['changed_inputs']) - set(PATHS)
    native.dump(Q / 'source_after_scope_restoration.json', after)
    diff = subprocess.check_output(['git', 'diff', '--', 'codex-rs', 'defs.bzl'], cwd=ROOT)
    (Q / 'scope_final_diff.patch.gz').write_bytes(gzip.compress(diff, mtime=0))
    receipt = {'tested_head': TESTED, 'original_finish_receipt_preserved': True,
               'restored_exact_tested_files': PATHS, 'final_changed_inputs': changed,
               'final_diff_sha256': hashlib.sha256(diff).hexdigest(),
               'final_diff_bytes': len(diff), 'commands': records, 'tests_after_finish': False}
    native.dump(Q / 'scope-restoration.json', receipt)
    print(json.dumps(receipt), flush=True)


if __name__ == '__main__':
    main()
