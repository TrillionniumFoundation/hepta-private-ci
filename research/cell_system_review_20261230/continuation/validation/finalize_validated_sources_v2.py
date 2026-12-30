"""Complete the real just fmt interface; preserve V1 failure and unrelated lint edits."""
import base64
import difflib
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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('wb') as stream:
        stream.write((json.dumps(value, indent=2) + '\n').encode())
        stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


assert not (OUT / 'FINALIZE_STARTED_V2.json').exists()
prior = json.loads((OUT / 'FINALIZE_RESULT_V1.json').read_text())
assert [(p['label'], p['exit_code']) for p in prior['phases']] == [('fix', 0), ('fmt', 2)]
restore = json.loads((OUT / 'scope_restore_source_v2.json').read_text())
assert prior['additional_changed_paths'] == [restore['path']]
assert all(sha(SOURCE / n) == r['sha256'] for n, r in prior['post_format_sources'].items())
assert all(sha(SOURCE / n) == d for n, d in prior['baseline_sha256'].items())
path = SOURCE / restore['path']; modified = path.read_bytes()
assert hashlib.sha256(modified).hexdigest() == 'd7d236334629b59b0cb26746fee8ec8aafe933cc0e5383982f5038304b0842df'
original = base64.b64decode(restore['base64'], validate=True)
assert hashlib.sha256(original).hexdigest() == '1df528acb7dc1cae1c7dec872ab641df907691f6433aba0f9e59aa0e60e48576'
audit = OUT / 'scope-restoration-v2'; audit.mkdir()
(audit / 'compaction_checkpoint_host.clippy.rs').write_bytes(modified)
(audit / 'compaction_checkpoint_host.original.rs').write_bytes(original)
patch = ''.join(difflib.unified_diff(original.decode().splitlines(True), modified.decode().splitlines(True),
                                   fromfile='original', tofile='automatic-clippy'))
assert hashlib.sha256(patch.encode()).hexdigest() == restore['expected_patch_sha256']
(audit / 'automatic-clippy.diff').write_text(patch)
path.write_bytes(original)
before = {str(p.relative_to(SOURCE)): sha(p) for p in (SOURCE / 'codex-rs').rglob('*.rs') if p.is_file()}
value = {'schema': 'hepta.cell.validated-source-finalization.v2', 'started_unix': time.time(),
         'previous_failed_finalization_sha256': sha(OUT / 'FINALIZE_RESULT_V1.json'),
         'validation_result_sha256': prior['validation_result_sha256'],
         'validation_archive_sha256': prior['validation_archive_sha256'],
         'pre_format_sources': prior['pre_format_sources'], 'baseline_sha256': prior['baseline_sha256'],
         'scope_restoration': {'path': restore['path'], 'automatic_sha256': hashlib.sha256(modified).hexdigest(),
                               'original_sha256': hashlib.sha256(original).hexdigest(), 'diff_sha256': sha(audit / 'automatic-clippy.diff')},
         'tests_rerun_after_fix_or_fmt': False, 'phases': [prior['phases'][0]]}
dump(OUT / 'FINALIZE_STARTED_V2.json', value)
env = os.environ.copy(); env.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',
    RUSTUP_TOOLCHAIN='1.96.0', CARGO_HOME=str(ROOT / 'cargo-home'), CARGO_TARGET_DIR=str(ROOT / 'build-target'),
    CARGO_BUILD_JOBS='1', TMPDIR='/var/tmp/hepta-0a2c')
command = ['/home/qian-qi/.cargo/bin/just', 'fmt']; log = OUT / 'finalize-v2-fmt.log'; started = time.time()
print(json.dumps({'phase': 'fmt', 'state': 'started'}), flush=True)
with log.open('wb') as stream:
    code = subprocess.run(command, cwd=SOURCE / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT).returncode
value['phases'].append({'label': 'fmt', 'command': command, 'exit_code': code, 'elapsed_seconds': time.time() - started,
                        'log_sha256': sha(log), 'log_bytes': log.stat().st_size})
after = {str(p.relative_to(SOURCE)): sha(p) for p in (SOURCE / 'codex-rs').rglob('*.rs') if p.is_file()}
changed = {n for n in before if before[n] != after.get(n)}
extra = sorted(changed - set(prior['pre_format_sources']))
names = sorted(set(prior['pre_format_sources']) | set(extra))
value.update(completed_unix=time.time(), additional_changed_paths=extra,
             post_format_sources={n: {'sha256': sha(SOURCE / n), 'bytes': (SOURCE / n).stat().st_size} for n in names},
             baseline_unchanged=all(sha(SOURCE / n) == d for n, d in prior['baseline_sha256'].items()),
             restored_baseline_unchanged=sha(path) == hashlib.sha256(original).hexdigest())
value['exit_code'] = 0 if code == 0 and value['baseline_unchanged'] and value['restored_baseline_unchanged'] and not extra else 1
dump(OUT / 'FINALIZE_RESULT_V2.json', value)
export = OUT / 'validated-formatted-sources-v2.zip'
with zipfile.ZipFile(export, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
    for name in names: archive.write(SOURCE / name, 'sources/' + name)
    for name in ['FINALIZE_STARTED_V1.json', 'FINALIZE_RESULT_V1.json', 'FINALIZE_STARTED_V2.json', 'FINALIZE_RESULT_V2.json',
                 'finalize-v1-fix.log', 'finalize-v1-fmt.log', 'finalize-v2-fmt.log', 'SERIAL_RESULT_V3.json',
                 'QUOTA_RECHECK_RESULT_V4.json', 'TMP_RESOURCE_OBSERVATION_V3.json', 'original-profile-validation-v3-v4.zip']:
        archive.write(OUT / name, 'evidence/' + name)
    for p in audit.iterdir(): archive.write(p, 'evidence/scope-restoration-v2/' + p.name)
encoded = base64.b64encode(export.read_bytes()).decode(); parts = []
for index, start in enumerate(range(0, len(encoded), 60000)):
    part = OUT / f'validated-formatted-sources-v2.part{index:02d}.b64'; part.write_text(encoded[start:start + 60000])
    parts.append({'path': str(part), 'sha256': sha(part), 'bytes': part.stat().st_size})
transfer = {'schema': 'hepta.cell.validated-source-transfer.v2', 'path': str(export), 'sha256': sha(export),
            'bytes': export.stat().st_size, 'parts': parts, 'finalization_exit_code': value['exit_code']}
dump(OUT / 'VALIDATED_SOURCE_TRANSFER_V2.json', transfer); print(json.dumps(transfer), flush=True)
raise SystemExit(value['exit_code'])
