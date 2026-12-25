"""Validate saved outputs and summarize paired subject-level differences."""

import json
from pathlib import Path

import numpy as np


def mean(xs):
    return float(np.mean(xs))


def intervals(a, b):
    # Two-sided paired percentile interval on actors, with seeds already averaged.
    d = np.asarray(a) - np.asarray(b)
    boot = np.random.default_rng(214).choice(d, (20000, d.size), replace=True).mean(1)
    return dict(
        n=int(d.size),
        average=float(d.mean()),
        interval=np.quantile(boot, [0.025, 0.975]).tolist(),
        positive=int((d > 0).sum()),
        negative=int((d < 0).sum()),
    )


def har(rows, fisher):
    results = {}
    actors = {}
    for model in sorted(set(r["arm"] for r in rows)):
        selected = [r for r in rows if r["arm"] == model]
        assert sorted(r["seed"] for r in selected) == [113, 227, 349, 461, 577]
        for r in selected:
            cnt = np.unpackbits(np.frombuffer(bytes.fromhex(r["correct"]), dtype="u1"))[
                :2947
            ]
            assert int(cnt.sum()) == sum(j[0] for j in r["subjects"].values())
            assert abs(cnt.mean() - r["test"]) < 1e-12
            assert r["validation"] == max(k[0] for k in r["history"])
        scores = np.array(
            [[p / t for _, (p, t) in sorted(r["subjects"].items())] for r in selected]
        )
        assert scores.shape == (5, 9)
        actors[model] = scores.mean(0)
        if fisher:
            assert len(set(r["correct"] for r in selected)) == 1
        d = {
            k: mean([r[k] for r in selected])
            for k in ["test", "validation", "acc_only", "gyro_only"]
        }
        d.update(
            subject_mean=mean(scores),
            seconds=float(np.median([r["seconds"] for r in selected])),
        )
        direct = not model.endswith("_bp") and model not in ("attention", "lif")
        for goal in [0.85, 0.9]:
            times = [
                r["seconds"]
                if direct
                else next(t for a, t in r["history"] if a >= goal)
                for r in selected
                if r["validation"] >= goal
            ]
            d[str(goal)] = [len(times), float(np.median(times)) if times else None]
        results[model] = d
    anchor = "hx_write" if fisher else "hx_bp"
    return dict(
        scores=results,
        paired={
            k: intervals(actors[anchor], a) for k, a in actors.items() if k != anchor
        },
    )


def av(rows):
    results = {}
    for task in ("familiar", "transfer"):
        stats, actors = {}, {}
        for arm in sorted(set(r["arm"] for r in rows)):
            records = [r for r in rows if r["arm"] == arm]
            assert sorted(r["seed"] for r in records) == [113, 227, 349]
            items = [r[task] for r in records]
            for r in items:
                pred = np.array(list(map(int, r["predictions"])))
                assert len(pred) == r["n"] and len(r["by_actor"]) == 16
                assert (
                    (pred == np.arange(r["n"]) % 6).sum()
                    == r["hits"]
                    == sum(r["by_actor"])
                )
                assert r["matched_and_shifts"][0] == r["hits"]
            n = items[0]["n"]
            actors[arm] = np.mean([r["by_actor"] for r in items], 0) / (n / 16)
            stats[arm] = dict(
                parameters=records[0]["parameters"],
                test=mean(actors[arm]),
                seconds=float(np.median([r["seconds"] for r in records])),
                masked={
                    k: mean([r["masked"][k] for r in items]) / n
                    for k in items[0]["masked"]
                },
                wrong_visual=mean([r["matched_and_shifts"][1:] for r in items]) / n,
            )
        results[task] = dict(
            scores=stats,
            paired={
                k: intervals(actors["hx_bp"], a)
                for k, a in actors.items()
                if k != "hx_bp"
            },
        )
    return results


if __name__ == "__main__":

    def load(name):
        return json.loads(Path(name).read_text())["records"]

    result = dict(
        har=har(load("har_cpu.json"), False),
        fisher=har(load("fisher_results.json"), True),
    )
    if Path("av_results.json").exists():
        result["av"] = av(load("av_results.json"))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
