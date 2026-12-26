"""Archive completed synthetic-provider attempts without private key contents.

This reads existing artifacts only. It never invokes an owner, model, compiler,
training operation, recovery entry, or the authority clock. A post-run binary
hash is expressly not a substitute for an artifact identity recorded at launch.
"""

import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import tarfile


ROOT = Path('/home/qian-qi/hepta-operator-runtime-stage02-dcd208d0bfcd')
SOURCE = ROOT / 'source'
OUTPUT = ROOT / 'publication_01'
TARGET = Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1')
LOCK = TARGET.parent / 'runner.lock'


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def read_metadata(path, relative):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise RuntimeError(f'not a regular file: {relative}')
        digest = hashlib.sha256()
        blob = hashlib.sha1(b'blob ' + str(before.st_size).encode() + b'\0')
        length = 0
        while block := os.read(fd, 1024 * 1024):
            digest.update(block)
            blob.update(block)
            length += len(block)
        after = os.fstat(fd)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_mtime_ns', 'st_ctime_ns')
        if length != before.st_size or any(getattr(before, k) != getattr(after, k) for k in fields):
            raise RuntimeError(f'file changed while hashing: {relative}')
        return {'path': relative, 'bytes': length, 'sha256': digest.hexdigest(),
                'git_blob': blob.hexdigest(), 'mode': oct(before.st_mode & 0o777),
                'mtime_ns': before.st_mtime_ns, 'device': before.st_dev, 'inode': before.st_ino}
    finally:
        os.close(fd)


