#!/usr/bin/env python3
"""Bounded native red/green qualification of Circuit lease boundaries."""

import argparse
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


ROOT = Path('/home/qian-qi/hepta-circuit-boundaries-3f50-source')
TARGET = Path('/home/qian-qi/hepta-circuit-boundaries-3f50-target')
OUT = Path('/home/qian-qi/hepta-circuit-boundaries-3f50-evidence')
PACKET = Path('/home/qian-qi/cell-recovery-boundaries-3f50.packet.json')
BASE = 'b71282e5332e9183c1b87fdaca81d53bf057d581'
PRODUCTION = [
    'codex-rs/hepta-automation/src/circuit_v2.rs',
    'codex-rs/hepta-automation/src/circuit_v2_recovery.rs',
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def manifest():
    names = subprocess.check_output([
        'git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'
    ], cwd=ROOT).decode().split('\0')
    files = {}
    for name in sorted(set(filter(None, names))):
        path = ROOT / name
        if path.is_symlink():
            files[name] = {'symlink': os.readlink(path)}
        elif path.is_file():
            files[name] = {'sha256': digest(path.read_bytes()), 'mode': path.stat().st_mode & 0o777}
    return files


def environment():
    env = os.environ.copy()
    env.update({
        'PATH': '/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:' + env['PATH'],
        'RUSTUP_TOOLCHAIN': '1.96.0',
        'CARGO_TARGET_DIR': str(TARGET),
        'CARGO_BUILD_JOBS': '2',
        'CARGO_INCREMENTAL': '0',
        'CARGO_PROFILE_DEV_DEBUG': '0',
    })
    return env


def run(label, command, timeout=600):
    before = manifest()
    with gzip.open(OUT / f'{label}.source-manifest.json.gz', 'wt') as stream:
        json.dump(before, stream, sort_keys=True)
    start = time.monotonic()
    timed_out = False
    with (OUT / f'{label}.stdout').open('wb') as stdout, (OUT / f'{label}.stderr').open('wb') as stderr:
        proc = subprocess.Popen(command, cwd=ROOT, env=environment(), stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            import signal
            timed_out = True
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                code = proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                code = proc.wait()
    after = manifest()
    changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    receipt = {
        'command': command,
        'source_base': BASE,
        'exit_code': code,
        'elapsed_seconds': time.monotonic() - start,
        'timed_out': timed_out,
        'inputs': len(before),
        'source_unchanged': before == after,
        'changed': changed,
        'environment_overrides': {key: environment()[key] for key in ['RUSTUP_TOOLCHAIN', 'CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL', 'CARGO_PROFILE_DEV_DEBUG']},
        'source_sha256': {path: digest((ROOT/path).read_bytes()) for path in packet['expected_sha256']},
        'stdout_sha256': digest((OUT/f'{label}.stdout').read_bytes()),
        'stderr_sha256': digest((OUT/f'{label}.stderr').read_bytes()),
    }
    write_json(OUT/f'{label}.json', receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    print((OUT/f'{label}.stderr').read_text(errors='replace')[-7000:], flush=True)
    return receipt


parser = argparse.ArgumentParser()
parser.add_argument('stage', choices=['test', 'finish'])
args = parser.parse_args()
packet = json.loads(PACKET.read_text())
OUT.mkdir(exist_ok=True)
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip() == BASE
assert (ROOT/'docs/modules/MODULES.json').is_file()
for rel, expected in packet['expected_sha256'].items():
    assert digest((ROOT/rel).read_bytes()) == expected, rel

if args.stage == 'test':
    assert not (OUT/'red.json').exists() and not (OUT/'green.json').exists()
    saved = {path: (ROOT/path).read_bytes() for path in PRODUCTION}
    try:
        for path in PRODUCTION:
            (ROOT/path).write_bytes(subprocess.check_output(['git', 'show', f'{BASE}:{path}'], cwd=ROOT))
        red = run('red', ['just', 'test', '-p', 'codex-hepta-automation', '--offline', '--test-threads', '2', '-E', 'binary(circuit_v2) & test(recovery_boundary_tests)'])
    finally:
        for path, content in saved.items():
            (ROOT/path).write_bytes(content)
    assert red['source_unchanged'], 'red source changed during command'
    assert red['exit_code'] != 0, 'regression test did not reproduce on the parent implementation'
    assert 'initial_and_recovery_leases_stop_at_fleet_expiry' in (OUT/'red.stderr').read_text(), 'red failed before test execution'
    green = run('green', ['just', 'test', '-p', 'codex-hepta-automation', '--offline', '--test-threads', '2'])
    assert green['exit_code'] == 0 and green['source_unchanged']
else:
    assert json.loads((OUT/'green.json').read_text())['exit_code'] == 0
    fix = run('fix', ['just', 'fix', '-p', 'codex-hepta-automation', '--offline'])
    assert fix['exit_code'] == 0
    fmt = run('fmt', ['just', 'fmt', '--base', BASE])
    assert fmt['exit_code'] == 0
    final = {path: base64.b64encode((ROOT/path).read_bytes()).decode() for path in packet['expected_sha256']}
    write_json(OUT/'final-source.json', {'files': final, 'tests_rerun_after_fix_fmt': False})
