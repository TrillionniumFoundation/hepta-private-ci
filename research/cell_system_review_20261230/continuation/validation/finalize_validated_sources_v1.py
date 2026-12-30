"""Preserve original validation, then run required scoped fix/fmt without retesting."""
import base64
import hashlib
import json
import os
import subprocess
import time
import zipfile
from pathlib import Path

ROOT = Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')
OUT = ROOT / 'continuation-rust'
SOURCE = ROOT / 'source'
PACKAGES = ['neuron', 'bellman-operator', 'intelligence', 'learning-artifacts', 'agentd']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('wb') as stream:
        stream.write((json.dumps(value, indent=2) + '\n').encode())
        stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


def observed_sources():
    return {str(p.relative_to(SOURCE)): sha(p) for package in PACKAGES
            for p in (SOURCE / 'codex-rs' / ('hepta-' + package)).rglob('*.rs') if p.is_file()}


assert not (OUT / 'FINALIZE_STARTED_V1.json').exists()
manifest = json.loads((OUT / 'serial_source_manifest_v3.json').read_text())
qualification = json.loads((OUT / 'QUOTA_RECHECK_RESULT_V4.json').read_text())
assert qualification['exit_code'] == 0 and qualification['all_groups_passed']
assert qualification['source_unchanged'] and qualification['baseline_unchanged']
assert all(sha(SOURCE / n) == r['sha256'] for n, r in manifest['source_files'].items())
assert all(sha(SOURCE / n) == d for n, d in manifest['baseline_sha256'].items())
before = observed_sources()
evidence = OUT / 'original-profile-validation-v3-v4.zip'
with zipfile.ZipFile(evidence, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
    for name in manifest['source_files']:
        archive.write(SOURCE / name, 'pre_format_sources/' + name)
    records = sorted(set(OUT.glob('SERIAL_*_V3.json')) | set(OUT.glob('QUOTA_RECHECK_*_V4.json')) |
                     set(OUT.glob('serial-v3-*.log')) | set(OUT.glob('quota-v4-*.log')))
    records += [OUT / n for n in ['serial_source_manifest_v3.json', 'qualify_serial_original_targets_v3.py',
                                'recheck_quota_affected_targets_v4.py', 'TMP_RESOURCE_OBSERVATION_V3.json']]
    for path in records:
        archive.write(path, 'validation/' + path.name)
env = os.environ.copy()
assert not any(k.startswith('CARGO_PROFILE_') or k in {'RUSTFLAGS', 'RUSTDOCFLAGS', 'CARGO_ENCODED_RUSTFLAGS'} for k in env)
env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin', RUSTUP_TOOLCHAIN='1.96.0',
           CARGO_HOME=str(ROOT / 'cargo-home'), CARGO_TARGET_DIR=str(ROOT / 'build-target'),
           CARGO_BUILD_JOBS='1', TMPDIR='/var/tmp/hepta-0a2c')
package_flags = [word for package in PACKAGES for word in ['-p', 'codex-hepta-' + package]]
value = {'schema': 'hepta.cell.validated-source-finalization.v1', 'started_unix': time.time(),
         'validation_result_sha256': sha(OUT / 'QUOTA_RECHECK_RESULT_V4.json'),
         'validation_archive_sha256': sha(evidence), 'validation_archive_bytes': evidence.stat().st_size,
         'pre_format_sources': manifest['source_files'], 'baseline_sha256': manifest['baseline_sha256'],
         'tests_rerun_after_fix_or_fmt': False, 'phases': []}
dump(OUT / 'FINALIZE_STARTED_V1.json', value)
for label, arguments in [('fix', ['fix', *package_flags, '--locked', '--offline']), ('fmt', ['fmt', *package_flags])]:
    command = ['/home/qian-qi/.cargo/bin/just', *arguments]
    log = OUT / ('finalize-v1-' + label + '.log')
    started = time.time(); print(json.dumps({'phase': label, 'state': 'started'}), flush=True)
    with log.open('wb') as stream:
        code = subprocess.run(command, cwd=SOURCE / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT).returncode
    phase = {'label': label, 'command': command, 'exit_code': code, 'elapsed_seconds': time.time() - started,
             'log_sha256': sha(log), 'log_bytes': log.stat().st_size}
    value['phases'].append(phase); dump(OUT / 'FINALIZE_PROGRESS_V1.json', value); print(json.dumps(phase), flush=True)
after = observed_sources()
changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
export_names = sorted(set(manifest['source_files']) | set(changed))
value.update(completed_unix=time.time(), changed_paths=changed,
             additional_changed_paths=[n for n in changed if n not in manifest['source_files']],
             post_format_sources={n: {'sha256': sha(SOURCE / n), 'bytes': (SOURCE / n).stat().st_size} for n in export_names},
             baseline_unchanged=all(sha(SOURCE / n) == d for n, d in manifest['baseline_sha256'].items()))
value['exit_code'] = 0 if value['baseline_unchanged'] and all(p['exit_code'] == 0 for p in value['phases']) else 1
dump(OUT / 'FINALIZE_RESULT_V1.json', value)
export = OUT / 'validated-formatted-sources-v1.zip'
with zipfile.ZipFile(export, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
    for name in export_names:
        archive.write(SOURCE / name, 'sources/' + name)
    for name in ['FINALIZE_STARTED_V1.json', 'FINALIZE_RESULT_V1.json', 'finalize-v1-fix.log', 'finalize-v1-fmt.log',
                 'SERIAL_RESULT_V3.json', 'QUOTA_RECHECK_RESULT_V4.json', 'TMP_RESOURCE_OBSERVATION_V3.json']:
        archive.write(OUT / name, 'evidence/' + name)
    archive.write(evidence, 'evidence/' + evidence.name)
encoded = base64.b64encode(export.read_bytes()).decode()
parts = []
for index, start in enumerate(range(0, len(encoded), 60000)):
    part = OUT / f'validated-formatted-sources-v1.part{index:02d}.b64'
    part.write_text(encoded[start:start + 60000]); parts.append({'path': str(part), 'sha256': sha(part), 'bytes': part.stat().st_size})
transfer = {'schema': 'hepta.cell.validated-source-transfer.v1', 'path': str(export), 'sha256': sha(export),
            'bytes': export.stat().st_size, 'parts': parts, 'finalization_exit_code': value['exit_code']}
dump(OUT / 'VALIDATED_SOURCE_TRANSFER_V1.json', transfer)
print(json.dumps(transfer), flush=True)
raise SystemExit(value['exit_code'])
