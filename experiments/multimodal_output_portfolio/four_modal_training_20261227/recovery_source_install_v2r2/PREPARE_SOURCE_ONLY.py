"""Create-only source installation and AST/compile only; no candidate imports."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import zipfile
import zlib

ROOT = Path('/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2')
PREP = ROOT / 'source_preparation_v1'
SOURCE_SHA = '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
EXECUTOR_SHA = 'fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b'
STARTED = time.monotonic()
DEADLINE = STARTED + 120
CAP = 8 << 20
sys.dont_write_bytecode = True


def guard():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError('Fixed source-only 120-second work boundary')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def file_pin(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > CAP:
        raise ValueError('Only bounded single-link regular source/control files')
    digest = hashlib.sha256()
    total = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError('File changed at open')
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > CAP:
                raise ValueError('Bounded source/control bytes')
            digest.update(chunk)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')
    if any(getattr(opened, k) != getattr(after, k) for k in fields) or total != opened.st_size:
        raise ValueError('Complete stable source/control read')
    return {'bytes': total, 'sha256': digest.hexdigest()}


def safe_name(name):
    p = PurePosixPath(name)
    if (type(name) is not str or not name or p.is_absolute() or str(p) != name
            or any(x in ('', '.', '..') for x in p.parts)):
        raise ValueError('Canonical relative source name')
    return p


def write(path, raw):
    if type(raw) is not bytes:
        raise TypeError('Original bytes only')
    path.parent.mkdir(parents=True, exist_ok=True)
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('No symlink source installation')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        at = 0
        while at < len(raw):
            n = os.write(fd, raw[at:])
            if n <= 0:
                raise OSError('Short source write')
            at += n
        os.fsync(fd)
    finally:
        os.close(fd)
    parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    if file_pin(path) != identity(raw) or path.read_bytes() != raw:
        raise ValueError('Complete immediate original-byte readback')
    return identity(raw)


def save(path, value):
    return write(path, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())


def manifest(root, filename, wanted, count):
    raw = (root / filename).read_bytes()
    if identity(raw)['sha256'] != wanted:
        raise ValueError('Frozen source manifest SHA')
    files = json.loads(raw)['files']
    if len(files) != count:
        raise ValueError('Exact frozen member count')
    actual_names = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    if actual_names != set(files) | {filename}:
        raise ValueError('No additional source/executor file')
    for name, expected in sorted(files.items()):
        guard()
        safe_name(name)
        if file_pin(root / name) != expected:
            raise ValueError('Original source member identity: ' + name)
    return files


def archive_all():
    members = {}
    for p in sorted(ROOT.rglob('*')):
        guard()
        if p.is_file():
            name = p.relative_to(ROOT).as_posix()
            if len(members) >= 256:
                raise ValueError('Bounded static archive member count')
            members[name] = file_pin(p)
    if sum(v['bytes'] for v in members.values()) > CAP:
        raise ValueError('Bounded static archive total original bytes')
    save(PREP / 'FILE_MANIFEST.json', {'schema': 'modal4.source-only-archive-members.v1', 'files': members})
    members['source_preparation_v1/FILE_MANIFEST.json'] = file_pin(PREP / 'FILE_MANIFEST.json')
    destination = ROOT / 'source_preparation_v1.original.zip'
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=False) as z:
        for name in sorted(members):
            guard()
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            with (ROOT / name).open('rb') as src, z.open(info, 'w') as dst:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    dst.write(chunk)
    with destination.open('rb') as f:
        os.fsync(f.fileno())
    original = file_pin(destination)
    with zipfile.ZipFile(destination) as z:
        if z.namelist() != sorted(members) or len(set(z.namelist())) != len(members):
            raise ValueError('Static archive exact unique member set')
        for name, expected in members.items():
            guard()
            h = hashlib.sha256()
            n = 0
            with z.open(name) as stream:
                while True:
                    chunk = stream.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
                    n += len(chunk)
            if ({'bytes': n, 'sha256': h.hexdigest()} != expected
                    or file_pin(ROOT / name) != expected):
                raise ValueError('Static member full SHA/CRC/EOF and original identity')
    if file_pin(destination) != original:
        raise ValueError('Static archive changed')
    return {'path': str(destination), **original, 'members': len(members),
            'full_member_sha_crc_eof_and_expanded_readback': True}


def main():
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cpus = sorted(os.sched_getaffinity(0))
    if not cpus:
        raise ValueError('One available CPU')
    os.sched_setaffinity(0, {cpus[0]})
    os.umask(0o077)
    ROOT.mkdir(parents=False, exist_ok=False)
    PREP.mkdir(exist_ok=False)
    errors = []
    failure = None
    passed = False
    installed = {}
    source_before = executor_before = archive = None
    try:
        raw = sys.stdin.buffer.read((1 << 20) + 1)
        if len(raw) > 1 << 20:
            raise ValueError('Bounded exact stdin source transport')
        write(PREP / 'INPUT.transport.original.json', raw)
        envelope = json.loads(raw)
        compressed = base64.b64decode(envelope['compressed_base64'], validate=True)
        if identity(compressed) != envelope['compressed_identity']:
            raise ValueError('Frozen transport compressed identity')
        decoder = zlib.decompressobj()
        body = decoder.decompress(compressed, CAP + 1)
        if (len(body) > CAP or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
                or identity(body) != envelope['original_identity']):
            raise ValueError('Complete bounded immutable source package')
        package = json.loads(body)
        if (package['schema'] != 'modal4.B-recovery.source-installation.v2r2'
                or package['remote_root'] != str(ROOT)
                or package['source_manifest_sha256'] != SOURCE_SHA
                or package['executor_manifest_sha256'] != EXECUTOR_SHA):
            raise ValueError('Only the reviewed fixed recovery source')
        write(PREP / 'PREPARE_SOURCE_ONLY.py', package['preparation_source'].encode())
        save(PREP / 'PLAN.json', package['plan'])
        save(PREP / 'ENVIRONMENT_BEFORE.json', {'normal_job_id': os.environ.get('HEPTA_RUNTIME_JOB_ID'),
            'argv': sys.argv, 'python': sys.executable, 'version': sys.version,
            'affinity': sorted(os.sched_getaffinity(0)), 'source_only': True,
            'candidate_imports': 0, 'scientific_calls': 0})
        if len(package['files']) != 107:
            raise ValueError('101 delivery members, two index originals, four failed normal originals')
        for name, item in sorted(package['files'].items()):
            guard()
            safe_name(name)
            data = base64.b64decode(item['data_base64'], validate=True)
            expected = {k: item[k] for k in ('bytes', 'sha256')}
            if identity(data) != expected:
                raise ValueError('Exact member source bytes')
            installed[name] = write(ROOT / name, data)
        source_before = manifest(ROOT / 'source', 'SOURCE_MANIFEST.json', SOURCE_SHA, 80)
        executor_before = manifest(ROOT / 'execution', 'EXECUTOR_MANIFEST.json', EXECUTOR_SHA, 6)
        save(PREP / 'SOURCE_BEFORE.json', {'source': source_before, 'executor': executor_before,
            'all_installed_originals': installed})
        ast_rows = []
        for folder, files in [('source', source_before), ('execution', executor_before)]:
            for name in sorted(files):
                if not name.endswith('.py'):
                    continue
                guard()
                path = ROOT / folder / name
                code = path.read_bytes().decode('utf8')
                tree = ast.parse(code, filename=str(path))
                compile(tree, str(path), 'exec', dont_inherit=True)
                ast_rows.append({'name': folder + '/' + name, **files[name],
                    'AST': True, 'compile_only': True, 'import_or_execute': False})
        save(PREP / 'AST_COMPILE_ONLY.json', {'files': ast_rows, 'count': len(ast_rows),
            'candidate_imports': 0, 'candidate_functions_called': 0})
        if len(ast_rows) != 68:
            raise ValueError('Exactly68 frozen Python files')
        source_after = manifest(ROOT / 'source', 'SOURCE_MANIFEST.json', SOURCE_SHA, 80)
        executor_after = manifest(ROOT / 'execution', 'EXECUTOR_MANIFEST.json', EXECUTOR_SHA, 6)
        after = {name: file_pin(ROOT / name) for name in sorted(installed)}
        save(PREP / 'SOURCE_AFTER.json', {'source': source_after, 'executor': executor_after,
            'all_installed_originals': after,
            'unchanged': source_before == source_after and executor_before == executor_after and after == installed})
        if source_before != source_after or executor_before != executor_after or after != installed:
            raise ValueError('Every installed original remains byte-identical')
        contract = json.loads((ROOT / 'source/bindings/RECOVERY_CONTRACT.json').read_bytes())
        for pin in contract['failed_B_normal'].values():
            if file_pin(Path(pin['path'])) != {k: pin[k] for k in ('bytes', 'sha256')}:
                raise ValueError('Exact old normal text, no JSON reserialization')
        save(PREP / 'RESULT.json', {'schema': 'modal4.B-recovery.source-only-preparation.v2r2',
            'passed': True, 'source_manifest_sha256': SOURCE_SHA, 'executor_manifest_sha256': EXECUTOR_SHA,
            'source_members': 80, 'executor_members': 6, 'installed_originals': len(installed),
            'python_AST_compile_only': 68, 'old_failed_normal_originals': contract['failed_B_normal'],
            'all_originals_full_readback_equal': True, 'no_candidate_imports_or_execution': True,
            'science_START': 0, 'native_ELF_or_rustc': 0, 'new_target_source_reads': 0,
            'old_A_R_B_sources_or_outputs_modified': False, 'science_authorization': False})
        passed = True
    except BaseException as e:
        failure = {'type': type(e).__name__, 'message': str(e), 'traceback': traceback.format_exc()}
        try:
            save(PREP / 'FAILURE.json', failure)
        except BaseException as secondary:
            errors.append({'stage': 'failure_retention', 'type': type(secondary).__name__, 'message': str(secondary)})
        sys.stderr.write(failure['traceback'])
    usage = resource.getrusage(resource.RUSAGE_SELF)
    try:
        save(PREP / 'PROCESS.json', {'passed_before_archive': passed, 'error': failure,
            'errors': errors, 'installed_prefix': installed, 'work_seconds': time.monotonic() - STARTED,
            'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime,
            'max_rss_kib': usage.ru_maxrss, 'candidate_imports': 0, 'scientific_calls': 0})
        archive = archive_all()
    except BaseException as e:
        errors.append({'stage': 'archive_finalization', 'type': type(e).__name__, 'message': str(e),
                       'traceback': traceback.format_exc()})
        passed = False
    receipt = {'schema': 'modal4.B-recovery.source-only-preparation-receipt.v2r2',
        'passed': bool(passed and failure is None and not errors), 'error': failure,
        'finalization_errors': errors, 'archive': archive, 'total_seconds': time.monotonic() - STARTED,
        'source_manifest_sha256': SOURCE_SHA, 'executor_manifest_sha256': EXECUTOR_SHA,
        'normal_exit0_complete_durable_separately_required': True, 'scientific_calls': 0}
    save(ROOT / 'source_preparation_v1.RECEIPT.json', receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
