"""Create-only, bounded retention for a saved-word representation transform."""
from pathlib import Path
import hashlib
import json
import os
import stat
import time
import traceback

MAX_RAW = 60 << 20  # Four additional MiB are reserved by the outer wrapper.
RESERVE = 4 << 20
MAX_FILE = 8 << 20
MAX_FILES = 3000


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def syncdir(p):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def safe_name(n):
    return type(n) is str and 0 < len(n) <= 220 and '/' not in n and '\\' not in n and '\x00' not in n and n not in ('.', '..')


class Store:
    def __init__(self, root, work_deadline):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, exist_ok=False)
        syncdir(self.root.parent)
        self.deadline = work_deadline
        self.members = []
        self.total = 0
        self.requests = self.returns = self.failed_calls = self.count = 0
        self.stage = 'created'
        self.last = None
        self.closed = False
        self.check_stream = (self.root / 'CHECKS.jsonl').open('xb')

    def bound(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError('fixed metadata work deadline')

    def flush_checks(self):
        if not self.check_stream.closed:
            self.check_stream.flush()
            os.fsync(self.check_stream.fileno())

    def save(self, name, value, raw=False, critical=False):
        if not critical:
            self.bound()
        if not safe_name(name):
            raise ValueError('flat owned retained filename')
        data = value if raw else encoded(value)
        if type(data) is not bytes:
            raise TypeError('retained byte string required')
        cap = MAX_RAW if critical else MAX_RAW - RESERVE
        check_size = self.check_stream.tell() if not self.check_stream.closed else 0
        if len(data) > MAX_FILE or self.total + check_size + len(data) > cap or len(self.members) >= MAX_FILES - 4:
            raise ValueError('retained output resource gate')
        self.flush_checks()
        path = self.root / name
        with path.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        syncdir(self.root)
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_size != len(data) or path.read_bytes() != data:
            raise IOError('retained byte readback mismatch')
        rec = {'path': name, **pin(data)}
        self.members.append(rec)
        self.total += len(data)
        return rec

    def check(self, name, condition, detail=None):
        self.bound()
        if type(condition) is not bool:
            raise TypeError('a stored check must be an actual bool')
        self.count += 1
        rec = {'index': self.count, 'stage': self.stage, 'name': name, 'passed': condition}
        if detail is not None:
            rec['detail'] = detail
        data = encoded(rec)
        if self.check_stream.tell() + len(data) > 12 << 20 or self.total + self.check_stream.tell() + len(data) > MAX_RAW - RESERVE:
            raise ValueError('bounded check stream')
        self.check_stream.write(data)
        if self.count % 256 == 0 or not condition:
            self.flush_checks()
        if not condition:
            raise AssertionError(name)

    def invoke(self, label, request, fn):
        self.bound()
        serial = self.requests
        stem = 'CALL_%04d_%s' % (serial, label)
        req = self.save(stem + '.REQUEST.json', request)
        self.requests += 1
        progress = {'stage': 'entered'}
        self.last = {'serial': serial, 'label': label, 'request': req, 'progress': progress}
        try:
            value = fn(progress)
            ret = self.save(stem + '.RETURN.json', value)
            self.returns += 1
            self.last['return'] = ret
            checks = value.get('checks')
            self.check('returned_checks_present:' + label, type(checks) is dict and bool(checks))
            for k, v in checks.items():
                self.check(label + ':' + k, v)
            self.save(stem + '.CHECKS.json', {'return': ret, 'checks': checks, 'all_passed': True})
            return value, ret
        except BaseException as exc:
            self.failed_calls += 1
            self.save(stem + '.FAILURE.json', {'error': error_record(exc), 'last': self.last}, critical=True)
            raise

    def counts(self):
        return {'requests': self.requests, 'returns': self.returns, 'failed_calls': self.failed_calls, 'checks': self.count}

    def close(self):
        if self.closed:
            raise RuntimeError('retention closes exactly once')
        self.flush_checks()
        self.check_stream.close()
        data = (self.root / 'CHECKS.jsonl').read_bytes()
        self.members.append({'path': 'CHECKS.jsonl', **pin(data)})
        self.total += len(data)
        self.closed = True
        syncdir(self.root)


def error_record(exc):
    return {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
