"""HIA v9 replay of the selected question-aware arithmetic controller. Input is a sealed private trace only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import compile_ops, SOURCE

FIT = '67ee8f38778c50c14bacb8d33e6b01a2ac683f68ed8cbb84c82351a2237fa894'
SPEC = '78a5fd0f5f5ea21cde87ca83e7eff75f8a70284650abd579c6f0f065ea899e9c'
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
    return _load('sv_fit.json', FIT)


def payload(which='stream'):
    """8x16 nibbles. Rows 0..3 stay fixed. Order is event or arity, then old state."""
    need(which in ('init', 'stream', 'joint', 'strict'), 'unknown payload')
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
        if t in '+~:':
            if max(a * d, b * c) > CAP:
                return None
            left, right = a * d, b * c
            if t == ':':
                n, k = max(left, right), min(left, right)
            else:
                n, k = (left + right if t == '+' else abs(left - right)), b * d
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
    return n // k if n % k == 0 else None


def verify(proposal_path, expected, weights=None, parent=None):
    """Optional weights and parent are full physical readbacks. No corpus or labels."""
    raw = Path(proposal_path).read_bytes()
    need(sha256(raw).hexdigest() == expected, 'blind commitment')
    t = json.loads(raw)
    need(t['fit'] == FIT and t['methods'] == [
        'fixed', 'oldStream', 'base', 'joint', 'stream', 'direct', 'body', 'literal', 'strict', 'digits'],
         'binding')
    spec, f = _load('sv_form.json', SPEC), _fit()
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
    need(len(t['items']) == 1000, 'panel count')
    seen = spans = changed = skipped = 0
    for item in t['items']:
        obs, out = item['obs'], item['out']
        if obs is None:
            need(all(out[idx] is None for idx in (2, 3, 4, 5, 7, 8)), 'reject')
            skipped += 1
            continue
        ops, events = obs['ops'], obs['events']
        need(len(events) == 2 and all(type(e) is int and 0 <= e < 4 for e in events),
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
        if len(ops) == 2 and all(v[1] == 1 for v in ops):
            values[4:] = [None] * 12
        fallback = i if values[i] is not None else next(
            (a for a, v in enumerate(values) if v is not None), -1)
        j = k if values[k] is not None else fallback
        prior_result = None if fallback < 0 else values[fallback]
        result = None if j < 0 else values[j]
        need(j == obs['j'] and out[4] == result == out[5] and out[2] == prior_result, 'value')
        seen += 1
        spans += len(events)
        skipped += int(j < 0)
        changed += int(prior_result != result)
    log_out['sv'] = dict(parsed=seen, events=spans, changes=changed, skip=skipped)
    need(log['good'] == 4 + spans + seen * 2,
         'HIA execution count')
    SOURCE.check()
    return dict(pin=expected, vm=log, **log_out)


if __name__ == '__main__':
    print(json.dumps(verify(sys.argv[1], sys.argv[2]), sort_keys=True, separators=(',', ':')))
