"""Recompute every reported score and optionally replay the full saved SHD weights."""

import argparse
import json
from pathlib import Path
import numpy as np
import torch
import renewal_gain as g


def algebra():
    rng = torch.Generator().manual_seed(34)
    v = torch.randn(400, 8, 7, generator=rng, dtype=torch.double) * 0.27 + 0.3
    y = torch.arange(len(v)) % 20
    Y = g.one_hot(y, 20).double()
    X, V = g.fast(v, 4)
    assert (
        torch.equal(X, g.a.path(v).flatten(1)) or (X - g.a.path(v).flatten(1)).abs().max() < 1e-14
    )
    assert V.min() >= 0 and V.max() <= (6 * g.a.c) ** 2 / 16
    S, m, sd = g.center(X, Y)
    Z = (X - m) / sd
    means = Y.T @ Z / Y.sum(0)[:, None]
    diff = Z - Y @ means
    C = (V / sd.square()).diag()
    a, b = g.lda(S, Y.mean(0), C)
    G = diff.T @ diff / len(Z) + C + torch.eye(len(sd), dtype=torch.double) * 0.0005
    assert (a - torch.linalg.solve(G, means.T)).abs().max() < 1e-10
    assert (b - (Y.mean(0).log() - 0.5 * (means * a.T).sum(1))).abs().max() < 1e-10


def check(doc, old):
    i, split = doc["index"], doc["split"]
    search = doc["search"]
    who, count = search["who"], search["count"]
    assert len(set(who)) == 2 and who == sorted(who) and sum(count) < doc["train"]
    trials = np.asarray(search["hit"])
    assert trials.shape == (len(g.FIRST) * len(g.LAST), 2, 2)
    assert np.all((trials >= 0) & (trials <= count))
    score = (trials / count).mean((1, 2))
    pick = search["choice"]
    assert np.isclose(score[pick], score.max(), atol=1e-14, rtol=0) and search["cpu"] > 0
    chosen = g.FIRST[pick // len(g.LAST)], g.LAST[pick % len(g.LAST)]
    for k, (tag, item) in enumerate(zip(g.TAGS, doc["rows"], strict=True)):
        assert item["tag"] == tag and item["model"] == f"{split}_{i}_{tag}"
        assert len(bytes.fromhex(item["digest"])) == len(bytes.fromhex(item["drive"])) == 32
        assert np.all(np.array([item["project"], *item["clock"]]) > 0)
        if k < 4:
            prev = next(
                r
                for r in old
                if r["method"] + str(round(r["bias"] * 100)) == tag and r["split"] == split
            )
            assert prev["drive"] == item["drive"] and prev["fit"] == item["prior"]
            assert prev["counts"] == doc["count"] and prev["train"] == doc["train"]
            for case in item["test"]:
                n = case["n"]
                ref = prev["cases"][0 if n == 0 else list(g.a.POPS).index(n)][
                    "events" if n else "continuous"
                ]
                assert [row[0] for row in case["hit"]] == [
                    r[0] for r in ref["hit"][: len(case["hit"])]
                ]
                if n == 4:
                    assert [row[-1] for row in case["hit"]] == [r[6] for r in ref["hit"]]
        else:
            assert item["prior"] == 0 and item["config"] == list(
                map(list, [g.FIXED, g.RMS, chosen][k - 4])
            )
        for (n, reps), row in zip(g.DRAWS.items(), item["test"], strict=True):
            assert row["n"] == n and len(bytes.fromhex(row["pred"])) == 32
            hit, p = np.asarray(row["hit"]), np.asarray(row["person"])
            assert hit.shape == (reps, len(g.HEADS)) and p.shape == (len(g.HEADS), 12)
            assert np.array_equal(p.sum(1), hit.sum(0)) and np.all(
                (hit >= 0) & (hit <= doc["test"])
            )
            assert np.all((p >= 0) & (p <= reps * np.array(doc["count"])))


@torch.no_grad()
def replay(doc, root, folder):
    x, _, e, z, h = g.r.data(root, doc["split"], doc["index"])
    for item in doc["rows"]:
        net, w = g.restore(folder / (item["model"] + ".npz"), item)
        assert g.a.fingerprint(net.last_input(x).double()) == item["drive"]
        assert g.test(w, net.last_input(e).double(), z, h, item["seed"]) == item["test"]
        print(item["model"], "replayed", flush=True)


def summarize(docs):
    for split in ["official", "fold"]:
        d = [doc for doc in docs if doc["split"] == split]
        assert len(d) == 5 and sorted(x["index"] for x in d) == list(range(5))
        print(split, np.median([x["search"]["cpu"] for x in d]))
        for j, tag in enumerate(g.TAGS):
            rows = [doc["rows"][j] for doc in d]
            acc = np.array(
                [
                    [np.mean(s["hit"], 0) / doc["test"] * 100 for s in doc["rows"][j]["test"]]
                    for doc in d
                ]
            )
            secs = np.array([r["project"] + r["prior"] + r["clock"][0] for r in rows])
            if tag == "choice":
                secs += np.array([q["search"]["cpu"] for q in d])
            total = secs + np.array([sum(r["clock"][1:3]) for r in rows])
            print(
                tag,
                acc[:, 1].mean(0).round(3),
                acc.mean(0)[:, 5].round(3),
                np.round([np.median(secs), np.median(total)], 4),
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replay", nargs=2, type=Path, metavar=("ROOT", "FOLDER"))
    p.add_argument("--indices", type=int, nargs="+", default=list(range(5)))
    args = p.parse_args()
    torch.set_num_threads(1)
    algebra()
    docs = []
    for i in range(5):
        for v in json.loads(Path(f"renewal_gain_{i}.json").read_text()):
            check(v, g.r.load_rows(Path("."), i))
            if args.replay and i in args.indices:
                replay(v, *args.replay)
            docs.append(v)
    summarize(docs)
