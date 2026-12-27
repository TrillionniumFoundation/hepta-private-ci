"""Bounded create-only source preparation. No scientific imports or calls."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
import zipfile

PARENT = Path('/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1')
ROOT = PARENT / 'full_profile_v2'
PACKET = PARENT / 'SOURCE_PACKET_FULL_V2R1.original.json'
REQUEST = PARENT / 'PREPARATION_REQUEST_FULL_V2R1.original.json'
PACKET_SIZE = 644671
PACKET_SHA = '62e20f8ef9be98fe248d02aee8994d31a0e49e63968aaaae9e009cd0e7948fc6'
SOURCE_SHA = '3f70d9e082908ad0166e1dbcf7d3eca99f77945b3f8591fe6301348f0033328b'
EXECUTOR_SHA = '33c041094e064cdf2d3a68f0a3985433e9174ba3b3ae1b4039446a47fe5b3cf0'
PYTHON_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
KEY = 'ndu-actor72-hard-full-source-v2r1-29c216-20261226'
START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))


def deadline():
    if time.monotonic() - START > 60:
        raise TimeoutError('Source-only metadata cooperative deadline')


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode()


def read_regular(path, cap):
    path = Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Absolute nonsymlink source-only path required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError('Bounded single-link regular source-only file required')
        chunks = []
        total = 0
        while True:
            b = os.read(fd, min(65536, cap + 1 - total))
            if not b:
                break
            total += len(b)
            if total > cap:
                raise ValueError('Source-only read cap exceeded')
            chunks.append(b)
        after = os.fstat(fd)
        keys = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        if any(getattr(before, k) != getattr(after, k) for k in keys):
            raise ValueError('Source-only file changed during full read')
        data = b''.join(chunks)
        if len(data) != before.st_size:
            raise ValueError('Source-only complete EOF read required')
        return data
    finally:
        os.close(fd)


def keep(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if any(p.is_symlink() for p in (path.parent, *path.parent.parents)):
        raise ValueError('Create-only parent cannot be a symlink')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(data):
            n = os.write(fd, data[offset:])
            if n <= 0:
                raise OSError('No metadata write progress')
            offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    if read_regular(path, max(len(data), 1)) != data:
        raise OSError('Source-only exact readback mismatch')
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return pin(data)


def validate_relative(name):
    p = Path(name)
    if (not name or p.is_absolute() or '..' in p.parts or '.' in p.parts
            or p.as_posix() != name or '\\' in name):
        raise ValueError('Canonical bounded member path')


script = read_regular(Path(__file__), 65536)
if len(sys.argv) != 2 or pin(script)['sha256'] != sys.argv[1]:
    raise ValueError('Actual source-preparation script identity')
request_raw = read_regular(REQUEST, 65536)
request = json.loads(request_raw)
expected_request = {
    'host': 'rog', 'executable': '/usr/bin/python3.14',
    'args': ['-I', '-S', '-B', str(Path(__file__)), pin(script)['sha256']],
    'cwd': str(PARENT), 'idempotency_key': KEY, 'timeout_seconds': 90,
    'cpu_quota_percent': 100, 'memory_max_bytes': 512 << 20, 'nice': 15,
}
if request != expected_request:
    raise ValueError('Exact persisted normal metadata request')
packet_raw = read_regular(PACKET, 1 << 20)
if pin(packet_raw) != {'bytes': PACKET_SIZE, 'sha256': PACKET_SHA}:
    raise ValueError('Original full r1 source packet identity')
packet = json.loads(packet_raw)
if (packet.get('remote_root') != str(ROOT)
        or packet.get('source_manifest_sha256') != SOURCE_SHA
        or packet.get('executor_manifest_sha256') != EXECUTOR_SHA
        or packet.get('accounting_revision') != 'r1'
        or packet.get('new_scientific_runs') != 0
        or packet.get('execution_authorization_present') is not False):
    raise ValueError('Frozen source-only r1 metadata contract')
if any(p.is_symlink() for p in (ROOT, *ROOT.parents)) or ROOT.exists():
    raise FileExistsError('New root must be absent; do not overwrite unknown preparation')
vfs = os.statvfs(PARENT)
if vfs.f_bavail * vfs.f_frsize < 16 << 20:
    raise OSError('Need bounded metadata space; no scientific admission attempted')
ROOT.mkdir(mode=0o700)
prep = ROOT / 'preparation_full_v2r1'
prep.mkdir()
retained = {}
for name, data in (('SOURCE_PACKET.original.json', packet_raw),
                   ('PREPARE_FULL_V2R1.original.py', script),
                   ('NORMAL_REQUEST.original.json', request_raw)):
    retained['preparation_full_v2r1/' + name] = keep(prep / name, data)
status = 'FAILED'
error = None
observed = {}
after = {}
python = []
environment = None
try:
    environment = {'executable': sys.executable, 'version': sys.version,
        'isolated': sys.flags.isolated, 'no_site': sys.flags.no_site,
        'dont_write_bytecode': sys.flags.dont_write_bytecode,
        'interpreter': pin(read_regular(Path('/usr/bin/python3.14'), 16 << 20))}
    if environment['interpreter']['sha256'] != PYTHON_SHA:
        raise ValueError('Frozen ROG Python interpreter metadata differs')
    for group, key, manifest, expected_sha, expected_count in (
            ('source', 'science_files', 'SOURCE_MANIFEST.json', SOURCE_SHA, 59),
            ('execution', 'executor_files', 'EXECUTOR_MANIFEST.json', EXECUTOR_SHA, 5)):
        files = packet[key]
        if len(files) != expected_count:
            raise ValueError('Complete fixed source group count')
        mfraw = files[manifest].encode()
        if pin(mfraw)['sha256'] != expected_sha:
            raise ValueError('Frozen source group manifest identity')
        mf = json.loads(mfraw)
        if set(files) != set(mf['files']) | {manifest}:
            raise ValueError('Complete exact source group membership')
        for name in sorted(files):
            deadline()
            validate_relative(name)
            data = files[name].encode()
            if len(data) > 1 << 20 or (name != manifest and pin(data) != mf['files'][name]):
                raise ValueError('Source member bound or manifest mismatch')
            rel = group + '/' + name
            observed[rel] = keep(ROOT / rel, data)
    if len(packet['templates']) != 5:
        raise ValueError('Exactly five unapproved future-science templates')
    for name in sorted(packet['templates']):
        deadline()
        validate_relative(name)
        data = packet['templates'][name].encode()
        if len(data) > 65536:
            raise ValueError('Bounded source-only template')
        rel = 'templates/' + name
        observed[rel] = keep(ROOT / rel, data)
    retained['preparation_full_v2r1/SOURCE_BEFORE.json'] = keep(prep / 'SOURCE_BEFORE.json', encoded(observed))
    for rel in sorted(observed):
        deadline()
        data = read_regular(ROOT / rel, 1 << 20)
        after[rel] = pin(data)
        if after[rel] != observed[rel]:
            raise ValueError('Mirrored source identity changed')
        if rel.endswith('.py'):
            ast.parse(data, filename=str(ROOT / rel))
            compile(data, str(ROOT / rel), 'exec', dont_inherit=True)
            python.append(rel)
    if len(observed) != 69 or len(python) != 53:
        raise ValueError('Fixed 64 source/executor plus five templates / 53 Python matrix')
    status = 'PASSED'
except BaseException as exc:
    error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
finally:
    retained['preparation_full_v2r1/SOURCE_AFTER.json'] = keep(prep / 'SOURCE_AFTER.json', encoded(after))
    report = {'schema': 'ndu.actor72.full-source-static.v2r1', 'status': status, 'error': error,
        'root': str(ROOT), 'packet': pin(packet_raw), 'source_manifest_sha256': SOURCE_SHA,
        'executor_manifest_sha256': EXECUTOR_SHA, 'source_members': observed,
        'source_after': after, 'python_AST_compile_only': python, 'environment': environment,
        'normal_job_id': os.environ.get('HEPTA_RUNTIME_JOB_ID'),
        'normal_request': pin(request_raw), 'preparation_script': pin(script),
        'candidate_imports': 0, 'new_scientific_calls': 0, 'target_reads': 0,
        'scientific_authorization_present': False, 'elapsed_seconds': time.monotonic() - START}
    retained['preparation_full_v2r1/STATIC_REPORT.json'] = keep(prep / 'STATIC_REPORT.json', encoded(report))
    complete = dict(observed)
    complete.update(retained)
    archive = prep / 'SOURCE_STATIC.original.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for rel in sorted(complete):
            data = read_regular(ROOT / rel, 2 << 20)
            if pin(data) != complete[rel]:
                raise ValueError('Static archive requires complete retained exact members')
            z.writestr(rel, data)
    afd = os.open(archive, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(afd)
    finally:
        os.close(afd)
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist()) != len(complete) or set(z.namelist()) != set(complete):
            raise ValueError('Static archive member set differs')
        for info in z.infolist():
            with z.open(info) as f:
                data = f.read((2 << 20) + 1)
                if len(data) > 2 << 20 or f.read(1):
                    raise ValueError('Static archive full EOF bound')
            if pin(data) != complete[info.filename]:
                raise ValueError('Static archive full SHA/CRC readback mismatch')
    archive_pin = pin(read_regular(archive, 4 << 20))
    handoff = {'schema': 'ndu.actor72.full-static-handoff.v2r1', 'status': status,
        'root': str(ROOT), 'packet': pin(packet_raw),
        'source_manifest_sha256': SOURCE_SHA, 'executor_manifest_sha256': EXECUTOR_SHA,
        'report': {'path': str(prep / 'STATIC_REPORT.json'), **retained['preparation_full_v2r1/STATIC_REPORT.json']},
        'archive': {'path': str(archive), **archive_pin, 'members': len(complete), 'full_SHA_CRC_EOF_verified': True},
        'source_files': len(observed), 'python_AST_compile_only': len(python),
        'candidate_imports': 0, 'new_scientific_calls': 0, 'target_reads': 0,
        'actual_start_status_and_streams_are_separate_normal_originals': True, 'error': error}
    keep(prep / 'STATIC_HANDOFF.json', encoded(handoff))
    print(json.dumps(handoff, sort_keys=True))
if status != 'PASSED':
    raise SystemExit(1)
