"""Apply required scoped lint fixes and formatting after all stage tests finish."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

root = Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')
source = root / 'source'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(*args):
    return subprocess.check_output(['/usr/bin/git', *args], cwd=source, text=True)


validation_path = root / 'PHASE4_VALIDATION_V1.json'
summary_path = root / 'PHASE4_SUMMARY_V1.json'
validation = json.loads(validation_path.read_text())
summary = json.loads(summary_path.read_text())
assert validation['source_unchanged_after_tests']
assert all(run['exit_code'] == 0 for run in validation['runs'])
assert summary['phase4_record_sha256'] == sha(validation_path)
for path, digest in validation['source_sha256'].items():
    assert sha(source / path) == digest, path
for path, digest in validation['workspace_configuration_sha256'].items():
    assert sha(source / path) == digest, path
record = {
    'phase4_validation_sha256': sha(validation_path),
    'phase4_summary_sha256': sha(summary_path),
    'tested_source_sha256': validation['source_sha256'],
    'workspace_configuration_sha256': validation['workspace_configuration_sha256'],
    'tests_after_fix_or_fmt': 'none; follows repository AGENTS.md',
    'runs': [],
}
output = root / 'FINAL_RUST_VALIDATION_V1.json'
record['filesystem_available_before_cleanup'] = shutil.disk_usage(root).free
incremental = root / 'build-target/debug/incremental'
assert incremental.is_dir() and not incremental.is_symlink()
record['incremental_cleanup'] = {'path': str(incremental), 'allocated_bytes': int(subprocess.check_output(['du', '-s', '-B1', str(incremental)], text=True).split()[0])}
output.write_text(json.dumps(record, indent=2) + '\n')
shutil.rmtree(incremental)
incremental.mkdir()
if shutil.disk_usage(root).free < 10 * 1024**3:
    candidates = summary['test_binary_identity']
    paths = []
    for item in candidates:
        path = Path(item['path'])
        assert path.parent == root / 'build-target/debug/deps' and not path.is_symlink()
        stat = path.stat()
        assert stat.st_ino == item['inode'] and stat.st_size == item['bytes'] and stat.st_nlink == item['links'] == 1
        assert stat.st_mtime_ns == item['mtime_ns'] and sha(path) == item['sha256']
        paths.append(str(path))
    check = subprocess.run(['/usr/bin/fuser', '-s', '--', *paths], capture_output=True)
    assert check.returncode == 1, (check.returncode, check.stdout, check.stderr)
    record['test_binary_cleanup'] = {'authorization': 'Root authorized cleanup of task-owned regenerable test ELF after exact identity freeze; original tasks and caches excluded',
                                     'identity_source': str(summary_path), 'identity_source_sha256': sha(summary_path),
                                     'process_use_check_exit_code': check.returncode, 'paths': paths, 'status': 'frozen-before-delete'}
    output.write_text(json.dumps(record, indent=2) + '\n')
    for path in paths:
        Path(path).unlink()
    record['test_binary_cleanup']['status'] = 'complete'
record['filesystem_available_after_cleanup'] = shutil.disk_usage(root).free
assert sha(Path(validation['codex_cli_executable']['path'])) == validation['codex_cli_executable']['sha256']
env = os.environ.copy()
env.update({'PATH': '/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',
            'RUSTUP_TOOLCHAIN': '1.96.0', 'CARGO_HOME': str(root / 'cargo-home'),
            'CARGO_TARGET_DIR': str(root / 'build-target'), 'CARGO_BUILD_JOBS': '4'})
assert not any(env.get(key) for key in env if key.startswith('CARGO_PROFILE_')
               or key in ['RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS', 'CARGO_BUILD_TARGET'])
commands = [
    ('final-scoped-fix', ['/home/qian-qi/.cargo/bin/just', 'fix', '-p', 'codex-hepta-neuron', '-p', 'codex-hepta-intelligence', '-p', 'codex-hepta-agentd', '-p', 'codex-hepta-infer-worker-host', '--locked', '--offline']),
    ('final-just-fmt', ['/home/qian-qi/.cargo/bin/just', 'fmt']),
]
for label, command in commands:
    log = root / (label + '.log')
    entry = {'label': label, 'argv': command, 'start_unix': time.time(), 'status': 'running', 'log': str(log)}
    record['runs'].append(entry)
    output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'started': label, 'argv': command}), flush=True)
    with log.open('wb') as stream:
        result = subprocess.run(command, cwd=source / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT)
    entry.update({'end_unix': time.time(), 'exit_code': result.returncode,
                  'status': 'passed' if result.returncode == 0 else 'failed',
                  'log_sha256': sha(log), 'log_bytes': log.stat().st_size})
    output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'completed': label, 'exit_code': result.returncode}), flush=True)
    print(log.read_bytes()[-14000:].decode('utf-8', errors='replace'), flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
for path, digest in validation['workspace_configuration_sha256'].items():
    assert sha(source / path) == digest, path
status = git('status', '--porcelain', '--untracked-files=all')
paths = {line[3:] for line in status.splitlines()}
record['git_status_after_fix_fmt'] = status
record['source_sha256_after_fix_fmt'] = {path: sha(source / path) for path in sorted(paths)}
record['paths_added_by_fix_fmt'] = sorted(paths - validation['source_sha256'].keys())
record['tested_source_unchanged_after_fix_fmt'] = record['source_sha256_after_fix_fmt'] == validation['source_sha256']
record['changed_source_paths_after_fix_fmt'] = [path for path, digest in record['source_sha256_after_fix_fmt'].items() if validation['source_sha256'].get(path) != digest]
record['filesystem_available_final'] = shutil.disk_usage(root).free
record['completed_unix'] = time.time()
output.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'complete': True, 'record': str(output), 'tested_source_unchanged': record['tested_source_unchanged_after_fix_fmt'], 'changed_paths': record['changed_source_paths_after_fix_fmt']}), flush=True)
