"""Create-only staging of a fixed, fully hashed source packet; no installation."""
import os
import sys
os.write(2, b'PHASE_RELEASE_SOURCE_STAGE_ENTER\n')
import resource
import signal
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import time
import zipfile
ROOT = Path('/home/qian-qi/wsp601614-colab-chunk-stage-abi-release-20261220-v1')
SOURCE = ROOT / "source-cache"
ARCHIVE = Path('/home/qian-qi/wsp601614-colab-chunk-stage-abi-release-20261220-v1.source.zip')
ARCHIVE_BYTES = 31553
ARCHIVE_SHA256 = '119b921935a81e614b71dc8d1252d2e793c0ad0698e892b31772cb0252619c5b'
EXPECTED = {'BASE_RELEASE_MAP.json': (19457,
                           'e677b2f18d1cb9a95f8cafd802b69324d00bc1d97278cc890371734863dcca71'),
 'CANDIDATE_RELEASE_MAP.json': (19465,
                                'f21a77fe04f205897b59ae18de266b5b238c51f8d33f80b89990f7673801dce2'),
 'INSTALL_REQUEST_FROZEN.json': (725,
                                 'c89f9cfa48ca75bb8f70255550089e26d9a45c0b4c98dad120db39576db32b9b'),
 'QUALIFICATION_ACCEPTANCE.json': (3984,
                                   '2cf128ec17e74e95dd4cd44fd9a6ca1ea786c50d66b3a7a362c0b988588c43d8'),
 'install_control_once.py': (23700,
                             '144af65bc4d090e5eac2fcc9c18e1427a6cc796c722abf929f08f71e54f3dbe8'),
 'payload/stage_registered_runner.py': (8658,
                                        '123960b146bd9d5131f55cd8123432114b4f452cef15dbeb70c7af2ee1de5d54'),
 'qualification/CASE_ACTIVITY.jsonl': (2408,
                                       '01f516a88a25ba371a6ed042e6de4cb12b499ac4f4dcd299158d623ab4932004'),
 'qualification/CHILD_PROFILE.json': (336,
                                      'd71d9a208a3c8a8225f45b173f616a845baeb8ffa2e82829019c4c893ef8bb1c'),
 'qualification/CHILD_SOURCE_PINS_VERIFIED.json': (10712,
                                                   '0a4cadcd641990309217755bfa1c0f4569fe771b99347ac5db8f0f4908bb4c64'),
 'qualification/EXECUTION_RECEIPT.json': (2633,
                                          'a0ae971e0c32c79c8416416036fb595b2040366597c7632ac05f56a8fe100d04'),
 'qualification/PARENT_SOURCE_PINS_VERIFIED.json': (11068,
                                                    'a4c8de107f79c65640a8bff8cc92d30fa9b212899d74c8684c011fd4985a1c09'),
 'qualification/PROTOCOL_FROZEN.json': (3260,
                                        '2f51fecf176e39810273b0cf96130d0aee53126dfb884c869b51016eb3899eec'),
 'qualification/RESULT.json': (813,
                               'd2db13c47662b73a54564625f36dfc326a98547c0163156b3c28903b1b9ab513'),
 'qualification/ROOT_CHUNK_ABI_V2_ADMISSION.json': (1753,
                                                    '8f74544c17e78a36b8f54c09a63e6050853e13ae12e309e185bb1c83ac7e6ec2'),
 'qualification/stderr.txt': (933,
                              '1213a5e042b3a4277f3144dd3b6b5222df7b3fcbec4eba9edd0cb84ac90426e0'),
 'qualification/stdout.txt': (853,
                              'f6cbfb8de0ef7bed769b4c1b210bfc54b17d9747308e620e44f1402eae3d8b50')}


class SourceStageError(Exception):
    pass


def need(value, code):
    if not value:
        raise SourceStageError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_uid, info.st_mode, info.st_nlink)


