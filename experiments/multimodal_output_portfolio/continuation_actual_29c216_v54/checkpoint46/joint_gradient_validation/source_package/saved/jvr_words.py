"""Independent saved-word arithmetic. No roots, model imports, or search."""
from fractions import Fraction as F
import hashlib
import json
import re

BITS = 96
MAX_BITS = 12000


class RelationError(ValueError):
    pass


def require(ok, label):
    if not ok:
        raise RelationError(label)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, 'Duplicate saved JSON key')
            out[key] = value
        return out
    def bad(_):
        raise RelationError('Nonfinite JSON or floating-point word')
    return json.loads(raw, object_pairs_hook=pairs, parse_float=bad, parse_constant=bad)


def ratio(word):
    require(type(word) is list and len(word) == 2 and all(type(x) is str for x in word),
            'Exact saved rational string pair')
    n, d = word
    require(len(n) <= 4096 and len(d) <= 4096 and re.fullmatch(r'0|-?[1-9][0-9]*', n)
            and re.fullmatch(r'[1-9][0-9]*', d), 'Canonical saved integer spelling')
    value = F(int(n), int(d))
    require([str(value.numerator), str(value.denominator)] == word, 'Reduced saved rational')
    return bounded(value)


def bounded(x):
    require(type(x) is F and max(x.numerator.bit_length(), x.denominator.bit_length()) <= MAX_BITS,
            'Exact saved arithmetic bit cap')
    return x


def rat(x):
    bounded(x)
    return [str(x.numerator), str(x.denominator)]


def point(x):
    bounded(x)
    return x, x


def interval(a, b):
    require(bounded(a) <= bounded(b), 'Nonempty saved interval')
    return a, b


def unpack(word):
    require(type(word) is list and len(word) == 2, 'Saved interval pair')
    return interval(ratio(word[0]), ratio(word[1]))


def pack(x):
    return [rat(x[0]), rat(x[1])]


def plus(a, b):
    return interval(a[0] + b[0], a[1] + b[1])


def minus(a, b):
    return interval(a[0] - b[1], a[1] - b[0])


def product(a, b):
    terms = [x * y for x in a for y in b]
    return interval(min(terms), max(terms))


def scale(a, c):
    return product(a, point(c))


def quotient(a, b):
    require(b[0] > 0, 'Saved derivative denominator strictly positive')
    return product(a, interval(F(1) / b[1], F(1) / b[0]))


def square(a):
    ends = (a[0] * a[0], a[1] * a[1])
    return interval(F(0) if a[0] <= 0 <= a[1] else min(ends), max(ends))


def intersection(a, b):
    return interval(max(a[0], b[0]), min(a[1], b[1]))


def total(values):
    ans = point(F(0))
    for value in values:
        ans = plus(ans, value)
    return ans


def equal_relation(actual, expected, label):
    # Canonical bytes distinguish booleans from integers and exact schemas.
    require(canonical(actual) == canonical(expected), label)


class Audit:
    def __init__(self, emit, guard):
        self.emit, self.guard, self.count = emit, guard, 0
        self.roots = 0
        self.targets = {}

    def check(self, ok, label):
        self.guard()
        require(type(label) is str and len(label) <= 180, 'Bounded saved check label')
        self.count += 1
        require(self.count <= 12000, 'Finite whole-reader relation budget')
        self.emit({'index': self.count - 1, 'kind': 'positive', 'label': label,
                   'passed': bool(ok)})
        require(ok, label)

    def equal(self, actual, expected, label, target=None):
        self.check(canonical(actual) == canonical(expected), label)
        if target is not None:
            require(target not in self.targets, 'Unique negative-control target')
            self.targets[target] = {'original': actual, 'expected': expected, 'label': label}

    def root(self, word, radicand, label):
        saved = unpack(word)
        unit = 1 << BITS
        a, b = saved[0] * unit, saved[1] * unit
        self.check(a.denominator == b.denominator == 1 and a >= 0 and b >= 0,
                   label + ': Q96 nonnegative grid')
        # These four exact squared inequalities uniquely identify floor/ceil.
        step = F(1, unit)
        self.check(saved[0] ** 2 <= radicand[0] < (saved[0] + step) ** 2,
                   label + ': lower floor square')
        self.check((saved[1] == 0 and radicand[1] == 0) or
                   ((saved[1] - step) ** 2 < radicand[1] <= saved[1] ** 2),
                   label + ': upper ceil square')
        self.check(radicand[0] >= 0 and saved[0] <= saved[1], label + ': directed interval')
        self.roots += 1
        self.check(self.roots <= 295, 'At most 255 forward + 40 JVP scalar root witnesses')
        return saved
