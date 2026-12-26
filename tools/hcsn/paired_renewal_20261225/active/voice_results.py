"""Recount all speaker trials with separate views of first four queries and other speakers."""

from pathlib import Path
import sys, json
import numpy as np
from relation_results import read, check
from relation_data import sha
from soft_record import decode


def run(root):
    index = read(root / "voice_index.json")
    fixed = index["fixed"]
    check(fixed["sources"])
    prev = read("stream_refine.json")
    first = read("stream_gate.json")
    assert len(index["files"]) == 27
    rows = []
    for i, p in enumerate(prev["records"]):
        path = root / f"voice_{i:02d}.json"
        assert sha(path) == index["files"][path.name]
        q = read(path)
        assert all(q[k] == p[k] for k in ["speaker", "seed", "shots", "support"])
        assert q["price_error"] < 1.0e-9 and q["anchor"] < 1.0e-10
        for k in range(3):
            assert q["rounds"][k]["schedule"] == p["rounds"][k]["schedule"]
        rows.append(q)
    labels = fixed["labels"]
    people = np.array(fixed["people"])
    a = np.stack([decode(q["stats"]) for q in rows])
    assert a.shape == (27, 5, 3, 225, 9) and np.isfinite(a).all()
    assert (a[..., :8] == np.rint(a[..., :8])).all() and (a[..., :8] >= 0).all()
    assert (a[..., 8] >= 0).all() and (a[..., 8] <= a[..., 0] + 1e-9).all()
    assert (np.abs(a[..., 2] - a[..., 3]) <= a[..., 6]).all()
    assert (np.abs(a[..., 4] - a[..., 5]) <= a[..., 7]).all()
    for i, q in enumerate(rows):
        for j, k in enumerate(people):
            b = first["records"][i]["blocks"]["32"]["scores"][str(k)]
            assert (a[i, :, j, :, 0] == b["n"]).all() and (
                a[i, :, j, :, 3] == b["hits"][0]
            ).all()
    who = np.array([q["speaker"] for q in rows])
    shots = np.array([q["shots"] for q in rows])
    same = who[:, None] == people
    old = (who[:, None] == 11) ^ (people == 11)
    extra = ~(same | old)
    assert [m.sum() for m in (same, old, extra)] == [27, 36, 18]
    records = {}
    for j, k in enumerate(labels):
        info = []
        for tick in range(5):
            s = a[:, tick, :, j, :]

            def acc(m):
                r = s[m]
                return [
                    round(100 * float(r[:, t].sum() / r[:, 0].sum()), 6) for t in (2, 3)
                ]

            def count(m):
                r = s[m]
                d = r[:, 2] - r[:, 3]
                return [
                    int((d < 0).sum()),
                    round(100 * float((d / r[:, 0]).min()), 5),
                    int(d.sum()),
                    int(r[:, 6].sum()),
                    int(r[:, 7].sum()),
                    int(r[:, 0].sum()),
                    round(float(r[:, 8].sum() / r[:, 0].sum()), 7),
                ]

            target = [
                acc(same & (who[:, None] != 11) & (shots[:, None] == n))
                for n in (1, 3, 5)
            ]
            b, c = count(old), count(extra)
            ok = b[0] == c[0] == 0 and all(t - u >= 5 for t, u in target)
            info.append([target, b, c, ok])
        records[k] = info
    correct = [k for k, v in records.items() if all(t[3] for t in v)]
    matching = [k for k in correct if all(t[1][3] + t[2][3] == 0 for t in records[k])]
    main = labels[fixed["main"]]
    scores = a[:, :, :, fixed["main"]]
    pairs = {}
    for p in people:
        for j, q in enumerate(people):
            t = scores[who == p, :, j]
            v = t[..., 2] - t[..., 3]
            pairs[f"{p}_{q}"] = [
                int((v < 0).sum()),
                int(v.sum()),
                int(t[..., 6].sum()),
                int(t[..., 7].sum()),
                int(t[..., 0].sum()),
                float(t[..., 8].sum() / t[..., 0].sum()),
            ]
    times = {
        k: {t: sum(row["clock"][k][t] for row in rows) for t in ("cpu", "wall")}
        for k in rows[0]["clock"]
    }
    return dict(
        layout=["active_frozen", "original36", "extra18", "passed"],
        keep=["drops", "min_pp", "net", "changed", "changed_early", "n", "mean_gate"],
        pair_fields=["drops", "net", "changed", "changed_early", "n", "mean_gate"],
        main=main,
        order=fixed["seeds"],
        main_pairs=pairs,
        error=max(q["price_error"] for q in rows),
        drift=max(q["anchor"] for q in rows),
        clock=times,
        nonpositive=int((np.array([q["calibration"] for q in rows]) <= 0).sum()),
        passing=correct,
        zero_changed=matching,
        arms=records,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
