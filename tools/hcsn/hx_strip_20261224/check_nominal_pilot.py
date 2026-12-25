"""Validate calibration identities, query partitions and the unit of analysis."""

import json
from pathlib import Path
import re
import torch
import numpy as np
import nominal_pilot as p
from check_nominal_audio import data


@torch.no_grad()
def oracle():
    torch.manual_seed(726)
    h = torch.arange(2).repeat(203)
    j = p.partitions(h, [0, 1], p.SEEDS[1])
    for k, (a, b) in enumerate(j):
        assert np.array_equal(np.sort(np.r_[a, b]), np.arange(k, len(h), 2))
    net = p.ne.audio.model("tied", 11).eval()
    t, u, x = (torch.randn(32, 8, 70) for _ in range(3))
    ref = p.reference(net, x)
    snapshot = {k: v.clone() for k, v in net.state_dict().items()}
    changes, info = p.editor(net, t, u, ref)
    for tag, frames in (("location", t), ("swap", u), ("reverse", -t)):
        with p.patch(net, changes[tag]):
            a = net(x)
        expected = net(x - frames.mean((0, 1)) * 2 / 3)
        assert abs(a - expected).max() < 2e-5
    try:
        with p.patch(net, changes["scale"]):
            raise IndexError("undo test")
    except IndexError:
        pass
    assert all(torch.equal(v, net.state_dict()[k]) for k, v in snapshot.items())
    result = p.verify_query(net, x, torch.arange(len(x)) % 20, changes, info)
    assert set(result) == set(p.NAMES)
    score = net(t)
    shift, stats = p.equalize(score, ref[1])
    repeat, _ = p.equalize(score.double() + torch.arange(len(score)).double()[:, None], ref[1])
    assert stats["residual"] < 1e-9 and abs(shift.sum()) < 1e-8 and abs(shift - repeat).max() < 1e-8
    out, _ = p.equalize(torch.zeros(8, 20), 1)
    assert out.count_nonzero() == 0


def reports(split):
    return [json.loads(Path(f"nominal_pilot_{split}_{i}.json").read_text()) for i in range(5)]


def resample(a):
    assert a.shape == (5,)
    idx = np.indices((5,) * 5).reshape(5, -1)
    return np.r_[a.mean(), np.quantile(a[idx].mean(0), [0.025, 0.975])]


def validate(split):
    docs = reports(split)
    references = data(split)
    evidence = []
    digests = set()
    for i, (d, ref) in enumerate(zip(docs, references)):
        people = [4, 5] if split == "official" else np.flatnonzero(ref["counts"]).tolist()
        assert d["people"] == people and (d["split"], d["index"]) == (split, i)
        assert set(d["models"]) == set(p.ARMS)
        pairs = None
        for m in d["models"].values():
            assert m["source"] > 0 and m["scale"] > 0
            keys = [(a["seed"], a["person"], a["count"], a["digest"]) for a in m["panels"]]
            if pairs is None:
                pairs = keys
                digests.update(k[3] for k in keys)
            assert pairs == keys
            assert [k[:3] for k in keys] == [
                (s, t, ref["counts"][t] - 128) for s in p.SEEDS for t in people
            ]
            for a in m["panels"]:
                assert a["count"] > 0 and re.fullmatch("[0-9a-f]{64}", a["digest"])
                r = a["results"]
                assert tuple(map(int, r)) == p.SIZES
                assert len({v["none"]["right"] for v in r.values()}) == 1
                for row in r.values():
                    assert tuple(row) == p.NAMES and row["none"]["flips"] == 0
                    assert row["balance"]["residual"] < 1e-9 and row["balance"]["iter"] < 25
                    for name, v in row.items():
                        assert 0 <= v["right"] <= a["count"] and v["query"] > 0
                        assert abs(v["right"] - row["none"]["right"]) <= v["flips"] <= a["count"]
                        assert (v["cost"] > 0) if name != "none" else v["cost"] == 0
                        evidence.append(
                            [v.get("first_error", 0), v.get("last_error", 0), v.get("residual", 0)]
                        )
        if split == "official" and i:
            assert pairs == last
        last = pairs
    assert len(digests) == (6 if split == "official" else 30)
    maxima = np.max(evidence, 0)
    assert max(maxima) < 2e-4
    print(split, len(evidence), maxima)

    for k in p.ARMS:
        models = [d["models"][k] for d in docs]

        def rows(n, m, field):
            return np.array(
                [
                    [
                        a["results"][str(n)][m][field]
                        / (a["count"] * 0.01 if field == "right" else 1.0)
                        for a in d["panels"]
                    ]
                    for d in models
                ]
            ).reshape(5, 3, 2)

        def val(n, m):
            return rows(n, m, "right")

        print(k, np.round([val(32, m).mean() for m in p.NAMES], 4))
        print(
            "source-ms",
            np.median([v["source"] for v in models]) * 1e3,
            "edits-us",
            np.round([np.median(rows(32, m, "cost")) * 1e6 for m in p.NAMES], 3),
            "query-ms",
            np.median(rows(32, "location", "query")) * 1e3,
        )
        for m in ("location", "cascade", "balance"):
            z = val(32, m) - val(32, "none")
            t = z.mean(1).flatten() if split == "fold" else z.mean((0, 1))
            delta = resample(z.mean((1, 2))) if split == "fold" else [z.mean()]
            print(
                m,
                "gain",
                np.round(delta, 4),
                "people",
                np.round(t, 4),
                "partitions",
                np.round(z.mean((0, 2)), 4),
                "sizes",
                np.round([val(n, m).mean() for n in p.SIZES], 4),
            )


if __name__ == "__main__":
    torch.set_num_threads(1)
    oracle()
    for s in ("fold", "official"):
        validate(s)
