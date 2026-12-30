#!/usr/bin/env python3
"""Verify the retained workspace, install one frozen slice, and run its real tests."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')
OUT = ROOT / 'continuation-rust'
SOURCE = ROOT / 'source'
PAYLOAD_SHA256 = '3dc7c5268b5042b8d48d2e373e8edabc4106298f3afa31b601e1f52ac6993cc7'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def main():
    raw = (OUT / 'neuron_source_payload_v1.json').read_bytes()
    assert sha(raw) == PAYLOAD_SHA256
    data = json.loads(raw)
    assert not (OUT / 'NEURON_RESULT_V1.json').exists(), 'completed run must not be repeated'
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=SOURCE, text=True).strip() == data['workspace_base']
    observed = {}
    for name, expected in data['baseline_sha256'].items():
        actual = sha((SOURCE / name).read_bytes())
        assert actual == expected, f'baseline changed: {name}'
        observed[name] = actual
    changed = set(subprocess.check_output(['git', 'diff', '--name-only'], cwd=SOURCE, text=True).splitlines())
    untracked = set(subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard'], cwd=SOURCE, text=True).splitlines())
    assert changed | untracked == set(data['expected_existing_port_paths']), 'unexpected workspace modifications'
    free = shutil.disk_usage(ROOT).free
    assert free >= 20 * 1024**3, 'insufficient disk for original-profile build'
    for name, encoded in data['payload_base64'].items():
        assert name.startswith('codex-rs/hepta-neuron/') and '..' not in Path(name).parts
        content = base64.b64decode(encoded, validate=True)
        assert sha(content) == data['files'][name]['sha256']
        target = SOURCE / name
        if name not in data['baseline_sha256']:
            assert not target.exists(), f'new file already exists: {name}'
        target.write_bytes(content)
    env = os.environ.copy()
    env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',
               RUSTUP_TOOLCHAIN='1.96.0', CARGO_HOME=str(ROOT / 'cargo-home'),
               CARGO_TARGET_DIR=str(ROOT / 'build-target'), CARGO_BUILD_JOBS='4')
    for key in list(env):
        if key.startswith('CARGO_PROFILE_') or key in ('RUSTFLAGS', 'RUSTDOCFLAGS', 'CARGO_ENCODED_RUSTFLAGS'):
            raise RuntimeError(f'unexpected build override: {key}')
    command = ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-neuron',
               '--locked', '--offline', '--retries', '0', '--test-threads', '2',
               '--success-output', 'immediate']
    started = time.time()
    evidence = {'schema': 'hepta.cell.continuation.neuron-validation.v1',
                'payload_sha256': PAYLOAD_SHA256, 'local_head': data['local_head'],
                'workspace_base': data['workspace_base'], 'baseline_sha256': observed,
                'source_files': data['files'], 'command': command, 'started_unix': started,
                'disk_free_before': free, 'tests_executed_before_this_run': False}
    write('NEURON_STARTED_V1.json', evidence)
    with (OUT / 'neuron-full-v1.log').open('wb') as log:
        result = subprocess.run(command, cwd=SOURCE, env=env, stdout=log, stderr=subprocess.STDOUT)
    evidence.update(exit_code=result.returncode, completed_unix=time.time(),
                    elapsed_seconds=time.time() - started,
                    log_sha256=sha((OUT / 'neuron-full-v1.log').read_bytes()),
                    log_bytes=(OUT / 'neuron-full-v1.log').stat().st_size,
                    disk_free_after=shutil.disk_usage(ROOT).free)
    evidence['source_unchanged'] = all(sha((SOURCE / p).read_bytes()) == d['sha256'] for p, d in data['files'].items())
    write('NEURON_RESULT_V1.json', evidence)
    print(json.dumps({k: evidence[k] for k in ('exit_code', 'elapsed_seconds', 'log_sha256', 'log_bytes', 'source_unchanged', 'disk_free_after')}, sort_keys=True), flush=True)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
