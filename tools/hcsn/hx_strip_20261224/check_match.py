"""Verify assignment records and rerun actor sensitivity after excluding one ambiguous group."""

from collections import Counter
import numpy as np
from clips import assignments, additional
from check_views import read, load, TASKS


def duplicate():
    panel = read("tracks")
    assert panel["files"] == 2469 and panel["counts"] == [2466, 2467]
    assert panel["revision"] == read("media")["commit"]
    (pair,) = panel["repeats"]
    assert pair["track"] == "audio" and len(set(pair["containers"])) == 2
    assert pair["decoded"][0] == 53917
    assert pair["digest"] == "3672da4e52cec752032d4c57391548e169bf8e9b7cf3592373b895e7208bf65b"
    known, novel = Counter(), Counter()
    bad = set()
    for split, person, word, label in assignments() + additional():
        if (person, word) == (1076, "MTI"):
            continue
        if split == "test":
            known[person] += 1
        if split == "transfer":
            novel[person] += 1
        if f"{person}_{word}_{label}_XX.flv" in pair["names"]:
            assert split == "transfer"
            bad.add(person)
    assert bad == {1013} and known.keys() == novel.keys()
    assert novel[1013] == 6 and sum(novel.values()) == 222
    return np.asarray([p not in bad for p in sorted(novel)])


def verify():
    keep = duplicate()
    assert keep.sum() == 26
    n = 0
    for task in TASKS:
        panel, by = load(task, "script")
        ref = read("match_" + task)
        assert len(ref) == len(panel["rows"])
        for row, base in zip(ref, panel["rows"], strict=True):
            for key in ("method", "seed", "predictions"):
                assert base[key] == row[key]
            data = np.array(row["scores"])
            assert data.shape == (2 + int(len(task) == 1), 27, 8)
            assert (
                np.isfinite(data).all() and data[:, :, :7].min() >= 0 and data[:, :, :7].max() <= 1
            )
            before = np.array(base["scores"])
            np.testing.assert_allclose(data[:, :, 0], before[:, 1, :, 2], atol=1e-12)
            np.testing.assert_allclose(
                data[:, :, 7], before[:, 1, :, 3] - before[:, 1, :, 0], atol=1e-12
            )
            assert np.all(data[:, :, 4] <= data[:, :, 3] + 1e-12)
            assert base["scale"] > 0
            if task != "ATI":
                assert np.all(data[1, ~keep, 5] == 1)
            n += len(row["predictions"])
        mu = np.array(panel["baseline"][2])[:, 0]
        print(task, "old lines / new lines / new without repeated audio / IEO if available")
        for k, rows in by.items():
            a = np.mean([r["scores"] for r in ref if r["method"] == k], 0)
            risk = np.array([r["scores"] for r in rows])[:, 1, 1, :, 0].mean(0)
            info = np.vstack((a[0].mean(0), a[1].mean(0), a[1, keep].mean(0), a[2:].mean(1)))
            print(
                k,
                "top1 centered cosine assigned exact tied repeated gap",
                np.round(info * 100, 2).tolist(),
                "novel MSE gain",
                [
                    round(float(100 * (1 - risk[t].mean() / mu[t].mean())), 3)
                    for t in (slice(None), keep)
                ],
            )
    assert n == 640
    print(n, "frozen prediction arrays checked")


if __name__ == "__main__":
    verify()
