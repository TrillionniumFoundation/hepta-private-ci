"""Recreate the development comparisons for the retained choices, excluding fold zero."""
from model import build, Direct, d, np, X, y, gates, unpack


def main():
    lib = build()
    for mode, width, ridge in [('split', 64, 8), ('split', 192, 32), ('same', 192, 16),
                               ('mix', 192, 16), ('r13', 256, 16)]:
        g = gates(mode)
        pred = np.full(len(y), 255, 'u1')
        for fid, blocks, te in d.splits(True):
            if fid % 5 == 0:
                continue
            tr = np.concatenate(blocks)
            ed = Direct(mode, lib)
            ed.k, ed.lam = width, ridge
            ed.update(tr[d.fold[tr] != 0], 1)
            for branch in np.unique(g):
                ids, w = unpack(ed.fit(branch))
                rows = te[g[te] == branch]
                pred[rows] = (d.feat(X[rows], ids) @ w).argmax(1)
        used = d.fold != 0
        assert np.array_equal(used, pred != 255)
        print(mode, width, ridge, int((pred == y).sum()), int(used.sum()),
              f'{(pred[used] == y[used]).mean():.3%}')


if __name__ == '__main__':
    main()
