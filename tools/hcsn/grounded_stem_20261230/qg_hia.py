"""Check typed expression traces with the repository VM and exact Fraction arithmetic."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, SOURCE
from sv_hia import _check, _load, need

SPEC = 'a2c1711ffcf917a6151f9396f33e4b2ac143c28f5119b6daf73e64563098224f'
SELECT = '6d76fd08db0777c99346b6426d82fefe2b564091d566ecfeaac14c25e333c0b5'
I = list(range(16))
CAP = 10**120


def spec():
    return _load('qg_weights.json', SPEC)


def payload(which='quantities'):
    need(which in ('quantities', 'query'), 'bank')
    return spec()['weights'] if which == 'quantities' else _load('qg_focus.json', SELECT)['weights']


def _digest(v):
    return sha256(json.dumps(v, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def _combine(a, b, sign):
    d = dict(a)
    for k, v in b:
        d[k] = d.get(k, 0) + sign*v
    return [[k, d[k]] for k in sorted(d) if d[k]]


def _relation(a, b, goal):
    if a == b:
        return 0
    c = _combine(a, b, 1)
    if c and sum(abs(x) for _, x in c) < sum(abs(x) for _, x in a+b):
        return 1
    return 2 if _combine(a, b, -1) == goal else 3


def _measure(units, u, per):
    d, a, b = units[u]
    if not per:
        return [[d, 1]], Fraction(a, b)
    e, c, f = units[per]
    need(d != e, 'empty rate')
    return _combine([[d, 1]], [[e, 1]], -1), Fraction(a*f, b*c)


def _pack(x):
    need(0 <= x.numerator <= CAP and 1 <= x.denominator <= CAP, 'range')
    return f'{x.numerator}/{x.denominator}'


def _select(compose, bank, r, x, y):
    need(all(type(k) is int and 0 <= k < 4 for k in (x, y)), 'events')
    s = compose(compose(I, bank[x]), bank[y])
    need(s[0] == 4*x+y and 4 <= r <= 7, 'address')
    return s[0], compose(s, bank[r])[0]


def _row(item, compose, w, head, units):
    g = item['g'] if head is not None else item
    e = g['e']
    goal, scale = _measure(units, *e['goal'])
    need(len(g['steps']) == len(e['terms'])-1 and 2 <= len(e['terms']) <= 12, 'arity')
    atoms = []
    last = -1
    for t in e['terms']:
        d, factor = _measure(units, t['unit'], t['per'])
        v = Fraction(*map(int, t['v'])) * factor
        _pack(v)
        lo, hi = t['span']
        need(last <= lo < hi, 'span order')
        last = hi
        atoms.append((d, v))
    dim, a = atoms[0]
    for i, z in enumerate(g['steps'], 1):
        right, b = atoms[i]
        r = 4 + _relation(dim, right, goal)
        c, op = _select(compose, w, r, e['terms'][i]['role'], e['intent'])
        need((i, r, c, op) == (z['operand'], z['row'], z['col'], z['k']), 'branch')
        if r == 4 and op in (1, 2, 5):
            need(op != 5 or len(atoms) == 2, 'compare')
            a = a+b if op == 1 else a-b if op == 2 else abs(a-b)
        elif r == 5 and op == 3:
            dim, a = _combine(dim, right, 1), a*b
        elif r == 6 and op == 4:
            need(bool(b), 'division')
            dim, a = _combine(dim, right, -1), a/b
        else:
            raise ValueError('invalid units')
        need(dim == z['dim'] and _pack(a) == z['value'], 'derived value')
    need(dim == goal and _pack(a/scale) == g['out'], 'goal')
    if head is not None:
        q = item['query']
        r = 4 + e['intent']
        c, k = _select(compose, head, r, q['mode'], q['count'])
        need((r, c, k) == (q['r'], q['c'], q['k']) and k == q['mode']+1, 'selection')
        if k != 1:
            slot = q['slot']
            need(q['count'] == 1 and 0 <= slot < len(atoms), 'binding')
            need(k != 2 or slot == 0, 'initial')
            need(k != 3 or e['terms'][slot]['owner'] in e['requested'], 'owner')
            need(k != 4 or e['terms'][slot]['role'] in (1, 2), 'action')
            dim, a = atoms[slot]
        need(dim == goal and _pack(a/scale) == item['out'], 'projection')
    return len(g['steps'])


def verify(path, expected, weights=None, selectors=None):
    """The host supplies lexical observations. Only non-rejected graphs are replayed."""
    data = Path(path).read_bytes()
    need(sha256(data).hexdigest() == expected, 'private trace')
    panel = json.loads(data)
    w = payload() if weights is None else weights
    _check(w)
    need(w == payload() and panel['spec'] == _digest(spec()), 'units and weights')
    head = None
    if 'focus' in panel:
        head = payload('query') if selectors is None else selectors
        _check(head)
        need(head == payload('query') and panel['focus'] == _digest(head), 'query table')
    else:
        need(selectors is None, 'unexpected selector')
    compose, log = compile_ops()
    for bank in ([w, head] if head is not None else [w]):
        for i in range(4):
            need(compose(I, bank[i]) == [4*(x % 4)+i for x in I], 'transition')
    need(list(map(len, panel['items'])) == [7473, 1000, 1000], 'panels')
    counts = []
    steps = 0
    units = spec()['units']
    for source in panel['items']:
        n = 0
        for item in source:
            if 'error' in item:
                need(len(item) == 1, 'reject payload')
                continue
            steps += _row(item, compose, w, head, units)
            n += 1
        counts.append(n)
    need(log['good'] == 4+3*steps+(4+3*sum(counts) if head is not None else 0), 'VM calls')
    SOURCE.check()
    return dict(pin=expected, checked=counts, steps=steps, vm=log,
                map_readback=weights is not None, selector_readback=selectors is not None)


if __name__ == '__main__':
    print(json.dumps(verify(sys.argv[1], sys.argv[2]), sort_keys=True, separators=(',', ':')))
