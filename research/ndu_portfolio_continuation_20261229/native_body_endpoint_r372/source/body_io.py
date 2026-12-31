"""Bounded owned-staging IO. No claim of hostile concurrent ancestor safety."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import os
import resource
import signal
import stat
import subprocess
import time

from body_menu import (FILE_LIMIT, NATIVE_FILE_LIMIT, ORDINARY_BYTES, FINAL_BYTES,
                       NATIVE_SECONDS, RATIONAL_BITS)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def metadata(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid, st.st_nlink,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def diagnostic(error, stage):
    row = {'stage': stage, 'type': type(error).__name__, 'message': None}
    try:
        raw = str(error).encode('utf-8', 'backslashreplace')
        row.update(message=raw[:4096].decode('utf-8', 'replace'),
                   message_bytes=len(raw), message_sha256=hashlib.sha256(raw).hexdigest(),
                   message_truncated=len(raw) > 4096)
    except BaseException as formatter:
        row['formatting_error_type'] = type(formatter).__name__
    return row


class Errors:
    def __init__(self):
        self.primary = None
        self.primary_object = None
        self.cleanup = []
        self.cleanup_objects = []

    def capture(self, error, stage, secondary=False):
        if self.primary is None and not secondary:
            self.primary_object = error
            self.primary = diagnostic(error, stage)
        else:
            self.cleanup_objects.append(error)
            self.cleanup.append(diagnostic(error, stage))


def clean(value):
    if isinstance(value, Fraction):
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > RATIONAL_BITS:
            raise ValueError('retained rational bit cap')
        return {'n_hex': hex(value.numerator), 'd_hex': hex(value.denominator)}
    if isinstance(value, dict):
        if any(type(k) is not str for k in value):
            raise TypeError('JSON string keys only')
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError('no floating surrogate values in evidence')


def json_bytes(value):
    return json.dumps(clean(value), ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode() + b'\n'


def read_regular(path, maximum, errors):
    fd = None
    primary = None
    answer = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid not in (0, os.geteuid())
                or before.st_mode & 0o022 or before.st_nlink != 1 or before.st_size > maximum):
            raise ValueError('bounded owned regular file required')
        chunks, total = [], 0
        while True:
            raw = os.read(fd, min(65536, maximum + 1 - total))
            if not raw:
                break
            total += len(raw)
            if total > maximum:
                raise ValueError('file read cap')
            chunks.append(raw)
        after = os.fstat(fd)
        leaf = os.stat(path, follow_symlinks=False)
        if metadata(before) != metadata(after) or metadata(after) != metadata(leaf):
            raise ValueError('file identity changed')
        data = b''.join(chunks)
        if len(data) != before.st_size:
            raise ValueError('incomplete regular file')
        answer = data, {**pin(data), 'metadata': metadata(before)}
    except BaseException as exc:
        primary = (exc, exc.__traceback__)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                if primary is None:
                    primary = (exc, exc.__traceback__)
                else:
                    errors.capture(exc, 'read.close:' + str(path), True)
    if primary is not None:
        raise primary[0].with_traceback(primary[1])
    return answer


class Disk:
    def __init__(self, root, errors, deadline):
        self.root, self.errors, self.deadline = Path(root), errors, deadline
        self.ordinary, self.final = 0, 0
        self.seals = {}

    def check_time(self):
        if time.monotonic_ns() >= self.deadline:
            raise TimeoutError('shared absolute scientific deadline')

    def path(self, name):
        if '/' in name or '\\' in name or name in ('', '.', '..'):
            raise ValueError('single output basename required')
        return self.root / name

    def write(self, name, raw, final=False, maximum=FILE_LIMIT):
        if not final:
            self.check_time()
        if len(raw) > min(maximum, FILE_LIMIT):
            raise ValueError('single artifact cap before write')
        if final:
            if self.final + len(raw) > FINAL_BYTES:
                raise ValueError('independent final reserve exceeded')
            self.final += len(raw)
        else:
            if self.ordinary + len(raw) > ORDINARY_BYTES:
                raise ValueError('ordinary artifact cap before write')
            self.ordinary += len(raw)
        fd, primary = None, None
        try:
            fd = os.open(self.path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            offset = 0
            while offset < len(raw):
                n = os.write(fd, raw[offset:])
                if not 0 < n <= len(raw) - offset:
                    raise OSError('invalid short-write result')
                offset += n
            os.fsync(fd)
        except BaseException as exc:
            primary = (exc, exc.__traceback__)
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as exc:
                    if primary is None:
                        primary = (exc, exc.__traceback__)
                    else:
                        self.errors.capture(exc, 'write.close:' + name, True)
        if primary is not None:
            raise primary[0].with_traceback(primary[1])
        actual, ident = read_regular(self.path(name), FILE_LIMIT, self.errors)
        if actual != raw:
            raise ValueError('artifact complete readback differs')
        self.seals[name] = ident
        return ident

    def json(self, name, value, **kwargs):
        return self.write(name, json_bytes(value), **kwargs)


def child_file_limit():
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    cap = NATIVE_FILE_LIMIT if soft == resource.RLIM_INFINITY else min(soft, NATIVE_FILE_LIMIT)
    if hard != resource.RLIM_INFINITY:
        cap = min(cap, hard)
    resource.setrlimit(resource.RLIMIT_FSIZE, (cap, hard))


def capture_native(disk, binary, model_path, inputs_path, label, counts):
    disk.check_time()
    reservation = 3 * NATIVE_FILE_LIMIT
    if disk.ordinary + reservation > ORDINARY_BYTES:
        raise ValueError('reserve complete native streams/capture before spawn')
    disk.ordinary += reservation
    names = (label + '.stdout', label + '.stderr', label + '.capture.json')
    proc, fds, primary, rc = None, [], None, None
    began = time.monotonic_ns()
    try:
        for name in names[:2]:
            fds.append(os.open(disk.path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
        counts['capture_spawn_attempts'] += 1
        proc = subprocess.Popen([str(binary), str(model_path), str(inputs_path), str(disk.path(names[2]))],
            stdin=subprocess.DEVNULL, stdout=fds[0], stderr=fds[1], cwd=disk.root,
            start_new_session=True, preexec_fn=child_file_limit)
        counts['capture_handles_returned'] += 1
        left = (disk.deadline - time.monotonic_ns()) / 1_000_000_000
        if left <= 0:
            raise TimeoutError('deadline after native process constructor')
        rc = proc.wait(timeout=min(NATIVE_SECONDS, left))
        counts['capture_waits_returned'] += 1
    except BaseException as exc:
        primary = (exc, exc.__traceback__)
        disk.errors.capture(exc, 'capture:' + label)
    finally:
        if proc is not None:
            need_stop = True
            try:
                need_stop = proc.poll() is None
            except BaseException as exc:
                disk.errors.capture(exc, 'capture.poll:' + label, True)
            if need_stop:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except BaseException as exc:
                    disk.errors.capture(exc, 'capture.kill:' + label, True)
                try:
                    proc.wait(timeout=2)
                except BaseException as exc:
                    disk.errors.capture(exc, 'capture.wait:' + label, True)
        for index, fd in enumerate(fds):
            try:
                os.close(fd)
            except BaseException as exc:
                disk.errors.capture(exc, 'capture.stream-close:' + label + ':' + str(index), True)
    observed, raw_capture, consumed = {}, None, 0
    for name in names:
        try:
            raw, ident = read_regular(disk.path(name), NATIVE_FILE_LIMIT, disk.errors)
            disk.seals[name] = ident
            observed[name] = ident
            consumed += len(raw)
            if name == names[2]:
                raw_capture = raw
        except FileNotFoundError:
            observed[name] = {'exists': False}
        except BaseException as exc:
            disk.errors.capture(exc, 'capture.readback:' + name, True)
            observed[name] = {'identity_unknown': True}
            consumed += NATIVE_FILE_LIMIT
    disk.ordinary -= reservation - consumed
    receipt = {'label': label, 'process_handle_returned': proc is not None,
               'returncode': rc, 'wall_nanoseconds': time.monotonic_ns() - began,
               'files': observed, 'initial_failure': None if primary is None else diagnostic(primary[0], label),
               'constructor_unknown': proc is None and counts['capture_spawn_attempts'] > counts['capture_handles_returned'],
               'poll_is_not_process_group_quiescence_proof': True}
    try:
        disk.json(label + '.process.json', receipt)
    except BaseException as exc:
        if primary is None:
            primary = (exc, exc.__traceback__)
            disk.errors.capture(exc, 'capture.receipt:' + label)
        else:
            disk.errors.capture(exc, 'capture.receipt:' + label, True)
    if primary is not None:
        raise primary[0].with_traceback(primary[1])
    if disk.errors.cleanup:
        raise RuntimeError('native cleanup/readback error; originals retained')
    return rc, raw_capture, receipt
