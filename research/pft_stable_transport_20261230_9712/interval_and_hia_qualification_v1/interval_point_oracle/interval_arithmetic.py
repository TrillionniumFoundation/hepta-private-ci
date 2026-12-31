"""Finite binary64 enclosures; no BLAS reductions or exact-query fallback."""
from fractions import Fraction as F
import hashlib
import json
import math
import re
import numpy as np

CAPS = dict(columns=768, workers=8, input_lines=8192, fraction_bits=8192,
            exact_ops=5000000, float_endpoint_ops=50000000, rounds=96,
            message_bytes=32768, initial_bytes=16777216)


class ProtocolError(ValueError):
    pass


class LimitError(ValueError):
    pass


class Ledger:
    def __init__(self, trace, limits=None):
        self.trace, self.work = trace, {}
        self.caps = dict(CAPS)
        trace.update(status='preparing', completed=False, work=self.work,
                     queries=[], responses=[], received_responses=[], initial_distribution=[])
        if limits is not None:
            self.need(type(limits) is dict and set(limits) <= set(CAPS), 'unknown limit')
            for k, v in limits.items():
                self.need(type(v) is int and 1 <= v <= CAPS[k], 'limits may only decrease')
                self.caps[k] = v
        trace['caps'] = dict(self.caps)

    def inc(self, name, count=1):
        self.work[name] = self.work.get(name, 0) + int(count)

    def need(self, condition, text):
        self.inc('checks_attempted')
        if not bool(condition): raise ProtocolError(text)
        self.inc('checks_completed')

    def check(self, value):
        self.inc('fraction_checks_attempted')
        if type(value) not in (int, F): raise ProtocolError('exact int/Fraction required')
        q = F(value)
        bits = max(abs(q.numerator).bit_length(), q.denominator.bit_length())
        self.work['max_fraction_bits_observed'] = max(bits, self.work.get('max_fraction_bits_observed', 0))
        if bits > self.caps['fraction_bits']: raise LimitError('fraction bit cap')
        self.inc('fraction_checks_completed')
        return q

    def op(self, kind, x, y=None):
        self.inc('exact_ops_attempted')
        if self.work['exact_ops_attempted'] > self.caps['exact_ops']: raise LimitError('exact arithmetic cap')
        if kind == 'add': z = x + y
        elif kind == 'sub': z = x - y
        elif kind == 'mul': z = x * y
        elif kind == 'div': z = x / y
        elif kind == 'ceil': z = F(-(-x.numerator // x.denominator))
        else: raise ValueError('unknown exact operation')
        z = self.check(z)
        self.inc('exact_ops_completed')
        return z

    def add(self, x, y): return self.op('add', x, y)
    def sub(self, x, y): return self.op('sub', x, y)
    def mul(self, x, y): return self.op('mul', x, y)
    def div(self, x, y): return self.op('div', x, y)
    def sq(self, x): return self.mul(x, x)

    def total(self, items):
        out = F(0)
        for q in items: out = self.add(out, q)
        return out


class Interval:
    def __init__(self, lo, hi):
        self.lo, self.hi = np.asarray(lo, dtype=np.float64), np.asarray(hi, dtype=np.float64)

    def take(self, indices):
        return Interval(self.lo[indices], self.hi[indices])


class FloatIntervals:
    def __init__(self, ledger):
        self.a = ledger

    def box(self, lo, hi):
        z = Interval(lo, hi)
        self.a.need(z.lo.shape == z.hi.shape, 'interval shape mismatch')
        self.a.need(np.all(np.isfinite(z.lo)) and np.all(np.isfinite(z.hi)), 'nonfinite interval')
        self.a.need(np.all(z.lo <= z.hi), 'reversed interval')
        return z

    def from_q(self, value):
        a = self.a
        a.inc('fraction_conversions_attempted')
        q = a.check(value)
        try: f = float(q)
        except (OverflowError, ValueError) as error:
            raise ProtocolError('Fraction conversion overflow') from error
        a.need(math.isfinite(f), 'nonfinite Fraction conversion')
        fq = a.check(F.from_float(f))
        if fq == q:
            lo = hi = f
        else:
            with np.errstate(over='raise', invalid='raise', under='ignore'):
                a.inc('conversion_nextafter_attempted')
                adjacent = float(np.nextafter(np.float64(f), np.float64(math.inf if fq < q else -math.inf)))
                a.inc('conversion_nextafter_completed')
            lo, hi = (f, adjacent) if fq < q else (adjacent, f)
        a.need(math.isfinite(lo) and math.isfinite(hi), 'conversion enclosure nonfinite')
        a.need(a.check(F.from_float(lo)) <= q <= a.check(F.from_float(hi)), 'conversion failed exact enclosure')
        out = self.box(lo, hi)
        a.inc('fraction_conversions_completed')
        return out

    def array(self, pairs):
        return self.box([float(z.lo) for z in pairs], [float(z.hi) for z in pairs])

    def _point(self, kind, x, y):
        a = self.a
        shape = np.broadcast_shapes(np.shape(x), np.shape(y))
        n = math.prod(shape) if shape else 1
        a.inc('float_kernels_attempted')
        a.inc('float_endpoint_ops_attempted', n)
        if a.work['float_endpoint_ops_attempted'] > a.caps['float_endpoint_ops']:
            raise LimitError('float endpoint operation cap')
        fn = {'add': np.add, 'mul': np.multiply, 'div': np.divide}[kind]
        with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
            raw = fn(x, y, dtype=np.float64)
            a.need(np.all(np.isfinite(raw)), 'nonfinite operation')
            a.inc('outward_nextafter_attempted', 2 * n)
            lo = np.nextafter(raw, np.float64(-math.inf))
            hi = np.nextafter(raw, np.float64(math.inf))
            a.need(np.all(np.isfinite(lo)) and np.all(np.isfinite(hi)), 'outward overflow')
            a.inc('outward_nextafter_completed', 2 * n)
        out = self.box(lo, hi)
        a.inc('float_endpoint_ops_completed', n)
        a.inc('float_kernels_completed')
        return out


    def add(self, x, y):
        low = self._point('add', x.lo, y.lo)
        high = self._point('add', x.hi, y.hi)
        return self.box(low.lo, high.hi)

    def neg(self, x):
        return self.box(np.negative(x.hi), np.negative(x.lo))

    def sub(self, x, y):
        return self.add(x, self.neg(y))

    def _four(self, kind, x, y):
        values = [self._point(kind, a, b) for a, b in
                  ((x.lo, y.lo), (x.lo, y.hi), (x.hi, y.lo), (x.hi, y.hi))]
        lo, hi = values[0].lo, values[0].hi
        for z in values[1:]:
            lo, hi = np.minimum(lo, z.lo), np.maximum(hi, z.hi)
        return self.box(lo, hi)

    def mul(self, x, y):
        return self._four('mul', x, y)

    def div(self, x, y):
        self.a.need(np.all((y.hi < 0) | (y.lo > 0)), 'division interval contains zero')
        return self._four('div', x, y)

    def nonnegative(self, x):
        self.a.need(np.all(x.hi >= 0), 'known nonnegative quantity has negative upper bound')
        return self.box(np.maximum(x.lo, 0.0), x.hi)

    def square(self, x):
        return self.nonnegative(self.mul(x, x))

    def total(self, x):
        self.a.need(x.lo.ndim == 1 and x.lo.size > 0, 'nonempty one-dimensional sum')
        while x.lo.size > 1:
            n = x.lo.size
            paired = self.add(x.take(slice(0, n - 1, 2)), x.take(slice(1, n, 2)))
            if n % 2:
                x = self.box(np.concatenate((paired.lo, x.lo[-1:])),
                             np.concatenate((paired.hi, x.hi[-1:])))
            else:
                x = paired
        return self.box(x.lo[0], x.hi[0])


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def load(raw, a):
    a.need(type(raw) is bytes and len(raw) <= a.caps['message_bytes'], 'message bytes/cap')
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out: raise ProtocolError('duplicate JSON key')
            out[k] = v
        return out
    def invalid(_): raise ProtocolError('nonfinite JSON constant')
    obj = json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)
    a.need(type(obj) is dict and dump(obj) == raw, 'canonical JSON required')
    return obj


def qout(q, a):
    q = a.check(q)
    return dict(n=hex(q.numerator), d=hex(q.denominator))


def qin(obj, a):
    a.need(type(obj) is dict and set(obj) == {'n', 'd'}, 'fraction roster')
    ns, ds = obj['n'], obj['d']
    cap = (a.caps['fraction_bits'] + 3) // 4 + 3
    a.need(all(type(s) is str and len(s) <= cap and re.fullmatch(r'-?0x[0-9a-f]+', s)
               for s in (ns, ds)), 'bounded hex fraction')
    n, d = int(ns, 16), int(ds, 16)
    a.need(d > 0 and hex(n) == ns and hex(d) == ds and math.gcd(n, d) == 1, 'reduced canonical fraction')
    return a.check(F(n, d))


def iout(z, a):
    a.need(z.lo.ndim == z.hi.ndim == 0, 'wire interval must be scalar')
    lo, hi = float(z.lo), float(z.hi)
    a.need(math.isfinite(lo) and math.isfinite(hi) and lo <= hi, 'wire interval invalid')
    return [lo.hex(), hi.hex()]


def iin(obj, a):
    a.need(type(obj) is list and len(obj) == 2, 'wire interval roster')
    values = []
    for s in obj:
        a.need(type(s) is str and len(s) <= 32, 'bounded float hex')
        try: x = float.fromhex(s)
        except (ValueError, OverflowError) as error: raise ProtocolError('invalid float hex') from error
        a.need(math.isfinite(x) and x.hex() == s, 'canonical finite float hex')
        values.append(a.check(F.from_float(x)))
    a.need(values[0] <= values[1], 'wire interval reversed')
    return tuple(values)


def record_bytes(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
