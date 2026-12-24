"""Recalculate actor-weighted regression, matched ranks and uncertainty without the clips."""

from pathlib import Path
import json
import numpy as np

SEEDS = [11, 37, 83, 127, 211]
TASKS = ("A", "V", "AT", "VT", "ATI", "VTI")
FAMILIES = dict(
    views="hcsn lif tanh attention write mean frame past",
    wider="wide12 wide16 write_tanh frozen frozen_tanh",
    script="hcsn lif tanh wide12 write write_tanh frame position",
)


def read(name):
    return json.loads(Path(name + ".json").read_bytes())


def load(task, family):
    panel = read(family + "_" + task)
    extra = family == "script" and len(task) == 1
    sources = ["media", "followup"] + (["intensity_data"] if extra else [])
    assert panel["refs"] == [read(v)["manifest"] for v in sources]
    assert panel["task"] == task and panel["warm"] > 0
    r = panel["rows"]
    groups = FAMILIES[family].split()
    assert set(row["method"] for row in r) == set(groups)
    by = {}
    d = (
        (36 if task[0] == "A" else 32)
        + 41 * ("I" in task)
        + 27 * ("T" in task and family != "script")
    )
    q = 32 if task[0] == "A" else 36
    target = (d + 1) * 24 + 25 * 24 + 96 + 25 * q
    for k in groups:
        rows = sorted((row for row in r if row["method"] == k), key=lambda p: p["seed"])
        assert [row["seed"] for row in rows] == (
            [11] if k in ("frame", "position", "mean", "past") else SEEDS
        )
        assert len(set(row["count"] for row in rows)) == 1
        n = rows[0]["count"]
        if k in ("hcsn", "write", "frozen"):
            assert n == target
        elif k in ("tanh", "lif", "frozen_tanh", "write_tanh"):
            assert n == target - 96
        elif k in ("wide12", "attention"):
            assert abs(n - target) <= 12
        elif k == "wide16":
            assert n >= target
        elif k == "past":
            assert n == (36 * d + 8) * q
        elif k == "mean":
            assert n == 8 * q
        else:
            assert n == (d + 1) * q * (8 if k == "position" else 1)
        for row in rows:
            assert row["seconds"] > 0
            if family == "script":
                a, b, c = row["validation"]
                assert b >= 0 and c >= 0
                assert row["scale"] == (min(1.0, max(0.0, a / b)) if b else 0.0)
                assert len(row["predictions"]) == 3 + extra
                assert all(len(bytes.fromhex(h)) == 32 for h in row["predictions"])
                s = np.array(row["scores"])
                assert s.shape == (2 + extra, 2, 27, 4)
                if row["scale"] == 1.0:
                    assert np.array_equal(s[:, 0], s[:, 1])
            else:
                assert row["prefix"] <= 1e-5
                if k in ("hcsn", "lif", "tanh", "attention", "wide12", "wide16"):
                    assert len(row["losses"]) == 18 and np.isfinite(row["losses"]).all()
                assert [len(z) for z in row["scores"]] == [8, 27, 27]
                s = np.array(row["scores"][1:])
                if k == "mean":
                    np.testing.assert_allclose(s[:, :, 2], 1 / 6)
                    np.testing.assert_allclose(s[:, :, 0], s[:, :, 3])
            assert np.isfinite(s).all() and s.min() >= 0 and s[..., 2].max() <= 1
        by[k] = rows
    return panel, by


def average(rows, residual=False):
    return np.mean([r["scores"] if residual else r["scores"][1:] for r in rows], 0)


def interval(a, b, ref):
    ix = np.random.default_rng(32879).integers(0, len(a), (20000, len(a)))
    return np.quantile(100 * (b - a)[ix].mean(1) / ref[ix].mean(1), [0.025, 0.975])


def report(data, mu):
    ref = mu[:, :, 0].mean(1)
    for k, v in data.items():
        s = v.mean(1)
        print(
            k,
            "MSE improvement, derivative MSE, rank, mismatched - paired",
            np.round(
                np.column_stack(
                    (100 * (1 - s[:, 0] / ref), s[:, 1], 100 * s[:, 2], s[:, 3] - s[:, 0])
                ),
                4,
            ).tolist(),
        )
    for u, v in [
        ("hcsn", "wide12"),
        ("hcsn", "lif"),
        ("write", "hcsn"),
        ("hcsn", "frame"),
        ("hcsn", "mean"),
    ]:
        if v not in data:
            continue
        print(
            "known",
            u,
            "over",
            v,
            "points",
            np.round(interval(data[u][0, :, 0], data[v][0, :, 0], mu[0, :, 0]), 3),
        )


def verify():
    count = 0
    for task in TASKS:
        _, left = load(task if task not in ("AT", "VT") else task[0], "views")
        mu = average(left["mean"])
        if task not in ("AT", "VT"):
            right = load(task, "wider")[1]
            data = {**left, **right}
            count += sum(map(len, data.values()))
            print(task, "unaltered")
            first = {k: average(v) for k, v in data.items()}
            report(first, mu)
        panel, by = load(task, "script")
        count += sum(map(len, by.values()))
        base = np.array(panel["baseline"][1:])
        np.testing.assert_allclose(mu[1], base[1], atol=1e-12, rtol=0)
        assert panel["storage"] == (8 * mu_dim(task)) * (9 if "T" in task else 1) + 8 * 8 * 27 * (
            "T" in task
        )
        if len(task) == 1:
            np.testing.assert_allclose(base[:2], mu)
            np.testing.assert_allclose(base[2, :, 2], 1 / 3)
            mu = base
        values = {k: average(v, True) for k, v in by.items()}
        print(task, "residual, unscaled improvements")
        for k, v in values.items():
            print(k, np.round(100 * (1 - v[:, 0, :, 0].mean(1) / mu[:, :, 0].mean(1)), 3))
        print(task, "residual, scaled")
        report({k: v[:, 1] for k, v in values.items()} | {"offset": base, "mean": mu}, mu)
    assert count == 404
    print(count, "fits")


def mu_dim(task):
    return 32 if task[0] == "A" else 36


if __name__ == "__main__":
    verify()
