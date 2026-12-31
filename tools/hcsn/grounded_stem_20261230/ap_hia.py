"""Independent replay of the new rational readout on a sealed private trace."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, SOURCE
from sv_hia import _check, _load, need

FIT = '20a7fbd8e8ac8abb24506a93ae70b00075cf0c03fc187bb856cc8806c4a2d09e'
SPEC = '603170f84a5daa7926fe64c4c8a24316c192a7872c076724ec13755200a86dea'
CAP = 10**120
I = list(range(16))


def _fit():
    return _load('ap_fit.json', FIT)


def payload(which='target'):
    return _fit()['models'][which]


def writes():
    w = payload('init')
    log = []
    for e in _fit()['changes']:
        r, s, old, new = (e[k] for k in ('row', 'col', 'from', 'to'))
        need(4 <= r < 8 and w[r][s] == old and min(e['gain']) >= 3, 'journal')
        w[r][s] = new
        log.append((r, s, old, new))
    need(w == payload(), 'child')
    return log


def _op(code, a, b):
    if a is None or b is None:
        return None
    if code == 0:
        r = a + b
    elif code == 1:
        r = a - b
    elif code == 2:
        r = a * b
    elif code == 3:
        r = a / b if b else None
    elif code == 4:
        r = abs(a - b)
    elif code == 5:
        r = max(a, b) / min(a, b) if min(a, b) else None
    else:
        raise ValueError('code')
    if r is None or abs(r.numerator) > CAP or r.denominator > CAP:
        return None
    return r


def _fold(code, xs):
    v = xs[0]
    for u in xs[1:]:
        v = _op(code, v, u)
    return v


def _values(xs, codes):
    start = xs[0]
    sign, accum, term = 0, Fraction(0), start
    for code, x in zip(codes, xs[1:]):
        start = _op(code, start, x)
        if code < 2:
            accum = _op(sign, accum, term)
            sign, term = code, x
        else:
            term = _op(code, term, x)
    pair = _op(2, *xs[:2])
    prod = _fold(2, xs[1:])
    rest = xs[2:]
    prefix = _fold(0, xs[:-1])
    values = [start, _fold(0, xs), _op(4, xs[0], _fold(0, xs[1:])), _fold(2, xs),
              _fold(5, xs), _op(sign, accum, term), _op(4, prefix, xs[-1]),
              _op(2, prefix, xs[-1]), _fold(0, [pair]+rest),
              _op(4, pair, _fold(0, rest)) if rest else pair,
              _op(0, xs[0], prod), _op(4, xs[0], prod),
              _fold(2, [_op(0, *xs[:2])]+rest), _fold(2, [_op(4, *xs[:2])]+rest),
              _op(codes[0], *xs[:2]), _op(codes[-1], *xs[-2:])]
    return [None if v is None else f'{v.numerator}/{v.denominator}' for v in values]


def verify(proposal_path, expected, weights=None, parent=None):
    raw = Path(proposal_path).read_bytes()
    need(sha256(raw).hexdigest() == expected, 'commitment')
    t = json.loads(raw)
    need(t['binding'][0] == FIT and len(t['items']) == 1000 and t['methods'][:6] ==
         ['init', 'left', 'right', 'joint', 'target', 'direct'], 'binding')
    spec = _load('ap_weights.json', SPEC)
    base = payload('init') if parent is None else parent
    child = payload() if weights is None else weights
    _check(base)
    _check(child)
    need(base == payload('init') == spec['init'] and child == payload() and
         base[:4] == child[:4], 'readback')
    compose, log = compile_ops()
    for e in range(4):
        need(compose(I, child[e]) == [4 * (s % 4) + e for s in I], 'event row')
    seen = changed = 0
    for item in t['items']:
        o, out = item['obs'], item['out']
        if o is None:
            need(out[:6] == [None] * 6, 'skip')
            continue
        nums, acts, events = o['nums'], o['acts'], o['events']
        need(2 <= len(nums) <= 12 and len(acts) == len(nums)-1 and len(events) == 2
             and all(type(c) is int and 0 <= c <= 3 for c in acts+events), 'inputs')
        locks = o['locks']
        need(len(locks) == len(acts) and all(type(e) is bool for e in locks), 'locks')
        state = I
        for e in events:
            state = compose(state, child[e])
        r, s = min(7, len(nums)+2), state[0]
        k = compose(state, child[r])[0]
        i = compose(state, base[r])[0]
        values = _values([Fraction(v) for v in nums], acts)
        fb = 0 if any(locks) else i if values[i] is not None else 1
        j = 0 if any(locks) else k if values[k] is not None else fb
        need(values[fb] is not None and (r, s, k, j) ==
             (o['row'], o['col'], o['k'], o['j']), 'branch')
        need(out[0] == values[fb] and out[4] == values[j] == out[5], 'result')
        seen += 1
        changed += out[0] != out[4]
    need(log['good'] == 4 + 4*seen, 'execution count')
    SOURCE.check()
    return dict(pin=expected, vm=log, writes=len(writes()), parsed=seen, changes=changed,
                parent_readback=parent is not None, target_readback=weights is not None)


if __name__ == '__main__':
    print(json.dumps(verify(sys.argv[1], sys.argv[2]), sort_keys=True, separators=(',', ':')))
