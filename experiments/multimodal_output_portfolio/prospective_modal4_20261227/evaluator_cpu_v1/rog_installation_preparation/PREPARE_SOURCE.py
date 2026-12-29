"""Create-only N7 CPU-port source installation; stdlib, AST and byte checks only."""
import ast
import base64
import gzip
import hashlib
import io
import json
import os
import platform
import re
import resource
import stat
import sys
import time
import traceback
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1')
PACKET_SHA = 'ac00d81ff6556cc1a2482905bfd4cd4b1f8c9cc92b6461f024a9bfb5083a4e5d'
PACKET_BYTES = 1690697
GZIP_SHA = 'ec8d8fd4a8cbf39a0d5589c6689b64fe06d96e699a05f19185b70293ad493244'
GZIP_BYTES = 448238
SOURCE_SHA = 'd7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a'
EXECUTOR_SHA = '1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505'
PUBLICATION = 'bede995ea361e9920a2cc174345df42153e079d9'
resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
started = time.monotonic()
job = os.environ.get('HEPTA_RUNTIME_JOB_ID')
if not isinstance(job, str) or re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job) is None:
    raise RuntimeError('Original normal runtime job identity required')

def check(condition, message):
    if not condition:
        raise RuntimeError(message)

def bounded():
    check(time.monotonic() - started <= 150.0, 'Source preparation cooperative wall limit')

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def pairs(items):
    result = {}
    for key, value in items:
        check(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def read_file(path, maximum):
    bounded()
    check(all(not p.is_symlink() for p in (path, *path.parents)), 'Symlink forbidden')
    with path.open('rb') as f:
        before = os.fstat(f.fileno())
        check(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'Regular single-link file required')
        check(before.st_uid == os.geteuid() and before.st_size <= maximum, 'File ownership/size')
        raw = f.read(maximum + 1)
        after = os.fstat(f.fileno())
    check(token(before) == token(after) and len(raw) == before.st_size, 'File changed or bounded read incomplete')
    return raw

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write_file(path, raw):
    bounded()
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    check(read_file(path, len(raw)) == raw, 'Complete post-write bytes differ')
    return pin(raw)

def relative(name):
    check(isinstance(name, str) and '\\' not in name and '\x00' not in name, 'Unsafe source name')
    p = PurePosixPath(name)
    check(not p.is_absolute() and str(p) == name and all(x not in ('', '.', '..') for x in name.split('/')), 'Noncanonical source name')
    check(len(p.parts) <= 12 and p.parts[0] in ('frozen_source', 'execution'), 'Source namespace')
    return p

wire_raw = sys.stdin.buffer.read((1 << 20) + 1)
check(len(wire_raw) <= 1 << 20, 'Input exceeds normal stdin cap')
wire = parse(wire_raw)
check(set(wire) == {'schema', 'source_packet_gzip_base64', 'preparer_original_utf8', 'preparer_sha256'}, 'Wire keys')
check(wire['schema'] == 'ndu.n7.cpu.source-install-wire.v1', 'Wire schema')
preparer = wire['preparer_original_utf8'].encode('utf-8')
check(len(preparer) < 32 << 10 and pin(preparer)['sha256'] == wire['preparer_sha256'], 'Preparer source identity')
packed = base64.b64decode(wire['source_packet_gzip_base64'], validate=True)
check(pin(packed) == {'bytes': GZIP_BYTES, 'sha256': GZIP_SHA}, 'Compressed packet identity')
with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:
    raw = f.read(PACKET_BYTES + 1)
    check(f.read(1) == b'', 'Source packet compressed EOF')
check(pin(raw) == {'bytes': PACKET_BYTES, 'sha256': PACKET_SHA}, 'Source packet identity')
packet = parse(raw)
check(packet['schema'] == 'ndu.n7.cpu.source-install-packet.v1' and packet['root'] == str(ROOT), 'Packet scope')
check(packet['publication_commit'] == PUBLICATION, 'Immutable source publication')
files = packet['files']
check(type(files) is dict and len(files) == 167, 'Exactly 167 source/executor originals')
expected_names = set()
for scope, manifest_name, expected_sha, count in (
    ('frozen_source', 'SOURCE_MANIFEST.json', SOURCE_SHA, 162),
    ('execution', 'EXECUTOR_MANIFEST.json', EXECUTOR_SHA, 3),
):
    name = scope + '/' + manifest_name
    body = files[name]['original_utf8'].encode('utf-8')
    check(hashlib.sha256(body).hexdigest() == expected_sha, 'Original manifest identity')
    manifest = parse(body)
    check(len(manifest['files']) == count, 'Manifest member count')
    expected_names.add(name)
    for suffix, expected in manifest['files'].items():
        full = scope + '/' + suffix
        relative(full)
        check(full not in expected_names, 'Duplicate manifest member')
        expected_names.add(full)
        member = files[full]
        check({'bytes': member['bytes'], 'sha256': member['sha256']} == expected, 'Member manifest pin')
check(set(files) == expected_names, 'Exact source namespace')
source_bytes = 0
for name, item in files.items():
    relative(name)
    body = item['original_utf8'].encode('utf-8')
    check(pin(body) == {'bytes': item['bytes'], 'sha256': item['sha256']}, 'Packet member bytes')
    check(len(body) <= 1 << 20, 'Single source file cap')
    source_bytes += len(body)
check(source_bytes <= 4 << 20, 'Aggregate source byte cap')

# The unchanged CPU lock intentionally refers to these exact ROG mirror paths.
# No package, model, observation, target or candidate is opened here.
mirror = []
check(len(packet['mirror_required']) == 10, 'Ten prerequisite metadata originals')
for item in packet['mirror_required']:
    path = Path(item['destination'])
    check(str(path).startswith('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1/'), 'Mirror namespace')
    body = read_file(path, item['bytes'])
    check(pin(body) == {'bytes': item['bytes'], 'sha256': item['sha256']}, 'Mirror must close before installation')
    mirror.append({'path': str(path), **pin(body), 'full_bytes_read': True})

check(all(not p.is_symlink() for p in (ROOT, *ROOT.parents)), 'Root/ancestor symlink')
check(ROOT.parent.is_dir() and ROOT.parent.stat().st_uid == os.geteuid(), 'Existing owned installation parent')
ROOT.mkdir(mode=0o700, exist_ok=False)
sync_dir(ROOT.parent)
out = ROOT / 'source_preparation_v1'
out.mkdir(mode=0o700, exist_ok=False)
sync_dir(ROOT)
completed = []
source_after = {}
archive_pin = None
try:
    intent = {
        'schema': 'ndu.n7.cpu.source-install-intent.v1', 'normal_job': job,
        'publication_commit': PUBLICATION, 'source_manifest_sha256': SOURCE_SHA,
        'executor_manifest_sha256': EXECUTOR_SHA, 'source_packet': pin(raw),
        'mirror_prerequisites': mirror, 'create_only': True,
        'caps': {'normal_seconds': 180, 'cooperative_seconds': 150, 'CPU_soft_hard_seconds': [90, 100],
                 'address_space_bytes': 512 << 20, 'source_bytes': 4 << 20, 'archive_bytes': 8 << 20},
        'candidate_imports': 0, 'models_windows_media_targets': 0,
        'prepare_public_plan_executed': False, 'ROG_scientific_environment_changed': False,
    }
    write_file(out / 'INTENT.json', canonical(intent))
    write_file(out / 'PREPARER.original.py', preparer)
    write_file(out / 'SOURCE_PACKET.original.json', raw)
    directories = {ROOT, out}
    for name in sorted(files):
        path = ROOT / name
        for parent in reversed(path.parents):
            if parent == ROOT or ROOT in parent.parents:
                if not parent.exists():
                    parent.mkdir(mode=0o700, exist_ok=False)
                check(parent.is_dir() and not parent.is_symlink() and parent.stat().st_uid == os.geteuid(), 'Owned source directory')
                directories.add(parent)
        item = files[name]
        body = item['original_utf8'].encode('utf-8')
        write_file(path, body)
        completed.append(name)
    for path in sorted(directories, key=lambda p: len(p.parts), reverse=True):
        sync_dir(path)
    python_names = []
    original_readback = {}
    for name in sorted(files):
        item = files[name]
        body = read_file(ROOT / name, item['bytes'])
        check(pin(body) == {'bytes': item['bytes'], 'sha256': item['sha256']}, 'Final source readback')
        source_after[name] = pin(body)
        original_readback[name] = {**pin(body), 'original_utf8': body.decode('utf-8')}
        if name.endswith('.py'):
            tree = ast.parse(body, filename=str(ROOT / name))
            compile(tree, str(ROOT / name), 'exec', dont_inherit=True)
            python_names.append(name)
    check(len(python_names) == 123, 'Exactly 123 Python AST/compile checks')
    check(sum(x.startswith('frozen_source/') for x in python_names) == 121, 'Source AST count')
    check(sum(x.startswith('execution/') for x in python_names) == 2, 'Executor AST count')
    readback = canonical({'schema': 'ndu.n7.cpu.installed-source-readback.v1', 'normal_job': job,
                          'publication_commit': PUBLICATION, 'files': original_readback})
    packed_readback = gzip.compress(readback, compresslevel=6, mtime=0)
    check(len(readback) <= 2 << 20 and len(packed_readback) <= 512 << 10, 'Readback envelope bounds')
    readback_pin = write_file(out / 'SOURCE_READBACK.json.gz', packed_readback)
    write_file(out / 'SOURCE_AFTER.json', canonical(source_after))
    report = {
        'schema': 'ndu.n7.cpu.source-static-result.v1', 'source_installation_passed': True,
        'normal_job': job, 'source_manifest_sha256': SOURCE_SHA, 'executor_manifest_sha256': EXECUTOR_SHA,
        'source_files': 163, 'executor_files': 4, 'source_bytes': source_bytes,
        'python_AST_compile_only': 123, 'source_AST_only': 121, 'executor_AST_only': 2,
        'python': {'version': platform.python_version(), 'executable': sys.executable},
        'python_members': python_names, 'readback': readback_pin, 'readback_uncompressed': pin(readback),
        'candidate_imports': 0, 'scientific_calls': 0, 'prepare_public_plan_executed': False,
        'ROG_scientific_environment_changed': False,
    }
    write_file(out / 'STATIC_REPORT.json', canonical(report))
    archive_members = sorted(files) + ['source_preparation_v1/' + n for n in (
        'INTENT.json', 'PREPARER.original.py', 'SOURCE_PACKET.original.json',
        'SOURCE_READBACK.json.gz', 'SOURCE_AFTER.json', 'STATIC_REPORT.json')]
    member_pins = {name: pin(read_file(ROOT / name, 4 << 20)) for name in archive_members}
    write_file(out / 'FILE_MANIFEST.json', canonical({'schema': 'ndu.source-archive-members.v1', 'files': member_pins}))
    archive_members.append('source_preparation_v1/FILE_MANIFEST.json')
    member_pins[archive_members[-1]] = pin(read_file(ROOT / archive_members[-1], 1 << 20))
    archive = out / 'SOURCE_PREPARATION.original.zip'
    with archive.open('xb') as target:
        with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
            for name in archive_members:
                bounded()
                z.write(ROOT / name, arcname=name)
        target.flush()
        os.fsync(target.fileno())
    sync_dir(out)
    archive_raw = read_file(archive, 8 << 20)
    archive_pin = pin(archive_raw)
    with zipfile.ZipFile(archive, 'r') as z:
        check(z.namelist() == archive_members, 'Complete archive member order/count')
        check(len(archive_members) == len(set(archive_members)) == 174, 'Archive exact member count')
        for name in archive_members:
            bounded()
            digest = hashlib.sha256()
            size = 0
            with z.open(name, 'r') as f:
                while True:
                    block = f.read(1 << 16)
                    if not block:
                        break
                    digest.update(block)
                    size += len(block)
                    check(size <= member_pins[name]['bytes'], 'Archive oversized member')
                check(f.read(1) == b'', 'Archive member EOF')
            check({'bytes': size, 'sha256': digest.hexdigest()} == member_pins[name], 'Archive member full SHA/CRC/EOF')
    check(pin(read_file(archive, 8 << 20)) == archive_pin, 'Archive stable whole identity')
    receipt = {'schema': 'ndu.n7.cpu.source-archive-receipt.v1', 'passed': True,
               'archive': {'path': str(archive), **archive_pin}, 'members': len(archive_members),
               'complete_member_SHA_CRC_EOF': True, 'file_manifest': pin(read_file(out / 'FILE_MANIFEST.json', 1 << 20))}
    write_file(out / 'ARCHIVE_RECEIPT.json', canonical(receipt))
    usage = resource.getrusage(resource.RUSAGE_SELF)
    process = {'schema': 'ndu.n7.cpu.source-prepare-process.v1', 'normal_job': job, 'passed': True,
               'wall_seconds': time.monotonic() - started, 'CPU_user_seconds': usage.ru_utime,
               'CPU_system_seconds': usage.ru_stime, 'max_RSS_KiB': usage.ru_maxrss,
               'installed_files': len(completed), 'python_AST_compile_only': len(python_names),
               'archive': archive_pin, 'candidate_imports': 0, 'scientific_calls': 0}
    write_file(out / 'PROCESS.json', canonical(process))
    sync_dir(out)
    print(json.dumps({'passed': True, 'normal_job': job, 'process': process, 'archive_receipt': receipt,
                      'readback': readback_pin, 'readback_uncompressed': pin(readback),
                      'source_readback_gzip_base64': base64.b64encode(packed_readback).decode('ascii')},
                     sort_keys=True, separators=(',', ':')), flush=True)
except BaseException as exc:
    failure = {'schema': 'ndu.n7.cpu.source-prepare-failure.v1', 'passed': False, 'normal_job': job,
               'error': repr(exc), 'traceback': traceback.format_exc(), 'completed_members': completed,
               'source_after_prefix': source_after, 'archive': archive_pin,
               'wall_seconds': time.monotonic() - started, 'candidate_imports': 0, 'scientific_calls': 0}
    try:
        # The outer normal has a separate 30-second finalization allowance.
        # A cooperative work deadline must not itself suppress its failure record.
        with (out / 'FAILURE.json').open('xb') as f:
            f.write(canonical(failure))
            f.flush()
            os.fsync(f.fileno())
        sync_dir(out)
    except BaseException as final_exc:
        failure['failure_record_error'] = repr(final_exc)
    print(json.dumps(failure, sort_keys=True, separators=(',', ':')), flush=True)
    raise
