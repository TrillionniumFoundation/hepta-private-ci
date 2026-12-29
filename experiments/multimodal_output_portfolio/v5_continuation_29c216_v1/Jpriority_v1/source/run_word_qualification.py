"""One future bounded exact-algebra qualification. Author performs no run."""
import argparse
import hashlib
import json
import math
import os
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction
from pathlib import Path

KEY = 'ndu-shared-projection-jpriority-words-29c21622-v1'
WORK_SECONDS, CLOSE_SECONDS, TOTAL_SECONDS = 45.0, 15.0, 60.0
MAX_RECORDS, FRAME_CAP, JOURNAL_CAP = 512, 16 << 10, 8 << 20
CONTROL_CAP, RAW_CAP, ZIP_CAP = 512 << 10, 10 << 20, 12 << 20
SOURCE_CAP, MAX_FILES = 32 << 20, 16


def project(value):
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is bytes:
        return {'$bytes_hex': value.hex()}
    if type(value) is Fraction:
        return {'$fraction': [str(value.numerator), str(value.denominator)]}
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError('Finite metadata or rejected-input F64 only')
        return {'$f64le': struct.pack('<d', value).hex()}
    if type(value) is tuple:
        return {'$tuple': [project(x) for x in value]}
    if type(value) is list:
        return [project(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: project(v) for k, v in value.items()}
    raise TypeError('Complete explicit JSON projection: ' + type(value).__name__)


def encoded(value):
    return (json.dumps(project(value), sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_all(stream, data):
    view = memoryview(data)
    while view:
        n = stream.write(view)
        if n is None or n <= 0:
            raise OSError('Incomplete evidence write')
        view = view[n:]


def write(path, value):
    data = encoded(value)
    if len(data) > CONTROL_CAP:
        raise ValueError('Single control byte cap')
    with path.open('xb', buffering=0) as stream:
        write_all(stream, data)
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    if path.read_bytes() != data:
        raise OSError('Control complete byte readback')
    return pin(data)


class WorkExpired(RuntimeError):
    pass


class Deadline:
    def __init__(self):
        self.start = time.monotonic()
        self.deadline = self.start + WORK_SECONDS
        self.closing = False
        self.close_deadline = None
        signal.signal(signal.SIGALRM, self.alarm)
        self.check()

    def alarm(self, *_):
        if self.closing:
            os._exit(124)
        # Install the unique hard close before exception unwinding can do I/O.
        self.close_phase()
        raise WorkExpired('Fixed exact-algebra work deadline')

    def check(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            self.alarm()
        signal.setitimer(signal.ITIMER_REAL, remaining)

    def close_phase(self):
        if self.close_deadline is None:
            self.close_deadline = min(self.start + TOTAL_SECONDS,
                                      time.monotonic() + CLOSE_SECONDS)
        self.closing = True
        self.deadline = self.close_deadline
        self.check()


class Journal:
    def __init__(self, path, deadline):
        self.path, self.deadline = path, deadline
        self.stream = path.open('xb', buffering=0)
        sync_dir(path.parent)
        self.frames, self.size = [], 0
        self.labels = {}
        self.digest = hashlib.sha256()

    def retain(self, label, value):
        self.deadline.check()
        if type(label) is not str or len(label) > 96:
            raise ValueError('Bounded logical label')
        record = {'sequence': len(self.frames) + 1, 'label': label, 'value': value}
        data = encoded(record)
        if (len(self.frames) >= MAX_RECORDS or len(data) > FRAME_CAP
                or self.size + len(data) > JOURNAL_CAP):
            raise ValueError('Complete journal record/count/byte cap')
        write_all(self.stream, data)
        os.fsync(self.stream.fileno())
        identity = pin(data)
        self.frames.append({'sequence': len(self.frames) + 1, 'offset': self.size,
                            'label': label, **identity})
        self.size += len(data)
        self.digest.update(data)
        self.labels[label] = self.labels.get(label, 0) + 1
        return {'durable': True, 'sequence': len(self.frames), **identity}

    def close(self):
        self.deadline.check()
        if not self.stream.closed:
            os.fsync(self.stream.fileno())
            self.stream.close()
        sync_dir(self.path.parent)
        total, digest, count = 0, hashlib.sha256(), 0
        with self.path.open('rb') as stream:
            for count, frame in enumerate(self.frames, 1):
                self.deadline.check()
                data = stream.read(frame['bytes'])
                if pin(data) != {'bytes': frame['bytes'], 'sha256': frame['sha256']}:
                    raise OSError('Complete journal frame SHA')
                item = json.loads(data)
                if (not data.endswith(b'\n') or item['sequence'] != count
                        or item['label'] != frame['label'] or frame['offset'] != total):
                    raise ValueError('Journal sequence/label/offset')
                total += len(data)
                digest.update(data)
            if stream.read(1):
                raise OSError('Journal unexpected trailing bytes')
        if total != self.size or digest.hexdigest() != self.digest.hexdigest():
            raise OSError('Complete journal EOF/whole SHA')
        return {'file': self.path.name, 'records': count, 'bytes': total,
                'sha256': digest.hexdigest(), 'labels': dict(self.labels),
                'frames': tuple(self.frames), 'complete_readback': True}


def source_identity(root, expected_sha, deadline):
    deadline.check()
    manifest_path = root / 'SOURCE_MANIFEST.json'
    data = manifest_path.read_bytes()
    if len(data) > 256 << 10 or hashlib.sha256(data).hexdigest() != expected_sha:
        raise ValueError('Frozen manifest identity/cap')
    manifest = json.loads(data)
    seen, total = {}, len(data)
    for name, expected in manifest['files'].items():
        deadline.check()
        rel = Path(name)
        if rel.is_absolute() or not rel.parts or any(p in ('.', '..') for p in rel.parts):
            raise ValueError('Frozen relative source path')
        path = root
        for part in rel.parts:
            path = path / part
            if path.is_symlink():
                raise ValueError('No source member symlink')
        if not path.is_file() or path.stat().st_size > SOURCE_CAP:
            raise ValueError('Regular bounded source member')
        raw = path.read_bytes()
        total += len(raw)
        if total > SOURCE_CAP or pin(raw) != expected:
            raise ValueError('Frozen source mismatch/total cap: ' + name)
        seen[name] = expected
    deadline.check()
    if {p.relative_to(root).as_posix() for p in root.rglob('*.py')} != {
            n for n in manifest['files'] if n.endswith('.py')}:
        raise ValueError('No unmanifested Python source in the complete package')
    return {'manifest': pin(data), 'files': seen, 'total_source_bytes': total}


def archive(out, deadline):
    deadline.check()
    files = sorted(p for p in out.iterdir() if p.is_file())
    if (len(files) > MAX_FILES or any(p.is_symlink() for p in files)
            or sum(p.stat().st_size for p in files) > RAW_CAP):
        raise ValueError('Complete raw evidence file/byte cap')
    identities = {p.name: pin(p.read_bytes()) for p in files}
    path = out / 'ORIGINALS.zip'
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_STORED) as zipped:
        for p in files:
            deadline.check()
            zipped.write(p, arcname=p.name)
    deadline.check()
    if path.stat().st_size > ZIP_CAP:
        raise ValueError('Stored archive cap; no expected compression ratio')
    with zipfile.ZipFile(path) as zipped:
        if sorted(zipped.namelist()) != sorted(identities) or zipped.testzip() is not None:
            raise ValueError('Archive member list/CRC')
        for name, identity in identities.items():
            deadline.check()
            if pin(zipped.read(name)) != identity:
                raise ValueError('Archive complete bytes/SHA/EOF')
    with path.open('rb') as stream:
        os.fsync(stream.fileno())
    sync_dir(out)
    deadline.check()
    return {'file': path.name, **pin(path.read_bytes()), 'members': identities}


def main():
    deadline = Deadline()
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    out = Path(args.output)
    if out.exists():
        raise FileExistsError('Create-only result namespace')
    out.mkdir(parents=False)
    sync_dir(out.parent)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (40, 50))
    resource.setrlimit(resource.RLIMIT_FSIZE, (ZIP_CAP, ZIP_CAP))
    journal = result = primary = closed = saved_archive = None
    errors = []
    try:
        volume = os.statvfs(out)
        if volume.f_bavail * volume.f_frsize < 64 << 20:
            raise RuntimeError('64 MiB actual free-volume gate')
        write(out / 'REQUEST.original.json', {'key': KEY, 'source_sha256': args.source_sha,
            'matrix': 'W01-W07', 'public_requests': 11, 'public_returns': 7,
            'expected_rejections': 4, 'fixed_checks': 18, 'model_native_target_calls': 0,
            'python': sys.version, 'platform': sys.platform, 'byteorder': sys.byteorder})
        write(out / 'SOURCE_BEFORE.json', source_identity(root, args.source_sha, deadline))
        journal = Journal(out / 'RETURNS.original.jsonl', deadline)
        sys.path.insert(0, str(root / 'source'))
        import word_qualification
        result = word_qualification.run(journal.retain, deadline.check)
        write(out / 'RESULT.original.json', result)
        if (result['counts']['requests'], result['counts']['returns'],
                result['counts']['expected_rejections'], result['counts']['checks']) != (11, 7, 4, 18):
            raise AssertionError('Fixed public request/return/rejection/check matrix')
    except BaseException as exc:
        primary = {'type': type(exc).__name__, 'message': str(exc),
                   'traceback': traceback.format_exc()}
    finally:
        deadline.close_phase()
        if primary is not None:
            try:
                deadline.check(); write(out / 'ERROR.original.json', primary); deadline.check()
            except BaseException as exc:
                errors.append('primary preservation: ' + repr(exc))
        if journal is not None:
            try:
                closed = journal.close()
                write(out / 'INDEX.original.json', closed)
            except BaseException as exc:
                errors.append('journal close: ' + repr(exc))
        try:
            deadline.check()
            write(out / 'SOURCE_AFTER.json', source_identity(root, args.source_sha, deadline))
        except BaseException as exc:
            errors.append('source after: ' + repr(exc))
        usage = resource.getrusage(resource.RUSAGE_SELF)
        try:
            deadline.check()
            write(out / 'PROCESS.original.json', {'elapsed_seconds': time.monotonic() - deadline.start,
                'closing_absolute_offset': deadline.close_deadline - deadline.start,
                'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
                'max_rss_platform_units': usage.ru_maxrss, 'primary': primary,
                'closing_errors_so_far': tuple(errors), 'result': result,
                'measurement_float_encoding': 'exact little-endian F64 words, not derivatives'})
            saved_archive = archive(out, deadline)
        except BaseException as exc:
            errors.append('process/archive: ' + repr(exc))
        labels = {} if closed is None else closed['labels']
        passed = (primary is None and not errors and result is not None
            and result.get('passed') is True and saved_archive is not None
            and closed is not None and labels.get('qualification.request') == 11
            and labels.get('qualification.return') == 7
            and labels.get('qualification.exception') == 4
            and labels.get('qualification.check') == 18)
        deadline.check()
        receipt = {'schema': 'ndu.shared-W.fixed-word-kernel-receipt.v1', 'passed': passed,
            'source_sha256': args.source_sha, 'archive': saved_archive,
            'result': None if result is None else pin((out / 'RESULT.original.json').read_bytes()),
            'primary': primary, 'closing_errors': tuple(errors),
            'elapsed_seconds': time.monotonic() - deadline.start,
            'actual_scope': 'one fixed synthetic word-kernel qualification; no actual W proposal',
            'durable_prefix_only_if_hard_terminated': True, 'automatic_retry': False}
        write(out / 'RECEIPT.original.json', receipt)
        deadline.check()
    # The one absolute deadline covers stdout, flush and process termination too.
    print(json.dumps({'passed': passed, 'groups': 7, 'requests': labels.get('qualification.request', 0),
                      'returns': labels.get('qualification.return', 0),
                      'expected_rejections': labels.get('qualification.exception', 0)}), flush=True)
    deadline.check()
    os._exit(0 if passed else 1)


if __name__ == '__main__':
    raise SystemExit(main())
