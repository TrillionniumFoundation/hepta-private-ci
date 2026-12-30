"""Stdlib metadata I/O; one bounded create-only invocation, never dispatches."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import wa_contract as C

sys.dont_write_bytecode = True
SOURCE_ROOT = Path(__file__).resolve().parents[1]
READ_TOKENS = {}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def fields(x, keys, message):
    need(type(x) is dict and set(x) == set(keys), message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def digest(x):
    need(type(x) is str and len(x) == 64 and all(c in '0123456789abcdef' for c in x), 'Complete SHA256')
    return x


def parse(raw, *, allow_float=False):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'Duplicate JSON key')
            out[k] = v
        return out
    def reject(x):
        raise ValueError('No float/nonfinite number in exact metadata: ' + x)
    def finite(x):
        import math
        value = float(x)
        need(math.isfinite(value), 'Finite original display number')
        return value
    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject,
                       parse_float=finite if allow_float else reject)
    def walk(x, depth=0):
        need(depth <= 128, 'Bounded metadata depth')
        if type(x) is int:
            need(x.bit_length() <= 16384, 'Metadata integer bit cap')
        elif type(x) is dict:
            for y in x.values(): walk(y, depth + 1)
        elif type(x) is list:
            for y in x: walk(y, depth + 1)
    walk(value)
    return value


def raw_json(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                       allow_nan=False) + '\n').encode('ascii')


def name(s):
    need(type(s) is str and 0 < len(s.encode('utf8')) <= 512 and not s.startswith('/')
         and len(s.split('/')) <= 8 and all(x not in ('', '.', '..') for x in s.split('/')),
         'Finite relative UTF8 path')
    return s


def token(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]


def read(path, cap, check=lambda: None, expected=None):
    p = Path(path)
    need(p.is_absolute() and p.resolve(strict=True) == p, 'Exact nonsymlink input path')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             'Bounded single-link regular input')
        chunks, size = [], 0
        while True:
            check()
            block = os.read(fd, min(1 << 20, cap + 1 - size))
            if not block: break
            chunks.append(block); size += len(block)
            need(size <= cap, 'Complete input cap')
        body = b''.join(chunks)
        need(size == before.st_size and token(before) == token(os.fstat(fd)) == token(p.stat()),
             'Whole input EOF and stable fd/path')
        if expected is not None:
            need(pin(body) == {k: expected[k] for k in ('bytes', 'sha256')}, 'Full expected input bytes')
        key = str(p); observed = token(before)
        need(key not in READ_TOKENS or READ_TOKENS[key] == observed, 'Repeated input path has identical metadata')
        need(len(READ_TOKENS) < 8192 or key in READ_TOKENS, 'Finite input descriptor table')
        READ_TOKENS[key] = observed
        return body
    finally:
        os.close(fd)


def descriptor(d, cap, check=lambda: None):
    fields(d, ('path', 'bytes', 'sha256'), 'Complete original descriptor')
    digest(d['sha256'])
    need(type(d['bytes']) is int and 0 < d['bytes'] <= cap, 'Finite original size')
    return read(d['path'], cap, check, d)


def sync(p):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def input_close(check):
    for p, before in tuple(READ_TOKENS.items()):
        check(); path = Path(p)
        need(path.resolve(strict=True) == path and token(path.stat()) == before,
             'All individually read original files remain identical at close')


class Store:
    def __init__(self, root, limits, check):
        self.root, self.limits, self.check = Path(root), limits, check
        need(self.root.is_absolute() and self.root.parent.resolve(strict=True) == self.root.parent,
             'Existing exact output parent; new output directory only')
        self.root.mkdir(mode=0o700); sync(self.root.parent)
        self.files, self.reserved, self.attempts = {}, 0, 0
    def write(self, rel, raw):
        self.check(); name(rel)
        need(type(raw) is bytes and len(raw) <= 32 << 20 and rel not in self.files,
             'New bounded whole output')
        need(self.attempts < self.limits['files'] and self.reserved + len(raw) <= self.limits['output_bytes'],
             'Nonrefundable output reservation')
        self.attempts += 1; self.reserved += len(raw)
        p = self.root / rel
        chain = []; q = p.parent
        while q != self.root:
            chain.append(q); q = q.parent
        for q in reversed(chain):
            if not q.exists(): q.mkdir(mode=0o700); sync(q.parent)
            need(q.resolve(strict=True) == q and q.is_dir(), 'Exact output directory chain')
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            at = 0
            while at < len(raw):
                self.check(); written = os.write(fd, raw[at:at + (1 << 20)])
                need(written > 0, 'Progress in full reserved write'); at += written
            os.fsync(fd)
        finally: os.close(fd)
        sync(p.parent)
        need(read(p, 32 << 20, self.check) == raw, 'Full output readback')
        self.files[rel] = pin(raw)
        return {'path': str(p), **self.files[rel]}
    def obj(self, rel, obj):
        return self.write(rel, raw_json(obj))


def source_tree(expected, check):
    raw = read(SOURCE_ROOT / 'SOURCE_MANIFEST.json', 2 << 20, check)
    need(pin(raw)['sha256'] == digest(expected), 'New complete source identity')
    mf = parse(raw); files = mf['files']
    need(type(files) is dict and 1 <= len(files) <= 256, 'Finite source closure')
    total = len(raw)
    for rel, d in files.items():
        name(rel); total += len(read(SOURCE_ROOT / rel, 32 << 20, check, d))
        need(total <= 32 << 20, 'Source bytes cap')
    actual = {p.relative_to(SOURCE_ROOT).as_posix() for p in SOURCE_ROOT.rglob('*.py')
              if '_delivery' not in p.relative_to(SOURCE_ROOT).parts}
    need(actual == {n for n in files if n.endswith('.py')}, 'Every executable source manifest-bound')
    return {'manifest': pin(raw), 'files': len(files), 'bytes': total}


def cli(kind, work):
    """work(args,store,check) returns data; hard-close handler cannot be swallowed."""
    limits = C.LIMITS[kind]; start = time.monotonic(); closing = False
    end = start + limits['work']; hard_end = end + limits['close']
    def alarm(_sig, _frame):
        if closing or time.monotonic() >= hard_end: os._exit(124)
        raise TimeoutError('Finite new ' + kind + ' work deadline')
    def check():
        if time.monotonic() >= (hard_end if closing else end): alarm(None, None)
    signal.signal(signal.SIGALRM, alarm); signal.setitimer(signal.ITIMER_REAL, limits['work'])
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (limits['cpu_soft'], limits['cpu_hard']))
    resource.setrlimit(resource.RLIMIT_AS, (limits['address_space'], limits['address_space']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    ap = argparse.ArgumentParser()
    for k in ('input', 'input-sha', 'source-sha', 'output'): ap.add_argument('--' + k, required=True)
    args = ap.parse_args(); store = None; before = None; result = None; error = None; errors = []
    try:
        before = source_tree(args.source_sha, check)
        store = Store(args.output, limits, check)
        raw = read(args.input, 4 << 20, check)
        need(pin(raw)['sha256'] == digest(args.input_sha), 'Exact explicit new input')
        store.write('INPUT.original.json', raw)
        result = work(parse(raw), store, check)
        store.obj('RESULT.json', result)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        work_end = time.monotonic(); closing = True
        signal.setitimer(signal.ITIMER_REAL, max(0.001, hard_end - time.monotonic()))
        if store is not None:
            if error is not None:
                try: store.obj('FAILED_PREFIX.json', error)
                except BaseException as exc: errors.append({'phase': 'prefix', 'error': repr(exc)})
            try:
                after = source_tree(args.source_sha, check)
                need(before == after, 'Complete new source unchanged')
                store.obj('SOURCE_BEFORE.json', before); store.obj('SOURCE_AFTER.json', after)
                input_close(check)
            except BaseException as exc: errors.append({'phase': 'source_close', 'error': repr(exc)})
            try:
                store.obj('PROCESS.json', {'schema': C.PROFILE + '.process', 'kind': kind,
                    'passed': error is None and not errors, 'error': error, 'preservation_errors': errors,
                    'work_seconds': work_end - start, 'absolute_close_limit_seconds': limits['work'] + limits['close'],
                    'resources': limits, 'new_model_codec_native_or_DS_calls': 0,
                    'new_scalar_risk_work': kind == 'witness', 'automatic_retry': False})
                store.obj('OUTPUT_MANIFEST.json', {'files': dict(store.files),
                    'nonrefundable_reserved_bytes': store.reserved, 'attempted_files': store.attempts,
                    'reservation_refunds': 0, 'failed_partial_files_may_remain': error is not None})
            except BaseException as exc: errors.append({'phase': 'close', 'error': repr(exc)})
            receipt = {'schema': C.PROFILE + '.receipt', 'kind': kind,
                'passed': error is None and not errors and result is not None,
                'error': error, 'preservation_errors': errors,
                'result': store.files.get('RESULT.json'), 'new_model_codec_native_or_DS_calls': 0,
                'deadline_guarantees_only_already_durable_prefix': True, 'automatic_retry': False}
            try: store.obj('RECEIPT.json', receipt)
            except BaseException as exc: receipt['passed'] = False; errors.append({'phase': 'receipt', 'error': repr(exc)})
        else:
            receipt = {'schema': C.PROFILE + '.receipt', 'kind': kind, 'passed': False,
                       'error': error, 'preservation_errors': errors, 'output_created': False}
        check(); sys.stdout.buffer.write(raw_json(receipt)); sys.stdout.buffer.flush(); check()
        os._exit(0 if receipt['passed'] else 1)

