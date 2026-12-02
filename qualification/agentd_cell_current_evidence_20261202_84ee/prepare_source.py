"""Materialize the committed source scope and verify exact Git blob bytes."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time

ROOT = Path('/home/qian-qi/agentd-cell-current-evidence-84ee')
Q = ROOT / 'qualification/agentd_cell_current_evidence_20261202_84ee/preflight'
HEAD = '61830c749b1b30481cb592d7b541b583ff8364ce'
SCOPES = ['codex-rs', 'docs', 'scripts', '.github', 'bazel',
          'patches', 'third_party', 'tools']


def main():
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    assert actual == HEAD
    command = ['git', 'sparse-checkout', 'add', *SCOPES]
    started = time.monotonic()
    with (Q / 'complete-source.stdout.log').open('w') as out, \
         (Q / 'complete-source.stderr.log').open('w') as err:
        result = subprocess.run(command, cwd=ROOT, stdout=out, stderr=err)
    receipt = {'source_head': HEAD, 'command': command, 'exit_code': result.returncode,
               'seconds': time.monotonic() - started,
               'root_files': True, 'directory_scopes': SCOPES,
               'preceding_setup_failure': 'focused-1: missing committed docs/modules/MODULES.json; 0 behavioral tests started'}
    (Q / 'complete-source.json').write_text(json.dumps(receipt, indent=2) + '\n')
    assert result.returncode == 0
    entries = subprocess.check_output(['git', 'ls-tree', '-r', '-z', HEAD], cwd=ROOT).split(b'\0')
    verified = {}
    failures = []
    for entry in filter(None, entries):
        info, raw_name = entry.split(b'\t', 1)
        mode, kind, expected = info.decode().split()
        name = os.fsdecode(raw_name)
        if '/' in name and name.split('/', 1)[0] not in SCOPES:
            continue
        path = ROOT / name
        try:
            assert kind == 'blob', 'non-blob input'
            assert path.is_symlink() == (mode == '120000'), 'unexpected file kind'
            data = os.fsencode(os.readlink(path)) if path.is_symlink() else path.read_bytes()
            actual_blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            assert actual_blob == expected, 'Git blob mismatch'
            verified[name] = {'git_mode': mode, 'git_blob': actual_blob, 'bytes': len(data),
                              'sha256': hashlib.sha256(data).hexdigest()}
        except (OSError, AssertionError) as error:
            failures.append({'path': name, 'error': str(error)})
    (Q / 'complete-source-inputs.json').write_text(json.dumps(verified, indent=2) + '\n')
    receipt.update(verified_inputs=len(verified), verified_bytes=sum(v['bytes'] for v in verified.values()),
                   verification_failures=failures,
                   manifest_sha256=hashlib.sha256((Q / 'complete-source-inputs.json').read_bytes()).hexdigest())
    (Q / 'complete-source.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt), flush=True)
    assert not failures


if __name__ == '__main__':
    main()
