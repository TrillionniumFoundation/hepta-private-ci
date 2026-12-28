"""Run the repository's unchanged scoped just recipe with private Cargo state."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import time

OUT = Path(__file__).resolve().parent
REPO = Path('/tmp/hepta-cell-222d/repo')
TOOL = Path('/workspace/scratch/e683e72245d6/toolchain')
RUST = TOOL / 'rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin'
env = dict(os.environ)
env.update(
    PATH=str(RUST) + ':' + str(TOOL / 'bin') + ':' + env['PATH'],
    CARGO_HOME=str(OUT / 'cargo-home'),
    CARGO_TARGET_DIR=str(OUT / 'target'),
    CARGO_BUILD_JOBS='1',
    CARGO_NET_RETRY='0',
    CARGO_HTTP_TIMEOUT='30',
    RUSTUP_TOOLCHAIN='1.96.0',
    RUSTUP_AUTO_INSTALL='0',
    TMPDIR=str(OUT / 'tmp'),
)
command = [str(TOOL / 'bin/just'), 'test', '-p', 'codex-hepta-plasticity', '--locked', '--retries', '0']
started = time.monotonic()
with (OUT / 'workspace.stdout.log').open('wb') as stdout, (OUT / 'workspace.stderr.log').open('wb') as stderr:
    completed = subprocess.run(command, cwd=REPO, env=env, stdout=stdout, stderr=stderr)
preflight = json.loads((OUT / 'PREFLIGHT.json').read_text())
changed = []
for name, digest in preflight['manifest_and_selected_source_hashes'].items():
    current = REPO / name
    if not current.is_file() or hashlib.sha256(current.read_bytes()).hexdigest() != digest:
        changed.append(name)
record = {
    'command': command,
    'cwd': str(REPO),
    'head_at_preflight': preflight['head'],
    'exit_code': completed.returncode,
    'elapsed_seconds': time.monotonic() - started,
    'stdout': 'workspace.stdout.log',
    'stderr': 'workspace.stderr.log',
    'cargo_home': str(OUT / 'cargo-home'),
    'cargo_target_dir': str(OUT / 'target'),
    'sandbox_network_flag_preserved': env.get('CODEX_SANDBOX_NETWORK_DISABLED'),
    'cargo_offline_setting': env.get('CARGO_NET_OFFLINE'),
    'changed_manifest_or_selected_source_files': changed,
    'disk': {mount: dict(zip(['total', 'used', 'free'], shutil.disk_usage(mount))) for mount in ['/tmp', '/workspace']},
}
(OUT / 'WORKSPACE_RUN.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record, indent=2))
print((OUT / 'workspace.stderr.log').read_text()[-14000:])
