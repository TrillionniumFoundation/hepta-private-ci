"""Seal passed native gates, exact source identities, and final mechanical delta."""
import base64
import difflib
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path('/home/qian-qi/hepta-reserved-memory-f0372')
SOURCE = ROOT / 'source'
BASE = '8663927d75e653dd1c329a25e9eed623b1a04b67'
OUT = ROOT / 'sealed'
lock = Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/runner.lock').open('a+b')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
OUT.mkdir(exist_ok=False)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def git(*args, env=None):
    return subprocess.check_output(['git', *args], cwd=SOURCE, env=env)

def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')

assert git('rev-parse', 'HEAD').decode().strip() == BASE
ready = json.loads(gzip.decompress((ROOT / 'ready-source.json.gz').read_bytes()))
ready_files = {f['path']: f for f in ready['files']}
ready_manifest = {p: {'sha256': f['sha256'], 'mode': f['mode']} for p, f in ready_files.items()}
gates = {}
for phase in ['check-v1', 'ready-fmt', 'ledger', 'agentd', 'fix', 'fmt']:
    folder = ROOT / ('gate-' + phase)
    q = json.loads((folder / 'result.json').read_text())
    assert q['stdout_sha256'] == sha((folder / 'stdout').read_bytes())
    assert q['stderr_sha256'] == sha((folder / 'stderr').read_bytes())
    gates[phase] = q
assert gates['check-v1']['exit_code'] == 101
for phase in ['ready-fmt', 'ledger', 'agentd', 'fix', 'fmt']:
    assert gates[phase]['exit_code'] == 0
for phase in ['ledger', 'agentd']:
    assert gates[phase]['source_unchanged']
    assert gates[phase]['files'] == ready_manifest
    assert gates[phase]['files_after'] == ready_manifest
assert gates['fix']['files'] == ready_manifest

final_files = []
changes = []
for path, original in sorted(ready_files.items()):
    data = (SOURCE / path).read_bytes()
    previous = base64.b64decode(original['content'])
    assert sha(previous) == original['sha256']
    assert not (SOURCE / path).is_symlink()
    if data != previous:
        changes.append({'path': path, 'before_sha256': sha(previous), 'after_sha256': sha(data),
                        'diff': ''.join(difflib.unified_diff(previous.decode().splitlines(True),
                                                          data.decode().splitlines(True),
                                                          fromfile='tested/' + path,
                                                          tofile='final/' + path))})
        assert path == 'codex-rs/hepta-learning-ledger/src/reserved_outcome_writer_tests.rs'
        assert previous.count(b'LearningLedger::from_snapshot(snapshot.clone())') == 1
        assert data == previous.replace(b'LearningLedger::from_snapshot(snapshot.clone())',
                                        b'LearningLedger::from_snapshot(snapshot)')
    final_files.append({'path': path, 'mode': (SOURCE / path).stat().st_mode & 0o777,
                        'sha256': sha(data), 'content': base64.b64encode(data).decode()})
assert len(changes) == 1
final_manifest = {f['path']: {'sha256': f['sha256'], 'mode': f['mode']} for f in final_files}
assert gates['fmt']['source_unchanged']
assert gates['fmt']['files'] == final_manifest
assert gates['fmt']['files_after'] == final_manifest

restoration = json.loads((ROOT / 'clippy-unrelated-restoration.json').read_text())
unrelated = ['codex-rs/hepta-bellman-operator/src/learned.rs',
             'codex-rs/hepta-agentd/src/cognitive_context.rs',
             'codex-rs/hepta-agentd/src/cell_split_owner_tests.rs']
for path in unrelated:
    assert (SOURCE / path).read_bytes() == git('show', 'HEAD:' + path)
names = set(git('diff', '--name-only', 'HEAD', '-z').decode().split('\0'))
names |= set(git('ls-files', '--others', '--exclude-standard', '-z').decode().split('\0'))
names.discard('')
assert names == set(ready_files), sorted(names.symmetric_difference(ready_files))
with tempfile.TemporaryDirectory() as directory:
    env = os.environ.copy()
    env['GIT_INDEX_FILE'] = str(Path(directory) / 'index')
    git('read-tree', BASE, env=env)
    git('add', '-f', '--', *sorted(names), env=env)
    final_tree = git('write-tree', env=env).decode().strip()
packet = {'base': BASE, 'expected_tree': final_tree, 'files': final_files}
packet_data = gzip.compress(json.dumps(packet, sort_keys=True).encode(), mtime=0)
(OUT / 'final-source.json.gz').write_bytes(packet_data)
write_json('final-source-manifest.json', {**{k: v for k, v in packet.items() if k != 'files'},
                                         'files': [{k: v for k, v in f.items() if k != 'content'} for f in final_files],
                                         'packet_sha256': sha(packet_data)})
write_json('tested-to-final.json', {'changes': changes, 'all_production_files_byte_identical': True,
                                   'test_assertions_and_inputs_unchanged': True,
                                   'tests_not_rerun_after_fix_fmt_per_AGENTS': True,
                                   'unrelated_clippy_edits_restored_to_head': unrelated})
summary = {'base': BASE, 'final_overlay_tree': final_tree, 'source_files': len(final_files),
           'ready_packet_sha256': sha((ROOT / 'ready-source.json.gz').read_bytes()),
           'final_packet_sha256': sha(packet_data),
           'gate_summary': {phase: {k: v for k, v in q.items() if k not in ['files', 'files_after']}
                            for phase, q in gates.items()},
           'tests': {'ledger_bellman': {'passed': 201, 'ignored': 1},
                     'agentd': {'passed': 20, 'ignored': 1}, 'passed_total': 221,
                     'ignored_total': 2, 'scope': 'specified packages and five Agentd integration targets'},
           'qualification_limits': ['fixtures are authored, not independent user usefulness',
                                    'not whole-workspace or cross-platform CI',
                                    'no production adoption or physical worker completion claim',
                                    'post-fit expiry is boundary enforcement, not preemption',
                                    'final one-line test clone cleanup was not rerun after required fix/fmt']}
write_json('qualification.json', summary)
entries = [p for p in OUT.iterdir() if p.is_file()]
entries += [ROOT / 'ready-source.json.gz', ROOT / 'source-packet.json.gz',
            ROOT / 'install.json', ROOT / 'clippy-unrelated-restoration.json']
for phase in gates:
    entries += [p for p in (ROOT / ('gate-' + phase)).iterdir() if p.is_file()]
archive = ROOT / 'native-qualification.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for p in sorted(entries):
        name = str(p.relative_to(ROOT))
        info = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        z.writestr(info, p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
print(json.dumps({'archive': str(archive), 'bytes': archive.stat().st_size,
                  'sha256': sha(archive.read_bytes()), 'members': len(entries),
                  'final_overlay_tree': final_tree, 'source_files': len(final_files),
                  'tested_to_final': changes, 'production_unchanged': True}), flush=True)
