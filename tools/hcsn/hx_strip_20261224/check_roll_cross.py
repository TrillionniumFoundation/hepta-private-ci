"""Aggregate rotations by participants. Do not treat overlapping training groups as iid."""

import numpy as np

from check_roll_spatial import read, correct, costs, SEEDS, KEY


def summarize():
    parts = np.random.default_rng(824912).permutation(np.arange(1, 31)).reshape(10, 3)
    rows = {}
    names = {"bp_" + k for k in ("roll", "lif", "tanh", "transformer")}
    names.update(
        "write_" + k for k in ("roll", "linearized", "noqueue", "call", "put", "ssm", "tanh", "lif")
    )
    stats = np.zeros((10, 3), dtype=int)
    for k in range(10):
        doc = read(f"roll_cross_{k}")
        meta = doc["meta"]
        assert doc["fold"] == k and doc["seed"] == SEEDS[k % 5] and meta["source"] == KEY
        assert (
            meta["test"] == parts[k].tolist() and meta["validation"] == parts[(k + 1) % 10].tolist()
        )
        g = np.asarray(meta["person"])
        y = np.array(list(meta["truth"]))
        assert set(g) == set(meta["test"]) and len(y) == len(g) == meta["sizes"][2]
        stats[k] = meta["sizes"]
        assert set(doc["rows"]) == names
        for name, r in doc["rows"].items():
            z = correct(r, y)
            start = r["history"]
            assert len(start) == (1 if name.startswith("write") else 10)
            assert int(np.argmax([t[0] for t in start])) + 1 == r["chosen"]
            assert r["query"] > 0
            group = [float(z[g == i].mean()) for i in meta["test"]]
            times = costs(start, meta["sizes"][1])
            rows.setdefault(name, []).append(
                [*group, r["right"], len(y), *times, start[-1][1], r["query"]]
            )
    assert (stats.sum(1) == 10299).all()
    assert sum(stats[:, 2]) == 10299 and np.array_equal(stats[:, 1], np.roll(stats[:, 2], -1))
    matrix = {key: np.array(v) for key, v in rows.items()}
    ref = matrix["write_roll"]
    print(
        "arm win/subj gate-count fit-CPU test-CPU person-wins/ties fold-wins/ties delta-range vs write_roll"
    )
    for key, a in sorted(matrix.items()):
        by_group = a[:, :3]
        d = by_group - ref[:, :3]
        fd = d.mean(1)
        print(
            key,
            round(100 * a[:, 3].sum() / 10299, 4),
            round(100 * by_group.mean(), 4),
            np.isfinite(a[:, 5:7]).sum(0),
            np.round(np.median(a[:, 7:], 0), 4),
            int((d > 0).sum()),
            int((d == 0).sum()),
            int((fd > 0).sum()),
            int((fd == 0).sum()),
            np.round([100 * fd.min(), 100 * fd.max()], 4),
        )
    a = matrix["bp_roll"]
    for t, i in ((87, 5), (90, 6)):
        mask = np.isfinite(a[:, i]) & np.isfinite(ref[:, i])
        if mask.any():
            print(
                "gate",
                t,
                "both",
                np.where(mask)[0],
                "BP write paired ratio",
                np.median(a[mask, i]),
                np.median(ref[mask, i]),
                np.median(a[mask, i] / ref[mask, i]),
            )
    print("fold test group, direct %, BP %, direct gate CPU, BP gate CPU")
    for k in range(10):
        print(
            k,
            parts[k],
            *np.round([100 * ref[k, :3].mean(), 100 * a[k, :3].mean()], 3),
            np.round(ref[k, 5:7], 3),
            np.round(a[k, 5:7], 3),
        )
    return matrix


if __name__ == "__main__":
    summarize()
