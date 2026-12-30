"""Public tau2 offline symbolic projection. Deliberately no external action interface."""
import gzip, json, hashlib, collections, itertools, os
from pathlib import Path
for v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[v] = '1'
import numpy as np
D = Path(__file__).resolve().parent
P = json.loads((D / 'projection.json').read_text())
for file, h in P['files'].items():
    if file != 'features.npz':
        assert hashlib.sha256((D / file).read_bytes()).hexdigest() == h

def load(k):
    return json.loads(gzip.decompress((D / (k + '.json.gz')).read_bytes()))
obs, gold, ep = map(load, ('obs', 'gold', 'split'))
N = len(gold)
d, t, g, q, i, k, j = np.array([(d, t, g, q, i, k, j) for d, t, g, q, i, b, n, k in ep for j in range(n)]).T
teachers = sorted(set(t))

def load_features():
    arrays = {'now': np.zeros((N, 512), 'i1'), 'past': np.zeros((N, 512), 'i1'), 'flags': np.zeros((N, 61), 'u1')}
    for h in range(5):
        with np.load(D / f'acct{h}.npz', allow_pickle=False) as shard:
            ids = shard['rows']
            assert np.array_equal(ids, np.flatnonzero(k == str(h)))
            for label in ('now', 'past'):
                arrays[label][ids] = shard[label]
            arrays['flags'][ids] = np.unpackbits(shard['flags'], axis=1)[:, :61]
    expected = json.loads((D / 'features.json').read_text())
    for label, arr in arrays.items():
        assert hashlib.sha256(arr.tobytes()).hexdigest() == expected[label]
    return arrays
f = load_features()
binary = f['flags'].astype('f')
Xraw = np.column_stack([f['now'], f['past'], f['flags']])
raw = np.array([o[0] for o in obs])
vec = np.array([hashlib.sha256(x.tobytes()).hexdigest() for x in Xraw])

def folds():
    for src in teachers:
        for fold in '01234':
            test = (t == src) & (k == fold)
            train = (t != src) & (k != fold)
            train &= ~np.isin(raw, raw[test]) & ~np.isin(vec, vec[test])
            for z in (t, g, q, i, raw, vec):
                assert not set(z[train]) & set(z[test])
            yield (src, int(fold), np.flatnonzero(train), np.flatnonzero(test))
F = list(folds())
assert sorted(np.concatenate([a[-1] for a in F])) == list(range(N))
T = {'N': 'find_user_id_by_name_zip', 'E': 'find_user_id_by_email', 'U': 'get_user_details', 'O': 'get_order_details', 'R': 'get_reservation_details', 'P': 'get_product_details', 'H': 'get_flight_status', 'C': 'cancel_pending_order', 'D': 'cancel_reservation', 'L': 'list_all_product_types', 'B': 'list_all_airports'}
inverse = {v: k for k, v in T.items()}
# Fixed grammar of parameterized queries and continuations. Uppercase reads one, lowercase the available list.
grammar = ['', 'I', 'U', 'A', 'a', 'C', 'c', 'H', 'h', 'P', 'p', 'L', 'IU', 'IA', 'IAP', 'AU', 'AP', 'aP', 'Ap', 'ap']
for pre in ('U', 'IU'):
    for sel in ('A', 'a'):
        for end in ('', 'P', 'p', 'H', 'h'):
            grammar.append(pre + sel + end)
grammar += ['?']

def encode(y):
    symbol = ''.join((inverse.get(a, '?') for a, v in y)).translate(str.maketrans('NEORD B', 'IIAAC L'))
    s = ''.join((a if len(list(seq)) == 1 else a.lower() for a, seq in itertools.groupby(symbol)))
    return grammar.index(s) if s in grammar else len(grammar) - 1
Y = np.array([encode(y) for y in gold])

def ordered(items):
    return list(dict.fromkeys(items))

def interp(plan, o, dom, state):
    # Only fetch the simulated return for the next selected query, never a speculative alternative.
    _, now, seen, table, bit = o
    out = []

    def available(sym):
        return ordered(now.get(sym, []) + seen.get(sym, []) + state.get(sym, []))

    def add(sym, vs):
        state[sym] = ordered(vs + state.get(sym, []))
    for z in plan:
        key = z.upper()
        if key == 'I':
            key = next((a for x in (now, seen) for a in 'EN' if x.get(a)), 'N')
        if key in 'AC':
            key = dom
        tool = key
        if key == 'L' and dom == 'R':
            tool = 'B'
        if z in 'Cc':
            tool = 'C' if dom == 'O' else 'D'
        vs = available(key)
        if key == 'L':
            vs = [0]
        if key == 'H':
            vs = state.get('pairs') or [(a, b) for a in vs for b in available('D')]
        if not vs:
            break
        for v in vs[:16 if z.islower() else 1]:
            arg = [v, bit] if tool == 'C' else list(v) if tool == 'H' else v
            out.append([T[tool], arg])
            r = table.get(str(v)) if tool in 'NEUOR' else None
            if r is None:
                continue
            if tool in 'NE':
                add('U', [r])
            if tool == 'U':
                add(dom, r)
            if tool in 'OR':
                add('U', [r[0]])
                if tool == 'O':
                    add('P', r[1])
                else:
                    add('pairs', [tuple(b) for b in r[1]])
    return out

def generate(scores, mem=True, alpha=1.0, mask=None):
    if mask is None:
        mask = np.ones(N, bool)
    Z = scores.copy()
    Z[:, 0] *= alpha
    Z[:, -1] = -np.inf
    out = [None] * N
    for domain, _, _, _, _, b, n, _ in ep:
        if not mask[b]:
            continue
        st = {}
        dom = 'O' if domain == 'retail' else 'R'
        for r in range(b, b + n):
            if not mem:
                st = {}
            _, now, seen, _, _ = obs[r]
            have = set(seen) | set(now) | set(st)
            # Eligibility check uses only currently observed fields and previous self-generated action returns.
            while True:
                col = int(Z[r].argmax())
                p = grammar[col]
                sym = p[:1].upper()
                if sym in ('', 'L') or (sym == 'I' and have & {'E', 'N'}) or (sym in ('A', 'C') and dom in have) or (sym in ('P', 'U') and sym in have) or (sym == 'H' and ('pairs' in have or {'H', 'D'} <= have)):
                    break
                Z[r, col] = -np.inf
            out[r] = interp(p, obs[r], dom, st)
    return out

def diagnostics(out):
    return np.array([[int(y == p), bool(p), len(p or []), int(p is not None and [a for a, _ in y] == [a for a, _ in p])] for y, p in zip(gold, out)], dtype='i2')
active = np.array([bool(y) for y in gold])
multi = np.array([len(y) > 1 for y in gold])
lag = binary.copy()
for *_, b, n, _ in ep:
    lag[b] = 0
    if n > 1:
        lag[b + 1:b + n] = binary[b:b + n - 1]
expanded = np.column_stack((binary, lag[:, 9:], np.maximum.reduce(binary[:, [9, 11, 13]], axis=1), np.maximum.reduce(binary[:, [15, 17]], axis=1), np.maximum.reduce(lag[:, [9, 11, 13]], axis=1), np.maximum.reduce(lag[:, [15, 17]], axis=1)))
