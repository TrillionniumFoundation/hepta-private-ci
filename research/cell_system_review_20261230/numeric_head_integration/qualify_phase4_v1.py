"""Qualify the reviewed numeric port in the task-owned original workspace."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import time

root = Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')
source = root / 'source'
delivery = root / 'delivery/numeric_head_integration'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(*args):
    return subprocess.check_output(['/usr/bin/git', *args], cwd=source, text=True)


prior_path = root / 'PHASE3_VALIDATION.json'
assert sha(prior_path) == '06b212fcd7994b67763670c32e29d076a65b89eb7945145234dbf79b9d47e4db'
prior = json.loads(prior_path.read_text())
assert prior['source_unchanged_after_tests']
assert all(run['exit_code'] == 0 for run in prior['runs'])
manifest_path = delivery / 'NUMERIC_HEAD_INTEGRATION.json'
package_path = delivery / 'numeric_head_sources.tar.gz'
assert sha(manifest_path) == '1058ddcb1848199b9d236f53330c10e5903022cdc8122c95a3d4c9e7c0e8f203'
assert sha(package_path) == '2b97f732ac22c9fe8bf06f48ab4f50f1b72d8482a05ed0c4b4571319c77e36f4'
manifest = json.loads(manifest_path.read_text())
assert git('rev-parse', 'HEAD').strip() == prior['base'] == manifest['base_commit']
assert manifest['donor_commit'] == '0cc431a7592f3a6c322dce02d26cbe3b7a8ff785'
expected = {item['path']: item for item in manifest['files']}
assert len(expected) == len(manifest['files']) == 15
assert all(path.startswith(('codex-rs/hepta-neuron/', 'codex-rs/hepta-intelligence/'))
           and path.endswith('.rs') and '..' not in Path(path).parts for path in expected)
inherited = {item['path']: item['after_sha256'] for item in prior['worker_files']}
inherited.update({item['path']: item['sha256'] for item in prior['objective_files']})
assert len(inherited) == 16 and not (inherited.keys() & expected.keys())
for path, digest in inherited.items():
    assert sha(source / path) == digest, path
for path, digest in prior['workspace_configuration_sha256'].items():
    assert sha(source / path) == digest, path
protected = manifest['protected_unmodified']['entries']
assert len(protected) == manifest['protected_unmodified']['count'] == 175
for item in protected:
    assert sha(source / item['path']) == item['sha256'] == item['after_sha256'], item['path']

staged = []
with tarfile.open(package_path, 'r:gz') as archive:
    members = archive.getmembers()
    assert len(members) == 15 and {item.name for item in members} == expected.keys()
    for member in members:
        assert member.isfile()
        item = expected[member.name]
        raw = archive.extractfile(member).read()
        assert len(raw) == member.size == item['after_bytes']
        assert hashlib.sha256(raw).hexdigest() == item['after_sha256']
        target = source / member.name
        assert not target.is_symlink()
        current = target.read_bytes() if target.exists() else None
        before_sha = hashlib.sha256(current).hexdigest() if current is not None else None
        original = (current is not None and before_sha == item['before_sha256']
                    and len(current) == item['before_bytes']) if item['before_exists'] else current is None
        assert original or current == raw, member.name
        staged.append((item, target, raw, before_sha, 'original' if original else 'already_exact'))
all_paths = set(inherited) | set(expected)
assert len(all_paths) == 31
before_status = git('status', '--porcelain', '--untracked-files=all')
assert {line[3:] for line in before_status.splitlines()} <= all_paths
assert shutil.disk_usage(root).free >= 10 * 1024**3, 'Insufficient space for original default profile'
for item, target, raw, before_sha, state in staged:
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.read_bytes() != raw:
        target.write_bytes(raw)
subprocess.run(['/usr/bin/git', 'diff', '--check'], cwd=source, check=True)
status = git('status', '--porcelain', '--untracked-files=all')
assert {line[3:] for line in status.splitlines()} == all_paths
source_identity = inherited | {path: item['after_sha256'] for path, item in expected.items()}
record = {
    'stage': 'phase4-base76-worker7-objective-material9-numeric-head15',
    'base': prior['base'], 'numeric_donor': manifest['donor_commit'],
    'phase3_record_sha256': sha(prior_path), 'numeric_manifest_sha256': sha(manifest_path),
    'numeric_source_package_sha256': sha(package_path), 'source_sha256': source_identity,
    'application': [{'path': item['path'], 'before_sha256': before_sha,
                     'after_sha256': item['after_sha256'], 'state_before': state}
                    for item, target, raw, before_sha, state in staged],
    'protected_source_files': len(protected), 'git_status_before_tests': status,
    'workspace_configuration_sha256': prior['workspace_configuration_sha256'],
    'tool_versions': prior['tool_versions'], 'runs': [],
}
output = root / 'PHASE4_VALIDATION_V1.json'
output.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'prepared': True, 'source_files': len(all_paths), 'record': str(output)}), flush=True)
env = os.environ.copy()
env.update({'PATH': '/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',
            'RUSTUP_TOOLCHAIN': '1.96.0', 'CARGO_HOME': str(root / 'cargo-home'),
            'CARGO_TARGET_DIR': str(root / 'build-target'), 'CARGO_BUILD_JOBS': '4'})
env.pop('HEPTA_COGNITIVE_TEST_CODEX_EXE', None)
assert not any(env.get(key) for key in env if key.startswith('CARGO_PROFILE_')
               or key in ['RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS', 'CARGO_BUILD_TARGET'])
record['build_configuration'] = {
    'cargo_build_jobs': 4, 'feature_selection': 'Cargo defaults; original workspace and lock',
    'nextest_profile': 'local (repository just test default)',
    'cargo_target_dir': env['CARGO_TARGET_DIR'], 'cargo_home': env['CARGO_HOME'],
    'regression_reason': 'Agentd directly depends on both numeric crates; Worker directly depends on Neuron and uses Agentd CognitiveTestHost.',
}
options = ['--locked', '--offline', '--retries', '0', '--test-threads', '2', '--success-output', 'immediate']
commands = [
    ('phase4-neuron-full', ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-neuron', *options]),
    ('phase4-intelligence-full', ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-intelligence', *options]),
    ('phase4-codex-cli-build', ['/home/qian-qi/.cargo/bin/cargo', 'build', '-p', 'codex-cli', '--bin', 'codex', '--locked', '--offline']),
    ('phase4-agentd-worker-full', ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '-p', 'codex-hepta-infer-worker-host', *options]),
]
for label, command in commands:
    if label == 'phase4-agentd-worker-full':
        executable = root / 'build-target/debug/codex'
        assert executable.is_file()
        env['HEPTA_COGNITIVE_TEST_CODEX_EXE'] = str(executable)
        record['codex_cli_executable'] = {'path': str(executable), 'sha256': sha(executable),
                                         'bytes': executable.stat().st_size, 'built_from_current_combined_source': True}
    log = root / (label + '.log')
    entry = {'label': label, 'argv': command, 'cwd': str(source / 'codex-rs'), 'log': str(log),
             'start_unix': time.time(), 'status': 'running', 'filesystem_available_before': shutil.disk_usage(root).free}
    record['runs'].append(entry)
    output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'started': label, 'argv': command, 'log': str(log)}), flush=True)
    with log.open('wb') as stream:
        result = subprocess.run(command, cwd=source / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT)
    entry.update({'end_unix': time.time(), 'exit_code': result.returncode,
                  'status': 'passed' if result.returncode == 0 else 'failed',
                  'log_sha256': sha(log), 'log_size': log.stat().st_size,
                  'filesystem_available_after': shutil.disk_usage(root).free})
    output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'completed': label, 'exit_code': result.returncode, 'log_size': entry['log_size']}), flush=True)
    print(log.read_bytes()[-14000:].decode('utf-8', errors='replace'), flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
assert git('status', '--porcelain', '--untracked-files=all') == status
for path, digest in source_identity.items():
    assert sha(source / path) == digest, path
for item in protected:
    assert sha(source / item['path']) == item['sha256'], item['path']
for path, digest in prior['workspace_configuration_sha256'].items():
    assert sha(source / path) == digest, path
record['source_unchanged_after_tests'] = True
record['completed_unix'] = time.time()
output.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'complete': True, 'record': str(output), 'source_unchanged': True}), flush=True)
