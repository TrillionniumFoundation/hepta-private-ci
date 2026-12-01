import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/home/agent/learning-audit-fadf/repo')
OUT = Path('/workspace/scratch/fadf42de35d0/learning-audit/evidence')
COMMANDS = {
    'baseline': ['just', 'test', '-p', 'codex-hepta-learning-artifacts', '--locked', '--lib', '-E', 'test(iteration::invariant_tests)', '--retries', '0'],
    'fixed': ['just', 'test', '-p', 'codex-hepta-learning-artifacts', '--locked', '--offline', '--all-targets', '--retries', '0'],
    'fix': ['just', 'fix', '-p', 'codex-hepta-learning-artifacts', '--locked', '--offline', '--all-targets'],
    'fmt': ['just', 'fmt'],
}
phase = sys.argv[1]
label = sys.argv[2]
command = COMMANDS[phase]
env = os.environ.copy()
env.update({
    'PATH': '/workspace/scratch/6b5ea481277a/audit/native-toolchain-store-6b5e/bin:/workspace/scratch/6b5ea481277a/audit/native-message-tools-r1/bin:' + env['PATH'],
    'CARGO_HOME': '/tmp/hepta-audit-fadf-cargo-home',
    'CARGO_TARGET_DIR': '/tmp/hepta-audit-fadf-target',
    'CARGO_BUILD_JOBS': '1',
    'CARGO_INCREMENTAL': '0',
    'CARGO_PROFILE_DEV_DEBUG': '0',
    'CARGO_PROFILE_TEST_DEBUG': '0',
})
files = [p for name in ('hepta-learning-artifacts', 'hepta-types')
         for p in (ROOT/'codex-rs'/name).rglob('*') if p.is_file()]
files += [ROOT/p for p in ('AGENTS.md', 'justfile', 'scripts/run-nextest.py', 'scripts/just-shell.py',
                          'codex-rs/Cargo.lock', 'codex-rs/Cargo.toml', 'codex-rs/rust-toolchain.toml')]
def sources():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
record = {'phase': phase, 'label': label, 'command': command, 'source_commit': 'a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4',
          'cwd': str(ROOT/'codex-rs'), 'started_unix_ns': time.time_ns(), 'sources_before': sources(),
          'environment': {key: env[key] for key in env if key.startswith('CARGO_') or key == 'PATH'}}
receipt = OUT/(label+'.json')
with receipt.open('x') as stream:
    json.dump(record, stream, indent=2)
log_path = OUT/(label+'.log')
start = time.monotonic()
with log_path.open('x') as stream:
    process = subprocess.run(command, cwd=ROOT/'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT)
record.update({'returncode': process.returncode, 'elapsed_seconds': time.monotonic()-start,
               'sources_after': sources(), 'finished_unix_ns': time.time_ns(),
               'log_sha256': hashlib.sha256(log_path.read_bytes()).hexdigest()})
receipt.write_text(json.dumps(record, indent=2)+'\n')
print(json.dumps({k: record[k] for k in ('phase', 'label', 'returncode', 'elapsed_seconds', 'log_sha256')}))
print(log_path.read_text(errors='replace')[-7000:])
sys.exit(process.returncode)