def parent_descriptor(path):
    need(path in (ROOT, ARCHIVE), 'FIXED_PARENT_PATH_REQUIRED')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open('/', flags)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022, 'PARENT_IDENTITY_UNSAFE')
        need(os.fstat(fd).st_uid == os.geteuid(), 'PRIVATE_PARENT_OWNER_REQUIRED')
        return fd
    except BaseException:
        os.close(fd)
        raise


def new_directory(parent, leaf):
    need('/' not in leaf and leaf not in ('', '.', '..'), 'LEAF_REQUIRED')
    os.mkdir(leaf, mode=0o700, dir_fd=parent)
    fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
    info = os.fstat(fd)
    need(info.st_uid == os.geteuid() and not info.st_mode & 0o077, 'CREATED_DIRECTORY_UNSAFE')
    os.fsync(parent)
    return fd


def write_new(parent, leaf, raw, *, durable=False):
    need('/' not in leaf and leaf not in ('', '.', '..'), 'LEAF_REQUIRED')
    fd = os.open(leaf, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                 0o600, dir_fd=parent)
    try:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
             and info.st_nlink == 1 and not info.st_mode & 0o077, 'CREATED_FILE_UNSAFE')
        rest = memoryview(raw)
        while rest:
            count = os.write(fd, rest)
            need(count > 0, 'SHORT_WRITE')
            rest = rest[count:]
        need(os.fstat(fd).st_size == len(raw) and os.pread(fd, len(raw) + 1, 0) == raw,
             'STAGED_BYTE_READBACK_FAILED')
        if durable:
            os.fsync(fd)
    finally:
        os.close(fd)
    if durable:
        os.fsync(parent)
    return {'bytes': len(raw), 'sha256': sha(raw)}


def save(parent, name, value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'
    return write_new(parent, name, raw, durable=True)


def read_archive():
    parent = parent_descriptor(ARCHIVE)
    try:
        fd = os.open(ARCHIVE.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.geteuid()
                 and not before.st_mode & 0o077 and before.st_size == ARCHIVE_BYTES <= 1048576,
                 'ARCHIVE_METADATA_MISMATCH')
            pieces, count = [], 0
            while count <= ARCHIVE_BYTES:
                part = os.read(fd, min(65536, ARCHIVE_BYTES + 1 - count))
                if not part:
                    break
                pieces.append(part)
                count += len(part)
            raw = b''.join(pieces)
            need(identity(before) == identity(os.fstat(fd)) == identity(os.stat(ARCHIVE.name, dir_fd=parent, follow_symlinks=False)),
                 'ARCHIVE_CHANGED_DURING_READ')
            need(len(raw) == ARCHIVE_BYTES and sha(raw) == ARCHIVE_SHA256, 'ARCHIVE_FULL_SHA_MISMATCH')
            return raw
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def unpack_verified(raw):
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)) == len(EXPECTED) == 16 and set(names) == set(EXPECTED),
             'ARCHIVE_MEMBER_SET_CHANGED')
        total = 0
        for name in sorted(names):
            path = PurePosixPath(name)
            item = archive.getinfo(name)
            mode = item.external_attr >> 16
            need(not path.is_absolute() and str(path) == name and '\\' not in name
                 and len(path.parts) in (1, 2) and all(p not in ('', '.', '..') for p in path.parts)
                 and not item.is_dir() and not item.flag_bits & 1
                 and stat.S_IFMT(mode) in (0, stat.S_IFREG), 'ARCHIVE_MEMBER_UNSAFE')
            count, digest = EXPECTED[name]
            need(item.file_size == count <= 1048576, 'ARCHIVE_MEMBER_SIZE_CHANGED')
            body = archive.read(name)
            total += len(body)
            need(total <= 1048576 and len(body) == count and sha(body) == digest, 'ARCHIVE_MEMBER_SHA_CHANGED')
            result[name] = body
    return result


