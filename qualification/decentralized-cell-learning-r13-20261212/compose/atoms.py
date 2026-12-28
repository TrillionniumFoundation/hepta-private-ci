"""Symbols and simulated effects. No raw user text, external actions or recorded macro lexicon."""
from pathlib import Path
import os, sys, collections, itertools, hashlib, gzip, json
for v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[v] = '1'
import numpy as np
ROOT = Path(__file__).resolve().parent
sys.path.insert(1, str(ROOT.parent / 'organic'))
from data import binary, lag, gold, ep, t, g, q, d, obs, N, F, T, inverse, teachers, k, active, multi, expanded
K = k.astype(int)
symbols = ['STOP', *T]
R = len(symbols)
B = np.array([e[5] for e in ep])
nrows = np.array([e[6] for e in ep])
dialog = np.repeat(np.arange(len(B)), nrows)
dom = np.where(d == 'retail', 'O', 'R')

def ordered(items):
    return list(dict.fromkeys(items))

def induced(mem, r):
    _, now, seen, _, bit = obs[r]

    def get(key):
        return ordered(now.get(key, []) + seen.get(key, []) + mem.get(key, []))
    user = get('U')
    items = get(dom[r])
    if dom[r] == 'O':
        return [[], get('N'), get('E'), user, items, [], get('P'), [], [(v, bit) for v in items], [], [0], []]
    pairs = mem.get('pairs') or [(a, b) for a in get('H') for b in get('D')]
    return [[], [], [], user, [], items, [], pairs, [], items, [], [0]]

def canonical(a):
    return tuple(a) if isinstance(a, list) else a

def execute(mem, r, op, arg):
    # The only response lookup. No unselected query is looked up here.
    code = symbols[op]
    if code not in 'NEUOR':
        return
    answer = obs[r][3].get(str(arg))
    if answer is None:
        return

    def add(key, v):
        mem[key] = ordered(v + mem.get(key, []))
    if code in 'NE':
        add('U', [answer])
    elif code == 'U':
        add(dom[r], answer)
    elif code in 'OR':
        add('U', [answer[0]])
        if code == 'O':
            add('P', answer[1])
        else:
            add('pairs', [tuple(v) for v in answer[1]])

def normalized(y):
    result = []
    for a, s in itertools.groupby((x[0] for x in y)):
        code = list(s)
        if a in ('get_order_details', 'get_reservation_details') and len(code) > 1:
            result.append('*' + a)
        else:
            result.extend(code)
    return tuple(result)
patterns = list(map(normalized, gold))

def novel(tr, te):
    classes = set((patterns[x] for x in tr))
    return np.asarray([patterns[x] not in classes for x in te])

def feature(r, prefix, avail):
    # No observed teacher field. Only progress through the current symbolic output.
    seen = [0] * R
    for a, _ in prefix:
        seen[a] += 1
    last = prefix[-1][0] if prefix else 0
    prev = prefix[-2][0] if len(prefix) > 1 else 0
    n = [len(u) for u in avail]
    rem = [max(v - w, 0) for v, w in zip(n, seen)]
    return [len(prefix), last, prev, n[last], seen[last], rem[last], int(prev == last), *n, *rem, *seen]

def build():
    X = []
    ids = []
    y = []
    used = missing = unknown = 0
    for e in ep:
        mem = {}
        for r in range(e[5], e[5] + e[6]):
            prefix = []
            for tool, raw in gold[r]:
                if tool not in inverse:
                    unknown += 1
                    break
                j = symbols.index(inverse[tool])
                avail = induced(mem, r)
                arg = canonical(raw)
                if arg not in avail[j]:
                    missing += 1
                    break
                X.append(feature(r, prefix, avail))
                ids.append(r)
                y.append(j)
                prefix.append((j, arg))
                execute(mem, r, j, arg)
                used += 1
            else:
                X.append(feature(r, prefix, induced(mem, r)))
                ids.append(r)
                y.append(0)
    return (np.asarray(X, 'f'), np.asarray(ids, int), np.asarray(y, int), dict(used=used, unreachable=missing, unrepresented=unknown))
