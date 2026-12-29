"""Durable typed originals before assertions; no candidate mathematics."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import traceback

MAX_RECORD_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_VISITS, MAX_DEPTH, MAX_INTEGER_BITS = 100000, 128, 16384
MAX_CALLS, MAX_EVENTS = 200, 1024


@dataclass(frozen=True)
class IntervalWords:
    lo: Fraction
    hi: Fraction


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode()


def identity(path):
    digest, size = hashlib.sha256(), 0
    with Path(path).open('rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(part)
            size += len(part)
    return {'path': str(path), 'bytes': size, 'sha256': digest.hexdigest()}


def directory_sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, raw, maximum=MAX_RECORD_BYTES):
    path = Path(path)
    if type(raw) is not bytes or len(raw) > maximum:
        raise ValueError('Original byte cap')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    expected = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if identity(path) != expected:
        raise ValueError('Original full readback mismatch')
    directory_sync(path.parent)
    return expected


def write_json(path, value, maximum=MAX_RECORD_BYTES):
    return write_new(path, canonical(value), maximum)


class Codec:
    """Frozen project_exact encoder plus independent inert exact-value reader.

    Object alias identity is not part of this small value ABI. No deserialized
    class name selects executable code; IntervalWords is this module's class.
    """
    def __init__(self, project, interval_type):
        self.project, self.interval_type = project, interval_type

    def _walk(self, value, depth, visits):
        visits[0] += 1
        if visits[0] > MAX_VISITS or depth > MAX_DEPTH:
            raise ValueError('Typed readback structural limit')
        if type(value) is dict:
            if set(value) == {'$fraction'}:
                parts = value['$fraction']
                if (type(parts) is not list or len(parts) != 2 or
                        any(type(x) is not str or len(x) > 5000 for x in parts)):
                    raise ValueError('Exact Fraction descriptor required')
                n, d = (int(x) for x in parts)
                if d <= 0 or max(abs(n).bit_length(), d.bit_length()) > MAX_INTEGER_BITS:
                    raise ValueError('Fraction bound')
                result = Fraction(n, d)
                if [str(result.numerator), str(result.denominator)] != parts:
                    raise ValueError('Noncanonical Fraction')
                return result
            if set(value) == {'$interval'}:
                parts = value['$interval']
                if type(parts) is not list or len(parts) != 2:
                    raise ValueError('Interval descriptor required')
                lo, hi = (self._walk(x, depth + 1, visits) for x in parts)
                if type(lo) is not Fraction or type(hi) is not Fraction or lo > hi:
                    raise ValueError('Invalid inert interval')
                return IntervalWords(lo, hi)
            if set(value) == {'$tuple'}:
                if type(value['$tuple']) is not list:
                    raise ValueError('Tuple descriptor required')
                return tuple(self._walk(x, depth + 1, visits) for x in value['$tuple'])
            if any(type(k) is not str or k.startswith('$') for k in value):
                raise ValueError('Unsupported reserved map key')
            return {k: self._walk(v, depth + 1, visits) for k, v in value.items()}
        if value is None or type(value) in (str, bool, int):
            if type(value) is int and abs(value).bit_length() > MAX_INTEGER_BITS:
                raise ValueError('Integer bit cap')
            return value
        raise TypeError('Unsupported serialized type')

    def same(self, original, restored, depth=0, visits=None):
        visits = [0] if visits is None else visits
        visits[0] += 1
        if visits[0] > MAX_VISITS or depth > MAX_DEPTH:
            raise ValueError('Typed comparison structural limit')
        if type(original) is self.interval_type:
            return type(restored) is IntervalWords and (original.lo, original.hi) == (restored.lo, restored.hi)
        if type(original) is tuple:
            return (type(restored) is tuple and len(original) == len(restored) and
                    all(self.same(a, b, depth + 1, visits) for a, b in zip(original, restored)))
        if type(original) is dict:
            return (type(restored) is dict and set(original) == set(restored) and
                    all(self.same(original[k], restored[k], depth + 1, visits) for k in original))
        return type(original) is type(restored) and original == restored

    def encode(self, value):
        raw = canonical({'schema': 'ndu.multilayer-ce.typed-original.v1', 'value': self.project(value)})
        if len(raw) > MAX_RECORD_BYTES or not self.same(value, self.decode(raw)):
            raise ValueError('Typed size or roundtrip mismatch')
        return raw

    def decode(self, raw):
        if len(raw) > MAX_RECORD_BYTES:
            raise ValueError('Typed record cap')
        outer = json.loads(raw)
        if (set(outer) != {'schema', 'value'} or
                outer['schema'] != 'ndu.multilayer-ce.typed-original.v1' or canonical(outer) != raw):
            raise ValueError('Canonical typed original required')
        return self._walk(outer['value'], 0, [0])


class Journal:
    def __init__(self, output, codec, failure_type):
        self.output = Path(output)
        self.records = self.output / 'records'
        self.records.mkdir(exist_ok=False)
        directory_sync(self.output)
        self.codec, self.failure_type = codec, failure_type
        self.stream = (self.output / 'CALLS.jsonl').open('xb')
        directory_sync(self.output)
        self.events, self.calls, self.checks, self.completed_groups = [], [], [], []
        self.stack, self.group = [], None
        self.total_bytes = self.return_observed = self.exception_observed = 0
        self.poisoned = False

    def event(self, row):
        if self.poisoned or len(self.events) >= MAX_EVENTS:
            raise ValueError('Journal poisoned or event cap')
        row = dict(row, sequence=len(self.events) + 1)
        raw = canonical(row)
        try:
            offset = self.stream.tell()
            self.stream.write(raw)
            self.stream.flush()
            os.fsync(self.stream.fileno())
            with (self.output / 'CALLS.jsonl').open('rb') as stream:
                stream.seek(offset)
                if stream.read(len(raw)) != raw:
                    raise ValueError('Appended journal row mismatch')
            self.events.append(row)
        except BaseException:
            self.poisoned = True
            raise
        return row['sequence']

    def typed(self, call, kind, value):
        raw = self.codec.encode(value)
        if self.total_bytes + len(raw) > MAX_TOTAL_BYTES:
            raise ValueError('Total original byte cap')
        path = self.records / ('%04d.%s.json' % (call['id'], kind))
        try:
            pin = write_new(path, raw)
            if not self.codec.same(value, self.codec.decode(path.read_bytes())):
                raise ValueError('Disk typed readback mismatch')
            self.total_bytes += len(raw)
            sequence = self.event({'kind': kind, 'call_id': call['id'],
                'parent_call_id': call['parent_call_id'], 'label': call['label'],
                'group': self.group, 'record': pin, 'typed_readback': True})
        except BaseException:
            self.poisoned = True
            raise
        return dict(pin, event_sequence=sequence)

    def invoke(self, label, function, *args, **kwargs):
        if len(self.calls) >= MAX_CALLS:
            raise ValueError('Named boundary call cap')
        call = {'id': len(self.calls) + 1, 'label': label,
                'parent_call_id': self.stack[-1] if self.stack else None,
                'group': self.group, 'outcome': 'UNKNOWN'}
        self.calls.append(call)
        call['request'] = self.typed(call, 'request', {'args': args, 'kwargs': kwargs})
        self.stack.append(call['id'])
        try:
            try:
                returned = function(*args, **kwargs)
            except Exception as error:
                self.exception_observed += 1
                value = {'type': type(error).__name__, 'module': type(error).__module__,
                    'message': str(error),
                    'traceback': ''.join(traceback.format_exception(type(error), error, error.__traceback__)),
                    'composition_failure': error.record if type(error) is self.failure_type else None}
                call['exception'] = self.typed(call, 'exception', value)
                call['outcome'] = 'exception'
                raise
            self.return_observed += 1
            call['return'] = self.typed(call, 'return', returned)
            call['outcome'] = 'return'
            return returned
        finally:
            self.stack.pop()

    def check(self, name, condition):
        entry = {'name': name, 'group': self.group, 'passed': bool(condition)}
        self.event({'kind': 'check', **entry})
        self.checks.append(entry)
        if not condition:
            raise AssertionError(name)

    def begin(self, group):
        self.group = group
        self.event({'kind': 'case_start', 'group': group})

    def complete(self):
        self.event({'kind': 'case_complete', 'group': self.group})
        self.completed_groups.append(self.group)

    def counts(self):
        labels = {}
        for c in self.calls:
            row = labels.setdefault(c['label'], {'requests': 0, 'returns': 0, 'exceptions': 0, 'unknown': 0})
            row['requests'] += 1
            row[{'return': 'returns', 'exception': 'exceptions', 'UNKNOWN': 'unknown'}[c['outcome']]] += 1
        return {'requests': len(self.calls), 'by_label': labels,
            'durable_returns': sum(c['outcome'] == 'return' for c in self.calls),
            'durable_exceptions': sum(c['outcome'] == 'exception' for c in self.calls),
            'unknown_requests': sum(c['outcome'] == 'UNKNOWN' for c in self.calls),
            'returned_in_memory': self.return_observed, 'exceptions_observed': self.exception_observed,
            'events': len(self.events), 'typed_bytes': self.total_bytes, 'poisoned': self.poisoned}

    def full_readback(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        rows = []
        with (self.output / 'CALLS.jsonl').open('rb') as stream:
            for index, raw in enumerate(stream, 1):
                row = json.loads(raw)
                if canonical(row) != raw or row['sequence'] != index:
                    raise ValueError('Full journal mismatch')
                rows.append(row)
        if rows != self.events:
            raise ValueError('Journal original rows changed')
        records = []
        for row in rows:
            if row['kind'] in ('request', 'return', 'exception'):
                expected = row['record']
                path = Path(expected['path'])
                if path.parent != self.records or identity(path) != expected:
                    raise ValueError('Typed identity or owned-path mismatch')
                value = self.codec.decode(path.read_bytes())
                records.append({'call_id': row['call_id'], 'kind': row['kind'],
                    'record': expected, 'complete_typed_decode': True, 'root_type': type(value).__name__})
                del value
        return {'schema': 'ndu.multilayer-ce.complete-original-readback.v1',
            'journal': identity(self.output / 'CALLS.jsonl'), 'events': len(rows),
            'typed_records': len(records), 'records': records,
            'candidate_math_reexecuted': False, 'alias_identity_part_of_value_ABI': False}

    def close(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()
        directory_sync(self.output)
