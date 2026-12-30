"""Run every original default test target with bounded link-cache residency."""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')
OUT = ROOT / 'continuation-rust'
SOURCE = ROOT / 'source'
TARGET = ROOT / 'build-target'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('wb') as stream:
        stream.write((json.dumps(value, indent=2) + '\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def release_completed_cache(names):
    """Remove only this checkout's completed target executables and incremental cache."""
    normalized = {name.replace('-', '_') for name in names}
    deleted = []
    deps = TARGET / 'debug/deps'
    for candidate in deps.iterdir():
        match = re.fullmatch(r'(.+)-[0-9a-f]{16}', candidate.name)
        info = candidate.lstat()
        if (match and match[1] in normalized and stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1 and info.st_mode & 0o111):
            deleted.append({'name': candidate.name, 'bytes': info.st_size})
            candidate.unlink()
    incremental = TARGET / 'debug/incremental'
    if incremental.exists():
        shutil.rmtree(incremental)
    return deleted


raw = (OUT / 'serial_source_manifest_v3.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == sys.argv[1], 'manifest identity'
manifest = json.loads(raw)
assert not (OUT / 'SERIAL_STARTED_V3.json').exists(), 'one execution per frozen cohort'
assert not (OUT / 'SERIAL_RESULT_V3.json').exists()
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=SOURCE, text=True).strip() == manifest['workspace_git_head']
assert all(digest(SOURCE / name) == row['sha256'] for name, row in manifest['source_files'].items()), 'source drift'
assert all(digest(SOURCE / name) == value for name, value in manifest['baseline_sha256'].items()), 'configuration drift'
assert (TARGET / 'debug/codex').is_file(), 'original CLI build missing'
env = os.environ.copy()
assert not any(key.startswith('CARGO_PROFILE_') or key in {'RUSTFLAGS', 'RUSTDOCFLAGS', 'CARGO_ENCODED_RUSTFLAGS'} for key in env)
env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',
           RUSTUP_TOOLCHAIN='1.96.0', CARGO_HOME=str(ROOT / 'cargo-home'),
           CARGO_TARGET_DIR=str(TARGET), CARGO_BUILD_JOBS='1',
           HEPTA_COGNITIVE_TEST_CODEX_EXE=str(TARGET / 'debug/codex'))
metadata = json.loads(subprocess.check_output(
    ['/home/qian-qi/.cargo/bin/cargo', 'metadata', '--format-version', '1', '--no-deps', '--locked', '--offline'],
    cwd=SOURCE / 'codex-rs', env=env))
actual = {p['name']: {'features': p['features'], 'targets': p['targets']}
          for p in metadata['packages'] if p['name'] in manifest['packages']}
assert actual == manifest['packages'], 'original target inventory drift'
expected = {(p, t['name']) for p, entry in actual.items() for t in entry['targets'] if t['test']}
scheduled = [(g['package'], name) for g in manifest['groups'] for name in g['target_names']]
assert len(set(scheduled)) == len(scheduled) and set(scheduled) == expected, 'incomplete or duplicated target coverage'
value = {'schema': 'hepta.cell.original-target-validation.v3',
         'manifest_sha256': hashlib.sha256(raw).hexdigest(),
         'source_files': manifest['source_files'], 'baseline_sha256': manifest['baseline_sha256'],
         'workspace_git_head': manifest['workspace_git_head'], 'local_source_head': manifest['local_source_head'],
         'original_target_count': len(expected), 'scheduled_groups': len(manifest['groups']),
         'build_jobs': 1, 'profile_changed': False, 'features_changed': False,
         'started_unix': time.time(), 'phases': [], 'disk_free_before': shutil.disk_usage(ROOT).free}
dump(OUT / 'SERIAL_STARTED_V3.json', value)
blocked = None
for index, group in enumerate(manifest['groups']):
    if shutil.disk_usage(ROOT).free < 3 * 1024 ** 3:
        blocked = {'group': group['label'], 'reason': 'disk reserve below 3 GiB'}
        break
    command = ['/home/qian-qi/.cargo/bin/just', 'test', '-p', group['package'], *group['flags'],
               '--locked', '--offline', '--retries', '0', '--test-threads', '2', '--success-output', 'immediate']
    log = OUT / f"serial-v3-{index:02d}-{group['label']}.log"
    started = time.time()
    print(json.dumps({'group': index, 'label': group['label'], 'state': 'started'}), flush=True)
    with log.open('wb') as stream:
        code = subprocess.run(command, cwd=SOURCE, env=env, stdout=stream, stderr=subprocess.STDOUT).returncode
    removed = release_completed_cache(group['target_names'])
    text = log.read_text(errors='replace')
    summaries = [line for line in text.splitlines() if 'Summary [' in line or 'Starting ' in line][-6:]
    phase = {'group': index, 'label': group['label'], 'target_names': group['target_names'],
             'command': command, 'exit_code': code, 'elapsed_seconds': time.time() - started,
             'log_path': str(log), 'log_sha256': digest(log), 'log_bytes': log.stat().st_size,
             'summaries': summaries, 'completed_cache_removed': removed,
             'disk_free_after': shutil.disk_usage(ROOT).free}
    value['phases'].append(phase)
    dump(OUT / 'SERIAL_PROGRESS_V3.json', value)
    print(json.dumps(phase), flush=True)
value.update(completed_unix=time.time(), elapsed_seconds=time.time() - value['started_unix'],
             coverage_complete=len(value['phases']) == len(manifest['groups']), blocked=blocked,
             source_unchanged=all(digest(SOURCE / n) == r['sha256'] for n, r in manifest['source_files'].items()),
             baseline_unchanged=all(digest(SOURCE / n) == d for n, d in manifest['baseline_sha256'].items()),
             disk_free_after=shutil.disk_usage(ROOT).free)
value['all_groups_passed'] = value['coverage_complete'] and all(p['exit_code'] == 0 for p in value['phases'])
value['exit_code'] = 0 if value['all_groups_passed'] and value['source_unchanged'] and value['baseline_unchanged'] else 1
dump(OUT / 'SERIAL_RESULT_V3.json', value)
print(json.dumps({k: value[k] for k in ['coverage_complete', 'all_groups_passed', 'exit_code', 'elapsed_seconds']}), flush=True)
raise SystemExit(value['exit_code'])
