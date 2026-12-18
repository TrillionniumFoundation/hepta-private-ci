"""Verify saved research evidence in a disposable copy; never refit or resample.

Run from any directory with Python 3.12+. The replay does not call a provider,
change a deployed model, or overwrite the original evidence.
"""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / 'MANIFEST.json').read_text())
    for item in manifest['files']:
        data = (root / item['path']).read_bytes()
        if sha(data) != item['sha256'] or len(data) != item['bytes']:
            raise ValueError('Artifact mismatch: ' + item['path'])
    compressed = json.loads((root / 'COMPRESSED_EVIDENCE.json').read_text())
    raw_names = {item['raw_path'] for item in compressed}
    with tempfile.TemporaryDirectory(prefix='hepta-evidence-replay-') as temp:
        work = Path(temp) / 'study'

        def ignored(directory, names):
            return [name for name in names if name == '__pycache__'
                    or str((Path(directory)/name).relative_to(root)) in raw_names]

        shutil.copytree(root, work, ignore=ignored)
        for item in compressed:
            packed = (work / item['path']).read_bytes()
            data = gzip.decompress(packed)
            if sha(packed) != item['sha256'] or sha(data) != item['raw_sha256'] or len(data) != item['raw_bytes']:
                raise ValueError('Compressed evidence mismatch: ' + item['path'])
            (work / item['raw_path']).write_bytes(data)
        commands = [
            ['reviews/verify_typed_rollouts.py', str(work / 'typed_port_study')],
            ['reviews/verify_weight_program.py', str(work / 'weight_editing/typed_contract_followon/metadata_corrected_v2'),
             '--source-root', str(work / 'typed_port_study'),
             '--guard', str(work / 'weight_editing/q24_protected_guard.py')],
            ['weight_editing/run_guard_checks.py'],
            ['weight_editing/q24_protection_probe.py'],
            ['weight_editing/teacher_pool_exact_probe.py'],
            ['circuits/composition_probe.py'],
            ['pouw/terminal_cost_counterexample.py'],
            ['native/verify_recorded_native.py'],
        ]
        for command in commands:
            completed = subprocess.run([sys.executable, *command], cwd=work,
                                       text=True, capture_output=True, check=False)
            if completed.returncode:
                raise RuntimeError(command[0] + '\n' + completed.stdout + completed.stderr)
        print(json.dumps({'passed': True, 'verified_files': len(manifest['files']),
                          'replay_entries': [cmd[0] for cmd in commands],
                          'new_evaluation_seeds': 0, 'new_teacher_calls': 0,
                          'production_adoption': False,
                          'scope': 'Relocation check and independent replay of saved bounded studies.'}, indent=2))


if __name__ == '__main__':
    main()
