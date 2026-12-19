"""Small independent checks and reaggregation of captured timings."""
from pathlib import Path
import json
from model import BASE, Direct, build, d, np, X, unpack, reference, gates, Y, y, train_bp, compare


def check():
    h = build()
    _, blocks, te = next(d.splits(True))
    rows = np.sort(np.concatenate(blocks))
    for m in ['split', 'mix']:
        ed = Direct(m, h)
        for r in blocks:
            ed.update(r, 1)
        # Source-local moments commute. The edit must equal a central rebuild.
        shards = []
        for s in np.unique(d.source[rows]):
            local = Direct(m, h)
            local.update(rows[d.source[rows] == s], 1)
            shards.append(local.z)
        assert np.array_equal(np.sum(shards, axis=0), ed.z)
        before = ed.z.copy()
        for ids, sign in [(rows, 1), (te, -1), (np.repeat(rows[0], 2), -1)]:
            try:
                ed.update(ids, sign)
            except ValueError:
                assert np.array_equal(before, ed.z)
            else:
                raise AssertionError('bad membership transition accepted')

        g = gates(m)
        for s in np.unique(d.source[rows]):
            release = rows[d.source[rows] == s]
            ed.update(release, -1)
            fresh = Direct(m, h)
            fresh.update(rows[d.source[rows] != s], 1)
            assert np.array_equal(ed.z, fresh.z)
            for b in np.unique(g):
                assert fresh.fit(b) == ed.fit(b)
                r = rows[(d.source[rows] != s) & (g[rows] == b)]
                ids, w = unpack(ed.fit(b))
                full, W = reference(r, m, ed.k, ed.lam)
                assert np.array_equal(full, ids)
                assert np.max(np.abs(w-W)) < 1e-10
            ed.update(release, 1)
            assert np.array_equal(before, ed.z)
    a = train_bp(blocks[0], 13, 48, 8)
    b = compare.bp(compare.bpx(blocks[0]), Y[blocks[0]], 8)
    assert compare.serialize(a, False) == compare.serialize(b, False)
    print('Source removal, duplicate rejection, independent coefficients and BP parity passed.')


def aggregate():
    summary = json.loads((BASE/'results.json').read_text())
    table = np.loadtxt(BASE/'timing.csv', delimiter=',', skiprows=1, dtype=np.int64)
    assert table.shape == (8*20*12*3, 9)
    assert len(set(map(tuple, table[:, :4]))) == len(table)
    for j, m in enumerate(summary['modes']):
        data = summary['results'][m]
        assert abs(data['accuracy'] - np.mean(data['successful_per_seed'])/(11*len(y))) < 1e-12
        for phase, steps in [('all', range(11)), ('initial', [0]), ('add', range(1, 6)),
                             ('remove', range(6, 11)), ('founder', [11])]:
            mask = (table[:, 3] == j) & np.isin(table[:, 2], steps)
            total = np.zeros((3, 5), dtype=np.int64)
            np.add.at(total, table[mask, 0], table[mask, 4:])
            observed = data['timings'][phase]
            assert np.all(total[:, 0] == observed[0])
            assert np.max(np.abs(np.sort(total[:, 1:], axis=0)[1]/1e9-observed[1:])) < 1e-12
    print('Captured timing totals and counts passed.')


if __name__ == '__main__':
    check()
    if (BASE/'results.json').exists():
        aggregate()
