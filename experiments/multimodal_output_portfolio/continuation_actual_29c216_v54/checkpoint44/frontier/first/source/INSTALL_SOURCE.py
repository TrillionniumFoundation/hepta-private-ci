"""Create-only source installation; no project import, reader dispatch or science."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import io
import json
import math
import os
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

KEY = 'ndu-four-modal-saved-frontier-bounded-storage-29c21622-v1'
BASE = Path('/home/qian-qi/HeptaRuntimeTasks')
TASK = BASE/KEY
SOURCE = TASK/'source_package'
INPUT_ZIP = BASE/(KEY+'-source-packet-v1')/'SOURCE_ORIGINALS.zip'
OUTPUT = BASE/(KEY+'-source-install-v1')
EXPECTED_ZIP = {'bytes': 13321830, 'sha256': '9e5b08d83d47d0ef857f235db54a2a29c59839df2f41a65e2e7c61fb22c81137'}
EXPECTED_MANIFEST = '1c6fa125572d1507e6c8f42ba2b1f8ca35dc7613215d8ce137ffa642cd071415'
MiB = 1 << 20


def need(ok, label):
    if not ok:
        raise ValueError(label)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encode(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode('ascii')+b'\n'


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'Unique source JSON key')
            out[k] = v
        return out
    def reject(value):
        raise ValueError('Nonfinite JSON: '+value)
    def finite(value):
        out = float(value)
        need(math.isfinite(out), 'Finite source JSON float')
        return out
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject, parse_float=finite)


def token(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


class Clock:
    def __init__(self):
        self.start, self.end = time.monotonic(), None
        signal.signal(signal.SIGALRM, self.expired)
        signal.signal(signal.SIGXCPU, self.expired)
        signal.setitimer(signal.ITIMER_REAL, 300)

    def expired(self, *unused):
        if self.end is not None:
            os._exit(124)
        self.close()
        raise TimeoutError('Installation work deadline; closing timer is already hard')

    def close(self):
        if self.end is None:
            self.end = min(self.start+360, time.monotonic()+60)
        signal.signal(signal.SIGALRM, lambda a, b: os._exit(124))
        signal.signal(signal.SIGXCPU, lambda a, b: os._exit(124))
        self.check()
        signal.setitimer(signal.ITIMER_REAL, max(.001, self.end-time.monotonic()))

    def check(self):
        if self.end is not None:
            if time.monotonic() >= self.end:
                os._exit(124)
        elif time.monotonic() >= self.start+300:
            self.expired()


def read(path, cap, clock):
    clock.check()
    need(path.is_absolute() and path.resolve(strict=True) == path, 'Exact source original path')
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        s = os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid()
             and 0 <= s.st_size <= cap, 'Owned single-link bounded original')
        out = bytearray()
        while True:
            clock.check()
            b = os.read(fd, min(MiB, cap+1-len(out)))
            if not b:
                break
            out.extend(b)
            need(len(out) <= cap, 'Complete original read cap')
        need(token(s) == token(os.fstat(fd)) == token(path.stat()) and len(out) == s.st_size,
             'Whole original descriptor/path/EOF stable')
        return bytes(out), token(s)
    finally:
        os.close(fd)


def sync(path):
    fd = os.open(path, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(path):
    need(path.parent.resolve(strict=True) == path.parent, 'Existing canonical directory parent')
    path.mkdir(mode=0o700, exist_ok=False)
    os.chmod(path, 0o700)
    sync(path)
    sync(path.parent)


def write(path, raw, clock, mode=0o600):
    need(type(raw) is bytes and len(raw) <= 16*MiB, 'Bounded exact output')
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, mode)
    try:
        at = 0
        while at < len(raw):
            clock.check()
            n = os.write(fd, raw[at:at+MiB])
            need(n > 0, 'Progressing exact source write')
            at += n
        os.fchmod(fd, mode)
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent)
    body, saved = read(path, 16*MiB, clock)
    need(body == raw and stat.S_IMODE(saved[2]) == mode, 'Full exact byte and mode readback')
    return pin(body)


def main():
    clock = Clock()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
    resource.setrlimit(resource.RLIMIT_AS, (256*MiB,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*MiB,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 15:
        os.nice(15-nice)
    opened = False
    source_written, result, error, errors, source_input = {}, None, None, [], None
    try:
        need(BASE.resolve(strict=True) == BASE and BASE.is_dir(), 'Existing canonical task base')
        mkdir(OUTPUT)
        opened = True
        write(OUTPUT/'REQUEST.json', encode({'source_zip': str(INPUT_ZIP), 'expected_zip': EXPECTED_ZIP,
            'manifest': EXPECTED_MANIFEST, 'source_root': str(SOURCE), 'key': KEY+'-source-install-v1'}), clock)
        need(type(EXPECTED_MANIFEST) is str and len(EXPECTED_MANIFEST) == 64
            and type(EXPECTED_ZIP['bytes']) is int and 0 < EXPECTED_ZIP['bytes'] <= 16*MiB,
            'Only a fully frozen, root-reviewed source packet can install')
        raw, source_input = read(INPUT_ZIP, 16*MiB, clock)
        need(pin(raw) == EXPECTED_ZIP and raw[-22:-18] == b'PK\x05\x06' and raw[-2:] == b'\0\0',
             'Exact complete frozen source ZIP and EOF')
        files, total, ast_count = {}, 0, 0
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos = z.infolist()
            need(1 <= len(infos) <= 513 and not z.comment and infos[0].header_offset == 0,
                 'Finite unique frozen source namespace')
            for info in infos:
                clock.check()
                name = info.filename
                p = PurePosixPath(name)
                need(name == p.as_posix() and not p.is_absolute() and p.parts
                    and not any(x in ('', '.', '..') for x in p.parts) and '\\' not in name and '\0' not in name
                    and len(name.encode('utf8')) <= 512 and 1 <= len(p.parts) <= 8
                    and name not in files and not info.is_dir()
                    and not info.flag_bits & 1 and info.compress_type == zipfile.ZIP_STORED
                    and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                    and info.file_size <= 16*MiB, 'Safe whole original source member')
                body = z.read(info)
                need(len(body) == info.file_size, 'Original full member CRC/length/EOF')
                files[name] = body
                total += len(body)
                need(total <= 32*MiB, 'Finite expanded source bytes')
                if name.endswith('.py'):
                    ast.parse(body, filename=name)
                    ast_count += 1
        mfraw = files['SOURCE_MANIFEST.json']; mf = parse(mfraw)
        need(pin(mfraw)['sha256'] == EXPECTED_MANIFEST
            and set(files) == set(mf['files'])|{'SOURCE_MANIFEST.json'}
            and all(pin(files[n]) == d for n, d in mf['files'].items()), 'Whole immutable source manifest')
        fs = os.statvfs(BASE)
        need(fs.f_bavail*fs.f_frsize >= 128*MiB, 'Finite source installation free-byte gate')
        mkdir(TASK)
        mkdir(SOURCE)
        dirs = {SOURCE}
        for name in sorted(files):
            path = SOURCE/name
            current = SOURCE
            for part in PurePosixPath(name).parts[:-1]:
                current = current/part
                if current not in dirs:
                    mkdir(current)
                    dirs.add(current)
            source_written[name] = write(path, files[name], clock, 0o444)
        actual = {}
        todo = [SOURCE]
        while todo:
            parent = todo.pop()
            for path in sorted(parent.iterdir()):
                clock.check()
                need(not path.is_symlink(), 'No installed source link')
                if path.is_dir():
                    todo.append(path)
                else:
                    body, t = read(path, 16*MiB, clock)
                    need(stat.S_IMODE(t[2]) == 0o444, 'Every installed source remains readonly')
                    actual[path.relative_to(SOURCE).as_posix()] = pin(body)
        need(actual == {n: pin(b) for n, b in files.items()}, 'Complete installed namespace has no extras or omissions')
        after, tok = read(INPUT_ZIP, 16*MiB, clock)
        need(after == raw and tok == source_input, 'Original source transport unchanged')
        result = {'schema': 'ndu.four-modal.frontier.bounded-storage.source-install.v1', 'passed': True,
            'source_manifest': pin(mfraw), 'source_zip': EXPECTED_ZIP, 'source_root': str(SOURCE),
            'files': actual, 'member_count': len(actual), 'AST_only': ast_count,
            'project_imports': 0, 'reader_dispatches': 0, 'scientific_calls': 0,
            'old_second_source_modified': False, 'new_reader_actual': None}
        write(OUTPUT/'RESULT.json', encode(result), clock)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        work_end = time.monotonic()
        clock.close()
        if opened:
            try:
                if error is not None:
                    write(OUTPUT/'FAILED_PREFIX.json', encode({'error': error, 'installed_prefix': source_written,
                        'no_rollback_or_automatic_retry': True}), clock)
                write(OUTPUT/'PROCESS.json', encode({'error': error, 'preservation_errors': errors,
                    'work_seconds': work_end-clock.start, 'deadline_seconds': [300, 60, 360, 420],
                    'CPU_soft_hard': [120, 150], 'AS_bytes': 256*MiB,
                    'new_project_calls': 0, 'new_reader_dispatches': 0}), clock)
            except BaseException as exc:
                errors.append({'phase': 'prefix_or_process', 'error': repr(exc)})
        receipt = {'schema': 'ndu.four-modal.frontier.bounded-storage.source-install.receipt.v1',
            'passed': bool(result is not None and error is None and not errors),
            'error': error, 'preservation_errors': errors, 'source_manifest_sha256': EXPECTED_MANIFEST,
            'result': None if result is None else pin(encode(result)), 'automatic_retry': False,
            'only_already_fsynced_prefix_survives_hard_close': True, 'reader_actual': None}
        if opened:
            try:
                write(OUTPUT/'RECEIPT.json', encode(receipt), clock)
            except BaseException as exc:
                receipt['passed'] = False
                receipt['preservation_errors'].append({'phase': 'receipt', 'error': repr(exc)})
        clock.check()
        print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
        os._exit(0 if receipt['passed'] else 1)


if __name__ == '__main__':
    main()
