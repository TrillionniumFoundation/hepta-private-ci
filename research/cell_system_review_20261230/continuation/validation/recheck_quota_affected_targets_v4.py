"""Recheck actual failed targets after the /tmp usrquota failure, without source edits."""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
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


def release_cache(names):
    names = {name.replace('-', '_') for name in names}
    deleted = []
    for path in (TARGET / 'debug/deps').iterdir():
        match = re.fullmatch(r'(.+)-[0-9a-f]{16}', path.name)
        meta = path.lstat()
        if match and match[1] in names and stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_mode & 0o111:
            deleted.append({'name': path.name, 'bytes': meta.st_size})
            path.unlink()
    incremental = TARGET / 'debug/incremental'
    if incremental.exists():
        shutil.rmtree(incremental)
    return deleted


assert not (OUT / 'QUOTA_RECHECK_STARTED_V4.json').exists()
deadline = time.monotonic() + 900
while not (OUT / 'SERIAL_RESULT_V3.json').exists():
    assert time.monotonic() < deadline, 'prior cohort still incomplete'
    time.sleep(2)
raw = (OUT / 'serial_source_manifest_v3.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == sys.argv[1]
manifest = json.loads(raw)
previous = json.loads((OUT / 'SERIAL_RESULT_V3.json').read_text())
assert previous['coverage_complete'] and previous['source_unchanged'] and previous['baseline_unchanged']
assert previous['manifest_sha256'] == sys.argv[1]
assert all(digest(SOURCE / n) == r['sha256'] for n, r in manifest['source_files'].items())
assert all(digest(SOURCE / n) == d for n, d in manifest['baseline_sha256'].items())
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=SOURCE, text=True).strip() == manifest['workspace_git_head']
temporary_root = Path('/var/tmp/hepta-0a2c')
temporary_root.mkdir(mode=0o700, exist_ok=False)
assert temporary_root.stat().st_uid == os.getuid() and temporary_root.stat().st_mode & 0o777 == 0o700
with tempfile.TemporaryDirectory(prefix='preflight-', dir=temporary_root) as directory:
    with (Path(directory) / 'probe').open('wb') as stream:
        stream.write(bytes(1048576)); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(directory, os.O_DIRECTORY); os.fsync(fd); os.close(fd)
env = os.environ.copy()
assert not any(k.startswith('CARGO_PROFILE_') or k in {'RUSTFLAGS', 'RUSTDOCFLAGS', 'CARGO_ENCODED_RUSTFLAGS'} for k in env)
env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin', RUSTUP_TOOLCHAIN='1.96.0',
           CARGO_HOME=str(ROOT / 'cargo-home'), CARGO_TARGET_DIR=str(TARGET), CARGO_BUILD_JOBS='1',
           HEPTA_COGNITIVE_TEST_CODEX_EXE=str(TARGET / 'debug/codex'), TMPDIR=str(temporary_root))
failed = [p for p in previous['phases'] if p['exit_code'] != 0]
value = {'schema': 'hepta.cell.quota-affected-target-recheck.v4', 'started_unix': time.time(),
         'manifest_sha256': sys.argv[1], 'prior_result_sha256': digest(OUT / 'SERIAL_RESULT_V3.json'),
         'source_files': manifest['source_files'], 'baseline_sha256': manifest['baseline_sha256'],
         'reason': 'Actual original V3 tests reported errno 122 Disk quota exceeded on shared /tmp usrquota.',
         'temporary_root': str(temporary_root), 'source_edits': False, 'profile_changed': False,
         'features_changed': False, 'failed_target_groups': [p['label'] for p in failed], 'phases': []}
dump(OUT / 'QUOTA_RECHECK_STARTED_V4.json', value)
for phase in failed:
    assert shutil.disk_usage(ROOT).free >= 3 * 1024 ** 3
    started = time.time()
    log = OUT / ('quota-v4-' + phase['label'] + '.log')
    print(json.dumps({'label': phase['label'], 'state': 'started'}), flush=True)
    with log.open('wb') as stream:
        code = subprocess.run(phase['command'], cwd=SOURCE, env=env, stdout=stream, stderr=subprocess.STDOUT).returncode
    removed = release_cache(phase['target_names'])
    result = {'label': phase['label'], 'target_names': phase['target_names'], 'command': phase['command'],
              'exit_code': code, 'elapsed_seconds': time.time() - started, 'log_path': str(log),
              'log_sha256': digest(log), 'log_bytes': log.stat().st_size,
              'summaries': [line for line in log.read_text(errors='replace').splitlines() if 'Summary [' in line or 'Starting ' in line][-6:],
              'completed_cache_removed': removed, 'disk_free_after': shutil.disk_usage(ROOT).free}
    value['phases'].append(result); dump(OUT / 'QUOTA_RECHECK_PROGRESS_V4.json', value)
    print(json.dumps(result), flush=True)
final_codes = {p['label']: p['exit_code'] for p in previous['phases']}
final_codes.update({p['label']: p['exit_code'] for p in value['phases']})
value.update(completed_unix=time.time(), elapsed_seconds=time.time() - value['started_unix'],
             combined_group_exit_codes=final_codes, original_target_count=previous['original_target_count'],
             coverage_complete=len(final_codes) == previous['scheduled_groups'],
             source_unchanged=all(digest(SOURCE / n) == r['sha256'] for n, r in manifest['source_files'].items()),
             baseline_unchanged=all(digest(SOURCE / n) == d for n, d in manifest['baseline_sha256'].items()))
value['all_groups_passed'] = value['coverage_complete'] and all(code == 0 for code in final_codes.values())
value['exit_code'] = 0 if value['all_groups_passed'] and value['source_unchanged'] and value['baseline_unchanged'] else 1
dump(OUT / 'QUOTA_RECHECK_RESULT_V4.json', value)
print(json.dumps({k: value[k] for k in ['all_groups_passed', 'exit_code', 'elapsed_seconds']}), flush=True)
raise SystemExit(value['exit_code'])
