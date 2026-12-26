"""Record exact source and native command results under the cache owner's lock."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path('/home/qian-qi/hepta-reserved-memory-f0372')
SOURCE = ROOT / 'source'
CACHE_OWNER = Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1')
TARGET = CACHE_OWNER / 'target-recovered-v1'
phase = sys.argv[1]
commands = {
    'check-v1': ['cargo', 'check', '--tests', '-p', 'codex-hepta-learning-ledger',
                 '-p', 'codex-hepta-bellman-operator', '-p', 'codex-hepta-agentd', '--locked', '--offline'],
    'ledger': ['just', 'test', '-p', 'codex-hepta-learning-ledger', '-p', 'codex-hepta-bellman-operator',
               '--locked', '--offline', '--test-threads', '2', '--retries', '0'],
    'agentd': ['just', 'test', '-p', 'codex-hepta-agentd',
               '--test', 'decision_replay_binding', '--test', 'cell_head_memory_source_owner',
               '--test', 'reserved_decision_memory_replay', '--test', 'reserved_legacy_terminal',
               '--test', 'terminal_cell_owner', '--locked', '--offline', '--test-threads', '2', '--retries', '0'],
    'fix': ['just', 'fix', '-p', 'codex-hepta-learning-ledger', '-p', 'codex-hepta-bellman-operator',
             '-p', 'codex-hepta-agentd', '--locked', '--offline'],
    'fmt': ['just', 'fmt', '--base', 'HEAD'],
}
command = commands[phase]
out = ROOT / ('gate-' + phase)
out.mkdir(exist_ok=False)
lock = (CACHE_OWNER / 'runner.lock').open('a+b')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
st = TARGET.lstat()
assert not TARGET.is_symlink() and (st.st_dev, st.st_ino) == (2050, 55856850)
env = os.environ.copy()
env.update({'PATH': '/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:' + env['PATH'],
            'RUSTUP_TOOLCHAIN': '1.96.0', 'CARGO_TARGET_DIR': str(TARGET),
            'CARGO_BUILD_JOBS': '2', 'CARGO_INCREMENTAL': '0', 'CARGO_PROFILE_DEV_DEBUG': '0',
            'RUSTFLAGS': '', 'CARGO_ENCODED_RUSTFLAGS': ''})

def identity():
    names = subprocess.check_output(['git', 'diff', '--name-only', 'HEAD', '-z'], cwd=SOURCE).decode().split('\0')
    names += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '-z'], cwd=SOURCE).decode().split('\0')
    result = {}
    for name in sorted(set(names)-{''}):
        p = SOURCE / name
        assert not p.is_symlink()
        result[name] = {'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'mode': p.stat().st_mode & 0o777} if p.exists() else {'deleted': True}
    return result

before = identity()
started = time.time()
clock = time.monotonic()
cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
initial = {'phase': phase, 'command': command, 'source': str(SOURCE), 'files': before,
           'started_unix': started, 'cache_identity': {'device': st.st_dev, 'inode': st.st_ino},
           'cache_is_not_prior_source_qualification': True}
(out / 'started.json').write_text(json.dumps(initial, indent=2)+'\n')
with (out / 'stdout').open('xb') as stdout, (out / 'stderr').open('xb') as stderr:
    done = subprocess.run(command, cwd=SOURCE / 'codex-rs', env=env, stdout=stdout, stderr=stderr)
after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
after = identity()
receipt = {**initial, 'files_after': after, 'source_unchanged': before == after,
           'exit_code': done.returncode, 'wall_seconds': time.monotonic()-clock,
           'child_cpu_seconds': after_cpu.ru_utime+after_cpu.ru_stime-cpu.ru_utime-cpu.ru_stime,
           'stdout_sha256': hashlib.sha256((out/'stdout').read_bytes()).hexdigest(),
           'stderr_sha256': hashlib.sha256((out/'stderr').read_bytes()).hexdigest()}
(out/'result.json').write_text(json.dumps(receipt, indent=2)+'\n')
print(json.dumps({k:v for k,v in receipt.items() if k not in {'files', 'files_after'}}), flush=True)
print((out/'stderr').read_text(errors='replace')[-14000:], flush=True)
sys.exit(done.returncode)
