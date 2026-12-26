"""Paired acoustic retention and output drift at each fixed stream order."""

from pathlib import Path
import sys, json
import numpy as np
from soft_record import decode
from relation_results import read, check


def aggregate(d):
    check(d["sources"])
    earlier = read("stream_gate.json")
    a = np.stack([decode(q["stats"]) for q in d["records"]])
    assert a.shape == (27, 3, 3, 90, 9) and np.isfinite(a).all()
    assert (a[..., :8] == np.rint(a[..., :8])).all()
    assert (
        (a[..., :8] >= 0).all()
        and (a[..., 8] >= 0).all()
        and (a[..., 8] <= a[..., 0] + 1e-8).all()
    )
    keys = np.array([r["speaker"] for r in d["records"]])
    shots = np.array([r["shots"] for r in d["records"]])
    speakers = np.asarray(d["people"])
    own = keys[:, None] == speakers[None]
    old = (keys[:, None] == 11) != (speakers[None] == 11)
    extra = ~(own | old)
    assert (own.sum(), old.sum(), extra.sum()) == (27, 36, 18)
    for i, (r, p) in enumerate(zip(d["records"], earlier["records"], strict=True)):
        for k in ("speaker", "shots", "seed", "support"):
            assert r[k] == p[k]
        assert r["rounds"][0]["schedule"] == p["blocks"]["32"]["sequence"]
        assert r["price_error"] < 1e-9 and len(r["rounds"]) == 3
        for j, k in enumerate(speakers):
            v = p["blocks"]["32"]["scores"][str(k)]
            assert (a[i, :, j, :, 0] == v["n"]).all() and (
                a[i, :, j, :, 3] == v["hits"][0]
            ).all()
            assert (a[i, 0, j, :, 1] == v["early"]).all() and (
                a[i, 0, j, :, 5] == v["beg"][0]
            ).all()
    obs = {}
    for label, arm in enumerate(d["labels"]):
        by = []
        for seed in range(3):
            row = a[:, seed, :, label, :]

            def change(pos):
                x = row[pos]
                d = x[:, 2] - x[:, 3]
                return [
                    int((d < 0).sum()),
                    round(100 * float((d / x[:, 0]).min()), 5),
                    int(d.sum()),
                    int(x[:, 6].sum()),
                    int(x[:, 7].sum()),
                    int(x[:, 0].sum()),
                ]

            def target(pos):
                x = row[pos]
                return [
                    round(100 * float(x[:, j].sum() / x[:, 0].sum()), 6) for j in (2, 3)
                ]

            acc = [
                target(own & (keys[:, None] != 11) & (shots[:, None] == shot))
                for shot in (1, 3, 5)
            ]
            prev = change(old)
            more = change(extra)
            active = row[own]
            rate = [
                round(100 * float(active[:, j].sum() / active[:, 1].sum()), 6)
                for j in (4, 5)
            ]
            yes = min(t - u for t, u in acc) >= 5 and prev[0] == more[0] == 0
            by.append([acc, prev, more, rate, yes])
        obs[arm] = by
    return dict(
        layout=[
            "official_active_frozen",
            "original_36",
            "extra_18",
            "first4_active_frozen",
            "pass",
        ],
        retained=["drops", "min_pp", "net", "changed", "changed_early", "n"],
        main=d["labels"][d["main"]],
        peak=max(r["price_error"] for r in d["records"]),
        disabled=sum(x <= 0 for r in d["records"] for x in r["profile_scales"]),
        passing=[k for k, items in obs.items() if all(v[-1] for v in items)],
        arms=obs,
    )


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "stream_refine.json")
    print(json.dumps(aggregate(read(path)), separators=(",", ":"), allow_nan=False))
