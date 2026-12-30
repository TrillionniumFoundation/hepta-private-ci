"""Independent saved-word arithmetic and finite cash geometry.

No producer/frontier import, root finder, isqrt, model, target, or native call.
These routines check given square endpoints; they never generate a square root.
"""
from fractions import Fraction
import hashlib
import json
import math

F = Fraction
P = F(1, 2000)
B = F(1, 16)
BOX = (-B, F(1))
FLOW_FACTOR = F(4, 5)
ORDER = ('stop', 'flow', 'reset')
ATOM_WORDS = tuple(tuple(1 if (i & (1 << (3-j))) else -1 for j in range(4)) for i in range(16))
MAX_BITS = 16384


class Rejected(ValueError):
    pass


class Audit:
    def __init__(self, guard=lambda: None):
        self.guard = guard
        self.count = 0
        self.digest = hashlib.sha256()

    def require(self, condition, relation):
        self.guard()
        self.count += 1
        self.digest.update((str(self.count) + ':' + relation + '\n').encode())
        if not condition:
            raise Rejected(relation)


def limited(v):
    if type(v) is not F or max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > MAX_BITS:
        raise Rejected('Rational exceeds the fixed 16384-bit arithmetic envelope')
    return v


def decimal(s):
    if type(s) is not str or not 1 <= len(s) <= 5000:
        raise Rejected('Canonical bounded decimal string required')
    digits = s[1:] if s.startswith('-') else s
    if not digits or not digits.isascii() or not digits.isdigit() or (digits != '0' and digits[0] == '0') or s == '-0':
        raise Rejected('Noncanonical decimal string')
    n = 0
    for i in range(0, len(digits), 9):
        part = digits[i:i+9]
        n = n * 10**len(part) + int(part)
        if n.bit_length() > MAX_BITS:
            raise Rejected('Integer bit envelope')
    return -n if s.startswith('-') else n


def number(v):
    if type(v) is F:
        return limited(v)
    if type(v) is not dict or set(v) != {'n', 'd'}:
        raise Rejected('Only exact reduced n/d words are accepted')
    n, d = decimal(v['n']), decimal(v['d'])
    if d <= 0 or math.gcd(n, d) != 1:
        raise Rejected('Unreduced rational or nonpositive denominator')
    return limited(F(n, d))


def interval(v):
    if type(v) is not dict or set(v) != {'lo', 'hi'}:
        raise Rejected('Exact lo/hi interval required')
    a, b = number(v['lo']), number(v['hi'])
    if a > b:
        raise Rejected('Reversed interval')
    return a, b


def clipped(v, domain):
    a, b = max(v[0], domain[0]), min(v[1], domain[1])
    if a > b:
        raise Rejected('Empty proved-domain intersection')
    return a, b