def save(name, value):
    data = (json.dumps(value, indent=2) + '\n').encode()
    with (OUTPUT / name).open('xb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


attempts = sorted(p for p in ROOT.glob('attempt_*') if p.is_dir())
if not attempts or any(not (p / 'SUMMARY.json').is_file() for p in attempts):
    raise RuntimeError('all original attempts must have terminal summaries before export')
summaries = {p.name: json.loads((p / 'SUMMARY.json').read_text()) for p in attempts}
if any('exit_code' not in value or not value.get('ended_utc') for value in summaries.values()):
    raise RuntimeError('incomplete original summary')
overlays = sorted(p for p in ROOT.glob('overlay_*') if p.is_dir() and (p / 'OVERLAY_MANIFEST.json').is_file())
if not overlays:
    raise RuntimeError('no retained overlay manifest')
manifest_path = overlays[-1] / 'OVERLAY_MANIFEST.json'
manifest = json.loads(manifest_path.read_text())
OUTPUT.mkdir(mode=0o700, exist_ok=False)

entries = {}
excluded = []


def add(path, relative=None):
    relative = relative or str(path.relative_to(ROOT))
    if relative in entries:
        return
    info = path.lstat()
    if stat.S_ISDIR(info.st_mode):
        return
    if not stat.S_ISREG(info.st_mode):
        excluded.append({'path': relative, 'reason': 'non-regular artifact', 'archive_content_permitted': False})
        return
    item = read_metadata(path, relative)
    if path.suffix == '.key' or path.name == 'auth.json':
        item.update(reason='private signing key or account store', archive_content_permitted=False)
        excluded.append(item)
        return
    entries[relative] = (path, item)


for directory in attempts + overlays:
    for path in sorted(directory.rglob('*')):
        add(path)
materialization = ROOT / 'materialize_01'
if materialization.is_dir():
    for path in sorted(materialization.rglob('*')):
        add(path)
for pattern in ['NATIVE_RUNNER_*.py', 'EXPORT_NATIVE_QUALIFICATION*.py',
                'QUALIFICATION_*.json', 'SCOPE_REPAIR_*.json', 'CACHE*.json',
                'PARENT_SOURCE_PROJECTION.json', 'public-frozen-task-inputs.json',
                'OVERLAY_*_PACK.json', 'COMMON_COMPOSITION_REVIEW.json',
                'MATERIALIZATION*.json', 'MATERIALIZE*.json']:
    for path in sorted(ROOT.glob(pattern)):
        add(path)

extra_sources = {'codex-rs/Cargo.lock', 'MODULE.bazel.lock',
    'codex-rs/hepta-neuron/src/lib.rs',
    'codex-rs/hepta-neuron/src/cell_head_source_set_training.rs',
    'codex-rs/hepta-neuron/src/cell_head_source_set_training_codec.rs',
    'codex-rs/hepta-neuron/src/cell_head_source_set_training_route.rs'}
source_paths = sorted({item['path'] for item in manifest['files']} | extra_sources)
sources = []
for relative in source_paths:
    path = SOURCE / relative
    item = read_metadata(path, relative)
    sources.append(item)
    add(path, 'source/' + relative)

# Do not wait on a compiler owner. This only observes retained products and
# dependency metadata, and the record explicitly identifies the observation time.
artifact_binding = {'scope': 'post-run observation, not an as-run attestation',
                    'started_utc': utc(), 'artifacts': [], 'dependency_files': []}
lockfd = os.open(LOCK, os.O_RDONLY | os.O_NOFOLLOW)
locked = False
try:
    lockstat = os.fstat(lockfd)
    if (lockstat.st_dev, lockstat.st_ino) != (2050, 55876396) or not stat.S_ISREG(lockstat.st_mode):
        raise RuntimeError('original shared Rust lock identity differs')
    try:
        fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locked = True
    except BlockingIOError:
        artifact_binding['status'] = 'busy; no shared target read performed'
    if locked:
        artifact_binding['status'] = 'observed under original exclusive cache lock'
        paths = {TARGET / 'debug/codex', TARGET / 'debug/hepta-operator-self-imitation'}
        for pattern in ['native_operator_binary-*', 'native_operator_training-*',
                        'libcodex_hepta_neuron-*.rlib', 'codex_hepta_neuron-*.d']:
            paths.update((TARGET / 'debug/deps').glob(pattern))
        for path in sorted(paths):
            if not path.is_file() or path.is_symlink():
                continue
            item = read_metadata(path, str(path))
            if path.suffix == '.d':
                content = path.read_text()
                item['contains_cold_route'] = 'cell_head_source_set_training_route.rs' in content
                artifact_binding['dependency_files'].append(item)
                add(path, 'post_run_dep_info/' + path.name)
            elif path.suffix == '.rlib' or os.access(path, os.X_OK):
                artifact_binding['artifacts'].append(item)
finally:
    if locked:
        fcntl.flock(lockfd, fcntl.LOCK_UN)
    os.close(lockfd)
artifact_binding['ended_utc'] = utc()

save('SOURCE_MANIFEST.json', {'original_overlay_manifest': str(manifest_path.relative_to(ROOT)),
     'files': sources, 'contains_account_credentials': False})
save('EXPORT_EXCLUSIONS.json', excluded)
save('POST_RUN_ARTIFACT_BINDING.json', artifact_binding)
save('ATTEMPT_TERMINAL_SUMMARIES.json', summaries)
save('ARCHIVE_CONTENTS.json', {
    'scope': 'synthetic-provider qualification only; no real-user raw trace',
    'entries': [item for _, item in entries.values()],
    'excluded_files': len(excluded), 'private_key_contents_exported': False,
    'all_native_attempts_retained': True, 'tests_or_provider_called_by_export': False})
generated = ['SOURCE_MANIFEST.json', 'EXPORT_EXCLUSIONS.json', 'POST_RUN_ARTIFACT_BINDING.json',
             'ATTEMPT_TERMINAL_SUMMARIES.json', 'ARCHIVE_CONTENTS.json']
archive = OUTPUT / 'native-qualification.tar.xz'
with tarfile.open(archive, 'x:xz', preset=3) as handle:
    for relative, (path, _) in entries.items():
        handle.add(path, arcname=relative, recursive=False)
    for name in generated:
        handle.add(OUTPUT / name, arcname=name, recursive=False)
with tarfile.open(archive, 'r:xz') as handle:
    names = handle.getnames()
    if len(names) != len(set(names)):
        raise RuntimeError('duplicate archive member')
    for member in handle.getmembers():
        if not member.isfile() or Path(member.name).suffix == '.key' or Path(member.name).name == 'auth.json':
            raise RuntimeError('private or non-regular archive member')
        if member.name in entries:
            data = handle.extractfile(member).read()
            expected = entries[member.name][1]
            if len(data) != expected['bytes'] or hashlib.sha256(data).hexdigest() != expected['sha256']:
                raise RuntimeError(f'archive bytes differ from source observation: {member.name}')
seal = read_metadata(archive, archive.name)
save('ARCHIVE_SEAL.json', seal)
directory = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(directory)
finally:
    os.close(directory)
print(json.dumps({'output': str(OUTPUT), 'source_files': len(sources), 'archive_entries': len(names),
                  'exclusions': len(excluded), 'archive': seal,
                  'original_attempts': list(summaries), 'all_passed': False}))
