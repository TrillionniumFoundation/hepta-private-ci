"""Bounded exact arithmetic and phased, fixed-file I/O for saved Q64 review."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time

BITS = 16384
PRE_BITS = 32770
OUTPUT_CAP = 4 << 20
START = time.monotonic()
OPS = 0
MAX_PRE_BITS = 0
WRITTEN = 0
OPEN_LOG = []
PHASE = 'own'
READ_ALLOWED = set()
DEFERRED = set()
WRITE_ALLOWED = set()


def need(ok, why):
    if not ok:
        raise ValueError(why)


def tick():
    need(time.monotonic()-START < 45 and time.process_time() < 26, 'result-reserve work budget')


def bounded(x):
    need(type(x) is F and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= BITS,
         'exact scalar bit cap; no truncation')
    return x


def parse(x):
    need(type(x) is str and len(x) <= 10000 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?', x), 'bounded rational lexeme')
    need(all(len(t.lstrip('-')) <= 4933 for t in x.split('/')), 'pre-integer lexical digit bound')
    value = bounded(F(x))
    need(str(value) == x, 'canonical saved rational')
    return value


def pre(*estimates):
    global OPS, MAX_PRE_BITS
    tick()
    value = max(estimates)
    need(value <= PRE_BITS, 'preoperation integer bit bound')
    OPS += 1
    MAX_PRE_BITS = max(MAX_PRE_BITS, value)


def add(a, b):
    bounded(a); bounded(b)
    pre(max(abs(a.numerator).bit_length()+b.denominator.bit_length(),
            abs(b.numerator).bit_length()+a.denominator.bit_length())+1,
        a.denominator.bit_length()+b.denominator.bit_length())
    return bounded(a+b)


def sub(a, b):
    return add(a, -b)


def mul(a, b):
    bounded(a); bounded(b)
    pre(abs(a.numerator).bit_length()+abs(b.numerator).bit_length(),
        a.denominator.bit_length()+b.denominator.bit_length())
    return bounded(a*b)


def div(a, b):
    bounded(a); bounded(b)
    need(b != 0, 'nonzero exact divisor')
    pre(abs(a.numerator).bit_length()+b.denominator.bit_length(),
        a.denominator.bit_length()+abs(b.numerator).bit_length())
    return bounded(a/b)


def pos(x):
    return max(F(0), x)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def jb(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))+'\n').encode()


def unique(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'unique JSON keys')
            out[key] = value
        return out
    def number(s):
        x = float(s)
        need(math.isfinite(x), 'finite metadata float')
        return x
    return json.loads(raw, object_pairs_hook=pairs, parse_float=number,
                      parse_constant=lambda _: need(False, 'finite JSON'))


def hook(event, args):
    if event.startswith(('socket.', 'subprocess.')) or event in ('os.system','os.fork','os.posix_spawn'):
        raise RuntimeError('no network or child execution in saved-scalar review')
    if event != 'open':
        return
    path, mode, flags = args
    need(isinstance(path, (str, bytes, os.PathLike)), 'no ambient descriptor opens')
    path = os.fsdecode(path)
    write = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
    allowed = WRITE_ALLOWED if write else READ_ALLOWED | (DEFERRED if PHASE == 'audit' else set())
    need(path in allowed, 'fixed phased open allowlist: '+path)
    need(len(OPEN_LOG)<256, 'bounded open audit')
    OPEN_LOG.append(dict(path=path, write=write, phase=PHASE))


def read(ref):
    tick()
    path = Path(ref['path'])
    need(path.is_absolute() and '..' not in path.parts, 'absolute fixed input')
    for p in (path, *path.parents):
        need(not p.is_symlink(), 'no input symlink')
    need(path.stat().st_nlink == 1 and path.stat().st_size == ref['bytes'] <= 4 << 20,
         'bounded fixed input size')
    raw = path.read_bytes()
    need(pin(raw) == {k:ref[k] for k in ('bytes','sha256')}, 'full input byte identity')
    return raw


def emit(path, value, compressed=False):
    global WRITTEN
    raw = jb(value)
    need(len(raw) <= OUTPUT_CAP, 'raw result bound')
    body = gzip.compress(raw, compresslevel=6, mtime=0) if compressed else raw
    limit = OUTPUT_CAP if Path(path).name in ('END.json','STOPPED.json') else OUTPUT_CAP-(128<<10)
    need(WRITTEN+len(body) <= limit, 'shared complete output cap with terminal-receipt reserve')
    with Path(path).open('xb') as f:
        f.write(body); f.flush(); os.fsync(f.fileno())
    WRITTEN += len(body)
    return dict(stored=pin(body), raw=pin(raw), compressed=compressed)