def dyadic72(v):
    scale = 1 << 72
    lo, hi = v
    return F((lo.numerator * scale) // lo.denominator, scale), F(-((-hi.numerator * scale) // hi.denominator), scale)


def mean_var(probabilities, values):
    if len(probabilities) != len(values) or len(values) not in (2, 16):
        raise Rejected('Declared two/16-atom support required')
    if any(type(p) is not F or p <= 0 or p.denominator.bit_length() > 1200 for p in probabilities) or sum(probabilities, F(0)) != 1:
        raise Rejected('Complete strictly positive normalized original law required')
    if any(type(v) is not F or not BOX[0] <= v <= BOX[1] for v in values):
        raise Rejected('All child values must remain inside the common box')
    # Raw moments give an implementation distinct from the consumer's centered sum.
    mu = F(0)
    second = F(0)
    for p, v in zip(probabilities, values):
        mu = limited(mu + limited(p * v))
        second = limited(second + limited(limited(p * v) * v))
    variance = limited(second - limited(mu * mu))
    if variance < 0:
        raise Rejected('Negative exact variance')
    return mu, variance


def check_point(record, p, values, h, beta, audit, parent=False):
    audit.require((len(p), h, beta) in ((16, F(1, 4), F(1, 2)), (2, F(1, 2), F(1, 4))), 'Risk layer, support, h and beta')
    audit.require([number(x) for x in record['p']] == list(p) and [number(x) for x in record['values']] == list(values), 'Point exact probability/value operands')
    audit.require(number(record['h']) == h and number(record['beta']) == beta, 'Point exact h/beta fields')
    mu, variance = mean_var(p, values)
    rad = limited(F(1) + variance / h)
    audit.require(number(record['mu']) == mu and number(record['variance']) == variance, 'Mean and variance from independent raw moments')
    if parent:
        audit.require(record['schema'] == 'ndu.Gplus.positive-box.point.v1' and record['n'] == len(p), 'Parent point schema and support')
        root = record['sigma']; bits = 72
        audit.require(number(root['operand']) == rad and root['grid_bits'] == bits, 'Parent square operand and grid')
    else:
        root = record['sqrt']; bits = 96
        audit.require(number(record['radicand']) == rad and root['bits'] == bits, 'New square operand and grid')
    lo, hi = number(root['lower']), number(root['upper'])
    audit.require(1 <= lo <= hi and lo * lo <= rad <= hi * hi and hi - lo <= F(1, 1 << bits), 'Saved nonnegative square endpoint inequalities')
    audit.require((lo * (1 << bits)).denominator == 1 and (hi * (1 << bits)).denominator == 1, 'Endpoint membership in the declared dyadic grid')
    if not parent:
        audit.require((lo == hi and lo * lo == rad) or (hi-lo == F(1, 1 << bits) and lo*lo < rad < hi*hi), 'Exact/adjacent floor-ceiling square witness')
    raw = (limited(mu + h * beta * (1-hi)), limited(mu + h * beta * (1-lo)))
    if parent:
        saved = interval(record['G'])
        audit.require(saved[0] <= raw[0] <= raw[1] <= saved[1], 'Parent outward risk value contains its square bounds')
        audit.require(record['support_clipping_required'] is False and record['joint_box_proof_required'] is True, 'Parent positive-box branch declaration')
        return saved
    audit.require(interval(record['raw_value']) == raw, 'New risk raw value is the exact saved square formula')
    value = clipped(raw, (min(values), max(values)))
    audit.require(interval(record['value']) == value, 'New risk support clipping is nonempty and exact')
    return value


def parent_enclosure(record, p, child_intervals, h, beta, audit):
    audit.require(record['schema'] == 'ndu.Gplus.positive-box.enclosure.v1', 'Parent enclosure schema')
    audit.require([interval(x) for x in record['children']] == list(child_intervals), 'Parent own continuation intervals, not substituted optima')
    left = check_point(record['lower_evaluation'], p, [x[0] for x in child_intervals], h, beta, audit, True)
    right = check_point(record['upper_evaluation'], p, [x[1] for x in child_intervals], h, beta, audit, True)
    raw = interval(record['unclipped'])
    audit.require(raw[0] <= left[0] and right[1] <= raw[1] and tuple(number(x) for x in record['proved_box']) == BOX, 'Parent enclosure outwardness and proved box')
    value = clipped(raw, BOX)
    audit.require(interval(record['value']) == value, 'Parent enclosure exact box intersection')
    return value


def fees(source):
    if type(source) is not dict or set(source) != {'emit', 'refine', 'root', 'flow', 'entry', 'reset', 'decision'}:
        raise Rejected('Complete original tariff required')
    f = {k: number(v) for k, v in source.items()}
    if not (f['emit'] > 0 and f['refine'] > 0 and f['root'] >= 10*P and f['flow'] == f['refine'] + 4*P and f['entry'] == f['reset'] == f['decision'] == P and B-f['root'] >= P+f['emit']):
        raise Rejected('Original fee identity, positivity and initial Stop reserve')
    return f


def geometry(f, sparse):
    """Construct histories from remaining actions, independently of saved node rows."""
    nodes = {}
    pending = [('root', (), 2, 1, B-f['root'], False, None, None, None)]
    while pending:
        key, history, t, k, cash, entered, parent, via, atom = pending.pop()
        if key in nodes or len(nodes) >= (83 if sparse else 818):
            raise Rejected('History duplication or finite geometry envelope')
        decision = P if t else F(0)
        first_fee = F(0) if entered else P
        legal = {'stop': cash-decision >= f['emit'],
                 'flow': bool(t and cash-decision-f['flow']-first_fee >= (P if t-1 else F(0))+f['emit']),
                 'reset': bool(t and k and cash-decision-P >= P+f['emit'])}
        if sparse:
            flow_mask = key in ('root', 'root/f0', 'root/f15', 'root/f0/r', 'root/f15/r')
            reset_mask = key in ('root/f0', 'root/f15')
            legal['flow'] = legal['flow'] and flow_mask
            legal['reset'] = legal['reset'] and reset_mask
        if not legal['stop']:
            raise Rejected('A declared successor loses its mandatory Stop reserve')
        flow = [key+'/f'+str(i) for i in range(16)] if legal['flow'] else []
        reset = key+'/r' if legal['reset'] else None
        nodes[key] = {'key': key, 'history': [list(x) if len(x) == 1 else [x[0], x[1], list(x[2])] for x in history],
                      'remaining_flows': t, 'remaining_resets': k, 'cash': cash, 'entry_paid': entered,
                      'physical_ticks': 16*(2-t), 'parent_key': parent, 'parent_action': via,
                      'parent_atom': atom, 'legal': legal, 'children': {'flow': flow, 'reset': reset}}
        # Stack ordering yields the normative complete preorder without trusting it.
        if reset is not None:
            pending.append((reset, history+(('reset',),), t, k-1, cash-decision-P, entered, key, 'reset', None))
        for i in reversed(range(len(flow))):
            pending.append((flow[i], history+(('flow', i, ATOM_WORDS[i]),), t-1, k, cash-decision-f['flow']-first_fee, True, key, 'flow', i))
    if sum(n['legal']['flow'] for n in nodes.values()) > (5 if sparse else 50) or sum(n['legal']['reset'] for n in nodes.values()) > (2 if sparse else 17):
        raise Rejected('Action-count geometry envelope')
    return nodes


def compare_geometry(saved, expected, audit):
    audit.require(set(saved) == set(expected), 'Complete geometry field set')
    for key, value in expected.items():
        got = number(saved[key]) if key == 'cash' else saved[key]
        equal = got == value if key == 'cash' else json.dumps(got, sort_keys=True, allow_nan=False) == json.dumps(value, sort_keys=True, allow_nan=False)
        audit.require(equal, 'Geometry field ' + key)


def canonical_json(raw):
    """Parse every key and preserve Python integer precision; reject duplicates/nonfinite."""
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise Rejected('Duplicate JSON key')
            out[k] = v
        return out
    def bad(value):
        raise Rejected('Nonfinite JSON constant ' + value)
    def finite_float(word):
        value = float(word)
        if not math.isfinite(value):
            raise Rejected('Nonfinite JSON exponent conversion')
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad, parse_float=finite_float)