def main():
    os.umask(0o077)
    def alarm(_number, _frame):
        raise SourceStageError('SOURCE_IO_WALL_LIMIT')
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, 30)
    started_wall, started_cpu = time.monotonic(), time.process_time()
    parent = root_fd = None
    descriptors, copied = [], []
    stage = 'READ_VERIFY_ARCHIVE'
    try:
        payload = unpack_verified(read_archive())
        parent = parent_descriptor(ROOT)
        stage = 'CREATE_ONLY_SOURCE_ROOT'
        root_fd = new_directory(parent, ROOT.name)
        save(root_fd, 'SOURCE_STAGE_CLAIM.json', {'schema': 'wsp-phase-receipts-source-claim-v1',
             'archive': str(ARCHIVE), 'archive_sha256': ARCHIVE_SHA256, 'source_root': str(SOURCE),
             'source_files': 16, 'pid': os.getpid(), 'production_release_mutations': 0,
             'registry_writes': 0, 'SDK_or_test_or_scientific_executions': 0})
        source_fd = new_directory(root_fd, 'source-cache')
        descriptors.append(source_fd)
        dirs = {'': source_fd}
        for name in ('payload', 'qualification'):
            dirs[name] = new_directory(source_fd, name)
            descriptors.append(dirs[name])
        stage = 'COPY_FIXED_SOURCE_MEMBERS'
        for name, raw in payload.items():
            path = PurePosixPath(name)
            key = '' if len(path.parts) == 1 else path.parts[0]
            need(key in dirs, 'SOURCE_SUBDIRECTORY_NOT_DECLARED')
            pin = write_new(dirs[key], path.name, raw)
            copied.append({'name': name, **pin})
        stage = 'FINAL_SOURCE_READBACK'
        for row in copied:
            path = PurePosixPath(row['name'])
            key = '' if len(path.parts) == 1 else path.parts[0]
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=dirs[key])
            try:
                info = os.fstat(fd)
                need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and info.st_nlink == 1
                     and not info.st_mode & 0o077 and info.st_size == row['bytes'], 'STAGED_METADATA_CHANGED')
                observed = os.pread(fd, row['bytes'] + 1, 0)
                need(len(observed) == row['bytes'] and sha(observed) == row['sha256'], 'FINAL_SOURCE_SHA_MISMATCH')
            finally:
                os.close(fd)
        result = {'schema': 'wsp-phase-receipts-source-prepared-v1', 'status': 'SOURCE_PREPARED',
            'source_root': str(SOURCE), 'archive_sha256': ARCHIVE_SHA256, 'source_files': copied,
            'source_content_bytes': sum(row['bytes'] for row in copied),
            'all_source_bytes_read_back': True, 'source_cache_powerloss_durability_claimed': False,
            'original_verified_archive_retained': True, 'final_receipts_fsynced': True,
            'production_release_mutations': 0, 'registry_writes': 0, 'SDK_or_test_or_scientific_executions': 0,
            'automatic_retry': False, 'cpu_seconds': time.process_time() - started_cpu,
            'wall_seconds': time.monotonic() - started_wall}
        pin = save(root_fd, 'SOURCE_PREPARED.json', result)
        print(json.dumps({'status': result['status'], 'result': pin, 'source_count': len(copied)}, sort_keys=True), flush=True)
        return 0
    except Exception as exc:
        failure = {'status': 'SOURCE_STAGE_FAILED', 'stage': stage, 'copied': copied,
            'error_type': type(exc).__name__, 'fixed_code': str(exc) if isinstance(exc, SourceStageError) else None,
            'original_source_prefix_retained': root_fd is not None, 'automatic_retry': False,
            'production_release_mutations': 0, 'registry_writes': 0, 'SDK_or_test_or_scientific_executions': 0}
        if root_fd is not None:
            save(root_fd, 'SOURCE_STAGE_FAILURE.json', failure)
        print(json.dumps(failure, sort_keys=True), flush=True)
        return 2
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for fd in reversed(descriptors):
            os.close(fd)
        if root_fd is not None:
            os.close(root_fd)
        if parent is not None:
            os.close(parent)


if __name__ == '__main__':
    raise SystemExit(main())
