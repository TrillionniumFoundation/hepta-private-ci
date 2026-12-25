"""Offline reconstruction of predictions, subject-cluster uncertainty and paid timings."""

from pathlib import Path
import hashlib
import json
import sys
from statistics import median
import numpy as np
import torch
from sensors import data
from panel import ARMS, restore, predictions
from summarize import intervals


@torch.inference_mode()
def check(archive):
    torch.set_num_threads(1)
    _, valid, (x, y), people = data("cpu", Path(archive).read_bytes())
    w = Path("weights.json")
    n = restore(w)
    pred = predictions(n, "hx", x).numpy()
    assert sum((predictions(n, "hx", valid[0]) == valid[1]).tolist()) == 902
    raw = json.loads(Path("panel.json").read_text())
    rows = raw["records"]
    screen = json.loads(Path("screen.json").read_text())
    assert len(rows) == 3 * len(ARMS)
    stats, actors = {}, {}
    for name in ARMS:
        part = [r for r in rows if r["arm"] == name]
        assert [r["seed"] for r in part] == [113, 227, 349]
        fractions = []
        for r in part:
            actual = np.array(list(map(int, r["predictions"])))
            assert actual.shape == (2947,) and actual.max() < 6
            good = actual == y.numpy()
            assert r["correct"] == good.sum() and abs(r["test"] - good.mean()) < 1e-12
            summary = [
                [int(good[people == s].sum()), int((people == s).sum())]
                for s in np.unique(people)
            ]
            assert len(summary) == 9 and summary == r["by_person"]
            fractions.append([a / b for a, b in summary])
            if name == "hx":
                assert np.array_equal(pred, actual)
                assert r["checkpoint"] == hashlib.sha256(w.read_bytes()).hexdigest()
            if "layers" in r:
                assert len(r["layers"]) == 2
                for rec in r["layers"]:
                    assert (
                        rec["size"] == 96
                        and len(set(rec["idx"])) == 24
                        and np.max(np.diff(rec["local"])) < 1e-10
                    )
                assert max(r["hits"]) == round(990 * r["validation"])
            else:
                assert r["validation"] == max(s for s, t in r["history"])
        if not part[0]["backward"]:
            assert len(set(r["predictions"] for r in part)) == 1
        actors[name] = np.mean(fractions, 0)
        a = stats[name] = dict(
            parameters=part[0]["parameters"],
            test=np.mean([r["test"] for r in part]),
            accuracy_per_subject=actors[name].tolist(),
            validation=np.mean([r["validation"] for r in part]),
            **{k: median(r[k] for r in part) for k in ["wall", "process"]},
        )
        for v in [0.85, 0.9]:
            times = [
                next(t for s, t in r["history"] if s >= v)
                if r["backward"]
                else r["wall"]
                for r in part
                if r["validation"] >= v
            ]
            a[str(v)] = [len(times), median(times) if times else None]
    return dict(
        subjects=np.unique(people).tolist(),
        screen_wall=sum(r["seconds"] for r in screen),
        largest_error=max(a["error"] for r in screen for a in r["layers"]),
        stats=stats,
        paired={k: intervals(actors["hx"], a) for k, a in actors.items() if k != "hx"},
    )


if __name__ == "__main__":
    out = check(sys.argv[1])
    Path("stage1.json").write_text(json.dumps(out, allow_nan=False, indent=2) + "\n")
    print(out["screen_wall"], out["largest_error"])
    for n, a in out["stats"].items():
        print(
            n,
            *[round(a[k], 5) for k in ["test", "validation", "wall", "process"]],
            a["0.85"][1],
            a["0.9"][1],
            out["paired"].get(n),
        )
