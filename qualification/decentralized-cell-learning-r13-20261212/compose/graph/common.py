"""Fold-isolated demands and count-based graph membership operations."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from indirect import reduced, transit, flags, prior, links, F, t, g, q, teachers, N, R, fit, decode, ROOT, dom, dialog
from support import np, hashlib, gzip, json, active, multi, new, gold, groups, account, stats_matrix, rowcheck, edge
cases = ('intact', 'block')
seeds = (17, 29, 53)
thresholds = (25, 55)

def graph_counts(rows):
    return np.stack((prior[rows].sum(0), links[rows].sum(0)))

def frame(m):
    assert m.shape == (2, R, R) and 0 <= m.min() and (m.max() < 2 ** 32)
    return m.astype('<u4').tobytes()

def unframe(b):
    return np.frombuffer(b, '<u4').reshape(2, R, R).astype(np.int64)

def graph(m, demand, mode='path'):
    before, gains = m
    order = (before - before.T) / (before + before.T + 2)
    links = (gains >= 3) & (before > before.T)
    if mode == 'order':
        links = np.zeros_like(links)
    model = (*demand, order, links, dict(earlier=before))
    implied = transit(model)
    if mode == 'path':
        order += implied.astype(float) - implied.T.astype(float)
    else:
        implied = np.zeros_like(implied)
    return (model, [int(np.count_nonzero(before > before.T)), int(links.sum()), int(implied.sum())])

def filename(case, s):
    return HERE / f'demand_{case}_{s}.npz'

def train(case, write=True):
    p = np.zeros((N, R), float)
    qty = np.zeros((N, R), np.uint8)
    for no, (_, _, tr, te) in enumerate(F):
        ix, _ = reduced(tr, case)
        prob, c, *_ = fit(ix, te, 121319 + no)
        assert c.max() < 256
        p[te] = prob
        qty[te] = c
    if not write:
        return (p, qty)
    for s in teachers:
        rows = np.flatnonzero(t == s)
        np.savez_compressed(filename(case, s), rows=rows, p=p[rows], qty=qty[rows])

def load(case):
    p = np.zeros((N, R), float)
    qty = np.zeros((N, R), int)
    for s in teachers:
        rows = np.flatnonzero(t == s)
        with np.load(filename(case, s), allow_pickle=False) as z:
            assert np.array_equal(rows, z['rows'])
            p[rows] = z['p']
            qty[rows] = z['qty']
    return (p, qty)

def graph_variants(ix, s):
    source_order = [a for a in teachers if a != s]
    totals = graph_counts(ix)
    records = [graph_counts(ix[t[ix] == a]) for a in source_order]
    assert np.array_equal(sum(records), totals)
    variants = {}
    for mask in range(8):
        keep = [j for j in range(3) if mask >> j & 1]
        lost = [j for j in range(3) if not mask >> j & 1]
        c = totals - sum((records[j] for j in lost), np.zeros_like(totals))
        included = np.isin(t[ix], [source_order[j] for j in keep])
        assert np.array_equal(c, graph_counts(ix[included]))
        variants['sources' + str(mask)] = (c, 'path')
    variants['order'] = (totals, 'order')
    variants['direct'] = (totals, 'direct')

    def ranked(seed):
        return sorted(set(g[ix]), key=lambda a: hashlib.sha256(f'{seed}/{a}'.encode()).digest())
    for seed in seeds:
        k = ranked(seed)
        for denom in (8, 4, 2):
            part = k[:(len(k) + denom - 1) // denom]
            variants[f'cover{denom}_{seed}'] = (graph_counts(ix[np.isin(g[ix], part)]), 'path')
    # Exact wire merge is associative. Local thresholding discards evidence before pooling.
    k = ranked(seeds[0])
    messages = {}
    for n in (1, 4, 16):
        blocks = [ix[np.isin(g[ix], k[slot::n])] for slot in range(n)]
        assert sorted(np.concatenate(blocks)) == list(ix)
        frames = [frame(graph_counts(z)) for z in blocks]
        combined = sum(map(unframe, frames))
        assert np.array_equal(combined, totals)
        suppressed = np.stack([unframe(z) for z in frames])
        suppressed[:, 1] *= suppressed[:, 1] >= 3
        local = suppressed.sum(0)
        messages[n] = [sum(map(len, frames)), int(totals[1].sum() - local[1].sum())]
        if n == 1:
            assert np.array_equal(combined[1] >= 3, local[1] >= 3)
        else:
            variants[f'local{n}'] = (local, 'path')
    return (variants, messages)
if __name__ == '__main__':
    for case in cases:
        train(case)
        print(case, flush=True)
