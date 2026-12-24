"""Compare the same graph optimized by labels-only writes and by backpropagation."""

import argparse
import base64
from hashlib import sha256

import numpy as np

from check_roll_spatial import SEEDS, read, correct

ARMS = ("roll", "tanh", "ssm")
GATES = (87, 90, 93)


def measurements(history, n):
    counts, time = map(np.asarray, zip(*history))
    assert min(counts) >= 0 and max(counts) <= n
    assert min(time) > 0 and np.isfinite(time).all() and (np.diff(time) > 0).all()
    return [next((s for v, s in history if 100 * v >= g * n), np.nan) for g in GATES]


def packet(arm, row, real=False):
    from roll_paired import restore, payload

    data = base64.b64decode(row["packet"], validate=True)
    assert len(data) == 4500 and sha256(data).hexdigest() == row["sha"]
    model = restore(data, arm)
    assert not model.normalized and payload(model) == data
    if real:
        from roll_har import output, load, info

        test, labels = load()[2]
        assert info(output(model, test), labels)["guesses"] == row["guesses"]
    return model


def collect(indices, real):
    grouped = {}
    for k in indices:
        run = read(f"roll_paired_{k}")
        baseline = read(f"roll_size_{k}")["runs"]
        meta = read("roll_subjects") if k == 10 else read(f"roll_cross_{k}")["meta"]
        g = np.asarray(meta["person"])
        truth = np.array(list(meta["truth"]))
        assert run["fold"] == k and run["sizes"] == meta.get("sizes", [6362, 990, 2947])
        assert len(truth) == len(g) == run["sizes"][2]
        n = run["sizes"][1]
        seeds = SEEDS if k == 10 else (SEEDS[k % 5],)
        assert len(run["rows"]) == 6 * len(seeds)
        for j, seed in enumerate(seeds):
            group = run["rows"][j * 6 : (j + 1) * 6]
            assert {row["key"] for row in group} == {
                m + "_" + a for a in ARMS for m in ("bp", "write")
            }
            for r, row in enumerate(group):
                assert row["seed"] == seed and len(bytes.fromhex(row["sha"])) == 32
                name = row["key"]
                method, arm = name.split("_")
                assert (method == "write") == bool((r + j + k) % 2)
                assert arm == group[r ^ 1]["key"].split("_")[1]
                assert ("packet" in row) == (k == 10 and j == 0)
                if "packet" in row:
                    packet(arm, row, real)
                hist = row["history"]
                if method == "write":
                    old = baseline[arm]["square"]
                    assert row["choice"] == old["indices"][0]
                    assert (
                        len(hist) == 1
                        and hist[0][0] == old["validation"]
                        and row["guesses"] == old["guesses"]
                    )
                else:
                    assert len(hist) == 10 and row["choice"] == 1 + int(
                        np.argmax([c for c, s in hist])
                    )
                assert row["query"] > 0
                acc = correct(row, truth)
                people = [acc[g == s].mean() for s in np.unique(g)]
                times = measurements(hist, n) + [hist[-1][1], row["query"]]
                grouped.setdefault(name, []).append([acc.sum(), len(g), *times, *people])
        if k == 10:
            for arm in ARMS:
                assert len({q["sha"] for q in run["rows"] if q["key"] == "write_" + arm}) == 1
    return {k: np.array(x) for k, x in grouped.items()}


def summarize(data):
    for arm in ARMS:
        bp = data["bp_" + arm]
        write = data["write_" + arm]
        for m, x in zip(("bp", "write"), (bp, write)):
            print(
                arm,
                m,
                "windows/subjects",
                np.round(100 * np.array([x[:, 0].sum() / x[:, 1].sum(), x[:, 7:].mean()]), 4),
                "reached",
                np.isfinite(x[:, 2:5]).sum(0),
                "median cpu (fit,query)",
                np.round(np.median(x[:, 5:7], 0), 5),
            )
        d = write[:, 7:] - bp[:, 7:]
        print(
            "write wins, ties, losses",
            int((d > 0).sum()),
            int((d == 0).sum()),
            int((d < 0).sum()),
            "paired subject deltas per run",
            np.round(100 * d.mean(1), 4),
        )
        for i, gate in enumerate(GATES, 2):
            mask = np.isfinite(bp[:, i]) & np.isfinite(write[:, i])
            if mask.any():
                a, b = bp[mask, i], write[mask, i]
                print(
                    arm,
                    gate,
                    "pairs",
                    np.where(mask)[0],
                    "median bp/write/ratio",
                    np.round([np.median(a), np.median(b), np.median(a / b)], 4),
                )
            else:
                print(arm, gate, "no matched runs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", action="store_true")
    args = parser.parse_args()
    print("Official seeds")
    summarize(collect([10], args.data))
    print("Rotation")
    summarize(collect(range(10), False))
