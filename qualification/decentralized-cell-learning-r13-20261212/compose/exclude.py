"""Stress test with an entire class of immediate tool transitions absent from training."""
from train import *

def has_edge(y):
    return any((inverse.get(a) in ('N', 'E') and inverse.get(b) in ('O', 'R') for a, b in itertools.pairwise((tool for tool, _ in y))))
mask = np.array([has_edge(y) for y in gold])
chosen = ['atom', 'typed', 'expand']

def study(no):
    src, h, tr, te = F[no]
    # Remove entire training dialogues with a forbidden edge. Keep every other training dialogue.
    removed = np.unique(dialog[tr[mask[tr]]])
    reduced = tr[~np.isin(dialog[tr], removed)]
    assert not any(mask[reduced]) and len(set(dialog[tr]) - set(dialog[reduced])) == len(removed)
    out = {}
    for key, ix, choices in [('drop', reduced, [0, 1, 2]), ('keep', tr, [1, 2])]:
        for j0 in choices:
            z = run(fit(ix, no + 29543 + 49837 * j0), te, chosen)
            for n in chosen:
                out[key + str(j0) + n] = [z[n][x] for x in te]
    log = dict(fold=no, removed=len(removed), removed_blocks=len(tr) - len(reduced), kept=len(reduced), test=len(te))
    return (log, out)

def shard(a, b):
    for i in range(a, 20, b):
        pair = study(i)
        (ROOT / f'contrast{i}.gz').write_bytes(gzip.compress(json.dumps(pair, separators=(',', ':')).encode(), mtime=0))
        print(i, flush=True)

def merge():
    outs = {}
    records = []
    for no in range(20):
        te = F[no][-1]
        description, a = json.loads(gzip.decompress((ROOT / f'contrast{no}.gz').read_bytes()))
        records.append(description)
        for name, val in a.items():
            arm = outs.setdefault(name, [None] * N)
            for row, rec in zip(te, val, strict=True):
                arm[row] = rec
    for name, arm in outs.items():
        assert all((a is not None for a in arm))
        (ROOT / (name + '.json.gz')).write_bytes(gzip.compress(json.dumps(arm, separators=(',', ':')).encode(), mtime=0))
    (ROOT / 'exclusion.json').write_text(json.dumps(records, indent=1))
if __name__ == '__main__':
    if len(sys.argv) == 3:
        shard(*map(int, sys.argv[1:]))
    else:
        merge()
