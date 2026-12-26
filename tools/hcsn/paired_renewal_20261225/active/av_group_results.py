"""Reconstruct actor-paired comparisons without the decoder or audio/video files."""

from pathlib import Path
from hashlib import sha256
import json, sys
import numpy as np
from relation_results import check, read
from soft_record import decode

ORDER = ["first", "first_new", "extra", "extra_new"]
DEN = [18, 6, 36, 12]
OBS = [288, 96, 396, 130]
COHORT = [16, 16, 11, 11]
KEYS = "raw raw_lowpass speed speed_lowpass warm cold sigmoid".split()
MAIN = "warm_group"
CONTROLS = ["speed_lowpass_group", "raw_group", "warm_plain"]
MASKS = [
    f"{op}_{v}" for op in ("drop", "only") for v in ("audio", "still", "motion", "text")
]


def unpack(spec):
    panels = {}
    for p, n, d, m in zip(ORDER, OBS, DEN, COHORT, strict=True):
        u = spec["parts"][p]
        y, who = decode(u["labels"]), decode(u["actor"])
        assert (
            y.shape == who.shape == (n,)
            and u["den"] == d
            and y.min() == 0
            and y.max() == 5
        )
        people, inverse, size = np.unique(who, return_inverse=True, return_counts=True)
        assert (
            len(people) == m
            and size.max() == d
            and size.min() == (d - 2 if p == "extra_new" else d)
        )
        counts = np.bincount(6 * inverse + y, minlength=m * 6)
        assert counts.max() == d // 6 and counts.min() >= d // 6 - 1
        panels[p] = (y, people, inverse, d)
    a, b, c, d = [panels[p][1].tolist() for p in ORDER]
    assert a == b and c == d and not set(a) & set(c)
    return panels


def score(outputs, panels):
    assert set(outputs) == set(ORDER)
    result = {}
    for p, (y, people, idx, d) in panels.items():
        pred = decode(outputs[p])
        assert pred.shape == y.shape and pred.dtype == np.uint8 and pred.max() < 6
        hits = np.bincount(idx[pred == y], minlength=len(people))
        result[p] = dict(
            hits=hits.tolist(),
            correct=int(hits.sum()),
            planned=float(hits.sum() / (len(hits) * d)),
            observed=float(hits.sum() / len(y)),
        )
    return result


def contrast(left, right, draws):
    ans = {}
    for p, d in zip(ORDER, DEN, strict=True):
        x = np.array(left[p]["hits"]) - np.array(right[p]["hits"])
        boot = x[draws[p]].mean(1) / d
        ans[p] = dict(
            delta=int(x.sum()),
            gap=float(x.mean() / d),
            wins=int((x > 0).sum()),
            ties=int((x == 0).sum()),
            losses=int((x < 0).sum()),
            interval=np.quantile(boot, [0.025, 0.975]).tolist(),
        )
    return ans


def run(folder):
    old = read("../trajectory.json")["rows"]
    files = {}
    spec = None
    result = {}
    for key in KEYS:
        name = f"av_cohort_{key}.json"
        path = folder / name
        src = read(path)
        files[name] = sha256(path.read_bytes()).hexdigest()
        if spec is None:
            spec = src["spec"]
            check(spec["source"])
            panels = unpack(spec)
        assert spec == src["spec"]
        assert set(src["results"]) == {key + "_plain", key + "_group"}
        for arm in ("plain", "group"):
            label = key + "_" + arm
            row = src["results"][label]
            fit = row["fit"]
            assert [p for p, v in fit["history"]] == [0.001, 0.01, 0.1, 1.0]
            assert max(fit["history"], key=lambda z: z[1]) == [
                fit["selected"],
                fit["valid"],
            ]
            assert fit["kkt"] < 1e-8
            if arm == "group":
                assert max(fit["offset"], fit["block"]) < 1e-10
            assert set(row["masks"]) == (
                set(MASKS) if label in CONTROLS + [MAIN] else set()
            )
            full = score(row["full"], panels)
            if label in ["raw_plain", "raw_lowpass_plain"]:
                orig = old["raw" if key == "raw" else "lowpass"]
                assert orig["penalty"] == fit["selected"] and list(
                    orig["validation"].values()
                ) == [v for _, v in fit["history"]]
                for p in ORDER:
                    assert orig[p]["hits"] == full[p]["hits"] and orig[p][
                        "predictions"
                    ] == "".join(map(str, decode(row["full"][p])))
            for timing in (row["clock"], src["clock"]):
                assert all(0 < v < 1e5 for t in timing.values() for v in t.values())
            train = {
                k: src["clock"]["training"][k] + row["clock"]["fit"][k]
                for k in ("cpu", "wall")
            }
            test = {
                k: src["clock"]["test"][k] + row["clock"]["predict"][k]
                for k in ("cpu", "wall")
            }
            result[label] = dict(
                valid=fit["valid"],
                penalty=fit["selected"],
                width=fit["width"],
                stored=fit["stored"],
                full=full,
                train=train,
                test=test,
                masked={
                    k: [score(row["masks"][k], panels)[p]["correct"] for p in ORDER]
                    for k in row["masks"]
                },
            )
            if label == MAIN:
                physical = row["physical"]
                assert (
                    physical["match"]
                    and physical["positions"] == sum(OBS) * 8 * 136
                    and physical["drift"] < 1e-8
                )
    rng = np.random.default_rng(9713)
    indices = [rng.integers(0, n, (10000, n)) for n in (16, 11)]
    draws = {p: indices[i // 2] for i, p in enumerate(ORDER)}
    gaps = {
        k: contrast(result[MAIN]["full"], result[k]["full"], draws) for k in CONTROLS
    }
    group = {
        k: contrast(result[k + "_group"]["full"], result[k + "_plain"]["full"], draws)
        for k in KEYS
    }
    return dict(
        files=files,
        code=sha256(Path(__file__).read_bytes()).hexdigest(),
        panels=ORDER,
        physical=physical,
        models=result,
        comparisons=gaps,
        group_effects=group,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
