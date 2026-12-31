"""HIA v9 replay of the selected MGSM controller. Input is a sealed private trace only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, SOURCE

FIT = '08083dc9a64aab6ea415ca3578b6ea550179dac52825fbde7f1cc345a1779f41'
SPEC = '590ca0a8817c94eed42880b133567641e7c108956867e25ed2f5aa05f89037ad'
I = list(range(16))
CAP = (1 << 31) - 1


def need(x, message):
    if not x:
        raise ValueError(message)


def _load(file, expected):
    b = (HERE / file).read_bytes()
    need(sha256(b).hexdigest() == expected, 'source pin')
    return json.loads(b)


def _fit():
    return _load('gsm_fit.json', FIT)


def payload(which='stream'):
    """8x16 nibbles. Rows 0..3 stay fixed. Order is event or arity, then old state."""
    need(which in ('init', 'stream', 'joint', 'pool'), 'unknown payload')
    return _fit()[which]


def _check(bank):
    need(type(bank) is list and len(bank) == 8 and all(
        type(r) is list and len(r) == 16 and all(type(k) is int and 0 <= k < 16 for k in r)
        for r in bank), 'bank domain')


def writes():
    """Forward journal of (row, column, expected-old, new) including repeat writes."""
    f = _fit()
    out = []
    w = [r[:] for r in f['init']]
    for e in f['changes']:
        r, s, i, k = (e[t] for t in ('row', 'col', 'from', 'to'))
        need(r >= 4 and w[r][s] == i and k != i, 'stale journal')
        w[r][s] = k
        out.append((r, s, i, k))
    need(w == f['stream'], 'final journal')
    return out


def _eval(postfix, operands):
    values = {c: xy for c, xy in zip('abcde', operands)}
    values.update({'1': [1, 1], 'w': [7, 1], 'y': [12, 1], 'm': [60, 1]})
    stack = []
    for t in postfix:
        if t in values:
            stack.append(values[t])
            continue
        c, d = stack.pop()
        a, b = stack.pop()
        if t in '+-':
            if max(a * d, b * c) > CAP:
                return None
            n, k = a * d + (1 if t == '+' else -1) * b * c, b * d
        elif t == '*':
            n, k = a * c, b * d
        elif t == '/':
            n, k = a * d, b * c
        else:
            raise ValueError('opcode')
        if not (0 <= n <= CAP and 1 <= k <= CAP):
            return None
        stack.append([n, k])
    [(n, k)] = stack
    return n // k if n and n % k == 0 else None


def verify(proposal_path, expected, weights=None, parent=None):
    """Optional weights and parent are full physical readbacks. No corpus or labels."""
    raw = Path(proposal_path).read_bytes()
    need(sha256(raw).hexdigest() == expected, 'blind commitment')
    t = json.loads(raw)
    need(t['fit'] == FIT and t['methods'] == ['simple', 'fixed', 'pool', 'joint', 'stream', 'direct'],
         'binding')
    spec, f = _load('gsm_weights.json', SPEC), _fit()
    child = f['stream'] if weights is None else weights
    base = f['init'] if parent is None else parent
    _check(base)
    _check(child)
    need(base == f['init'] == spec['init'] and child == f['stream'], 'readback')
    need(base[:4] == child[:4], 'timing touched')
    log_out = dict(stream_readback=weights is not None, init_readback=parent is not None,
                   writes=len(writes()))
    compose, log = compile_ops()
    for e in range(4):
        need(compose(I, child[e]) == [4 * (s % 4) + e for s in I], 'transition')
    for l in ('en', 'zh'):
        need(len(t[l]) == 250, 'panel count')
        seen = spans = changed = skipped = 0
        for item in t[l]:
            obs, out = item['obs'], item['out']
            if obs is None:
                need(out == [None] * 6, 'reject')
                skipped += 1
                continue
            ops, events = obs['ops'], obs['events']
            need(len(events) <= 128 and all(type(e) is int and 0 <= e < 4 for e in events),
                 'event')
            need(2 <= len(ops) <= 5 and all(len(p) == 2 and all(type(v) is int for v in p)
                 and 0 <= p[0] <= 10**8 and 1 <= p[1] <= 10**8 for p in ops), 'numbers')
            state = I
            for e in events:
                state = compose(state, child[e])
            r, s = 2 + len(ops), state[0]
            k = compose(state, child[r])[0]
            i = compose(state, base[r])[0]
            need((r, s, k) == (obs['row'], obs['col'], obs['k']), 'HIA branch')
            values = [_eval(p, ops) for p in spec['forms'][r - 4]]
            fallback = i if values[i] is not None else next(
                (a for a, v in enumerate(values) if v is not None), -1)
            j = k if values[k] is not None else fallback
            prior_result = None if fallback < 0 else values[fallback]
            result = None if j < 0 else values[j]
            need(j == obs['j'] and out[4] == result == out[5] and out[1] == prior_result, 'value')
            seen += 1
            spans += len(events)
            skipped += int(j < 0)
            changed += int(prior_result != result)
        log_out[l] = dict(parsed=seen, events=spans, changes=changed, skip=skipped)
    need(log['good'] == 4 + sum(log_out[l]['events'] + log_out[l]['parsed'] * 2 for l in ('en','zh')),
         'HIA execution count')
    SOURCE.check()
    return dict(pin=expected, vm=log, **log_out)


if __name__ == '__main__':
    print(json.dumps(verify(sys.argv[1], sys.argv[2]), sort_keys=True, separators=(',', ':')))
