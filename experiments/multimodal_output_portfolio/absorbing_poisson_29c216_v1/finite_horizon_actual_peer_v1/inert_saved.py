"""Independent stdlib-only decoding of saved typed bytes; no scientific imports."""
from collections import Counter, namedtuple
from fractions import Fraction
import hashlib
import json
import os
from pathlib import PurePosixPath

SavedInterval = namedtuple('SavedInterval', 'lo hi')
PIN_KEYS = {'sequence', 'offset', 'bytes', 'sha256', 'event', 'role', 'case'}


class Checks:
    def __init__(self):
        self.groups = Counter()
        self.failures = []

    def need(self, condition, group, label):
        self.groups[group] += 1
        if not condition:
            self.failures.append({'group': group, 'label': label})
            raise ValueError(group + ': ' + label)

    def report(self):
        return {'predicates_evaluated': sum(self.groups.values()),
                'by_category': dict(sorted(self.groups.items())),
                'failures': self.failures,
                'counts_are_readback_predicates_not_experiments': True}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode()


def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate JSON key: ' + key)
        out[key] = value
    return out


def parse(data):
    return json.loads(data, object_pairs_hook=no_duplicates,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def unpack(value, stats, depth=0):
    if depth > 96:
        raise ValueError('Saved typed depth > 96')
    stats['maximum_depth'] = max(stats['maximum_depth'], depth)
    stats['visited_values'] += 1
    if type(value) is dict:
        keys = set(value)
        if keys == {'$fraction'}:
            a = value['$fraction']
            if type(a) is not list or len(a) != 2 or any(type(x) is not str or len(x) > 11000 for x in a):
                raise ValueError('Invalid Fraction descriptor')
            n, d = map(int, a)
            if d <= 0:
                raise ValueError('Nonpositive saved denominator')
            q = Fraction(n, d)
            if [str(q.numerator), str(q.denominator)] != a:
                raise ValueError('Noncanonical saved Fraction')
            stats['fraction_descriptors'] += 1
            return q
        if keys == {'$interval'}:
            a = value['$interval']
            if type(a) is not list or len(a) != 2:
                raise ValueError('Invalid interval descriptor')
            lo, hi = [unpack(x, stats, depth + 1) for x in a]
            if type(lo) is not Fraction or type(hi) is not Fraction or lo > hi:
                raise ValueError('Invalid ordered saved interval')
            stats['interval_descriptors'] += 1
            return SavedInterval(lo, hi)
        if keys in ({'$tuple'}, {'$list'}):
            tag = next(iter(keys))
            if type(value[tag]) is not list:
                raise ValueError('Invalid sequence descriptor')
            a = [unpack(x, stats, depth + 1) for x in value[tag]]
            stats[tag[1:] + '_descriptors'] += 1
            return tuple(a) if tag == '$tuple' else a
        if any(k.startswith('$') for k in value):
            raise ValueError('Unknown or rejected saved type tag')
        return {k: unpack(v, stats, depth + 1) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError('No untagged floats/arrays/opaque values in successful typed returns')


def pack(value):
    if type(value) is Fraction:
        return {'$fraction': [str(value.numerator), str(value.denominator)]}
    if type(value) is SavedInterval:
        return {'$interval': [pack(value.lo), pack(value.hi)]}
    if type(value) is tuple:
        return {'$tuple': [pack(x) for x in value]}
    if type(value) is list:
        return {'$list': [pack(x) for x in value]}
    if type(value) is dict:
        return {k: pack(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError(type(value).__name__)


def member_name(name):
    p = PurePosixPath(name)
    return (type(name) is str and bool(name) and not p.is_absolute()
            and p.as_posix() == name and '..' not in p.parts and '\\' not in name
            and not name.endswith('/') and '\0' not in name)


def stable_bytes(path, cap):
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        if before.st_size > cap:
            raise ValueError('Original exceeds fixed read cap: ' + str(path))
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    if (len(raw) != before.st_size or before.st_dev != after.st_dev
            or before.st_ino != after.st_ino or before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns or before.st_ctime_ns != after.st_ctime_ns):
        raise ValueError('Original changed while read: ' + str(path))
    return raw


def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise IOError('Own output readback differs')
    return {'name': path.name, 'bytes': len(raw), 'sha256': sha(raw)}


def referenced_pins(value):
    if type(value) is dict:
        if set(value) == PIN_KEYS:
            yield value
        else:
            for child in value.values():
                yield from referenced_pins(child)
    elif type(value) in (list, tuple):
        for child in value:
            yield from referenced_pins(child)
