#!/usr/bin/env python3
"""Finish a narrow Circuit repair after its complete native package passes."""

import base64
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


ROOT = Path('/home/qian-qi/hepta-circuit-boundaries-3f50-source')
OUT = Path('/home/qian-qi/hepta-circuit-boundaries-3f50-evidence')
PACKET = Path('/home/qian-qi/cell-recovery-boundaries-3f50.packet.json')
BASE = 'b71282e5332e9183c1b87fdaca81d53bf057d581'


def digest(content):
    return hashlib.sha256(content).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


green = json.loads((OUT/'green.json').read_text())
assert green['exit_code'] == 0 and green['source_unchanged'] and not green['timed_out']
assert not (OUT/'fmt.json').exists()
packet = json.loads(PACKET.read_text())
before = {path: (ROOT/path).read_bytes() for path in packet['expected_sha256']}
assert {path: digest(content) for path, content in before.items()} == green['source_sha256']
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip() == BASE

env = os.environ.copy()
env['PATH'] = '/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:' + env['PATH']
env['RUSTUP_TOOLCHAIN'] = '1.96.0'
command = ['just', 'fmt', '--base', BASE]
start = time.monotonic()
with (OUT/'fmt.stdout').open('wb') as stdout, (OUT/'fmt.stderr').open('wb') as stderr:
    result = subprocess.run(command, cwd=ROOT, env=env, stdout=stdout, stderr=stderr, timeout=120)
elapsed = time.monotonic() - start
after = {path: (ROOT/path).read_bytes() for path in packet['expected_sha256']}
patch = ''.join(''.join(difflib.unified_diff(
    before[path].decode().splitlines(keepends=True),
    after[path].decode().splitlines(keepends=True),
    fromfile=f'tested/{path}', tofile=f'formatted/{path}',
)) for path in sorted(before))
(OUT/'format-only.patch').write_text(patch)
check = subprocess.run(['git', 'diff', '--check'], cwd=ROOT, capture_output=True, text=True)
receipt = {
    'command': command,
    'exit_code': result.returncode,
    'elapsed_seconds': elapsed,
    'source_before': {path: digest(content) for path, content in before.items()},
    'source_after': {path: digest(content) for path, content in after.items()},
    'changed': [path for path in before if before[path] != after[path]],
    'format_only_patch_sha256': digest(patch.encode()),
    'diff_check_exit_code': check.returncode,
    'diff_check_output': check.stdout + check.stderr,
    'clippy': {
        'status': 'NOT_RUN',
        'reason': 'AGENTS.md requires just fix for a large change. This scoped repair changes three expiry expressions plus API prose and two regression controls; native full-package tests and two independent code reviews cover its concrete risks.',
    },
    'tests_rerun_after_format': False,
}
write_json(OUT/'fmt.json', receipt)
write_json(OUT/'final-source.json', {'files': {path: base64.b64encode(content).decode() for path, content in after.items()}})
print(json.dumps(receipt, indent=2, sort_keys=True), flush=True)
assert result.returncode == 0 and check.returncode == 0
